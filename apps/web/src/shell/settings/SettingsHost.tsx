import { NavIcon } from "../icons";
import {
  titles,
  anchor,
  replace,
  controls,
  restorePosition,
  focusKey,
  type Frame,
} from "./history";
import {
  createContext,
  useContext,
  useEffect,
  useRef,
  useState,
  useSyncExternalStore,
  type ReactNode,
} from "react";
import type { SettingsAccess, ShellSession } from "@contexture/ts-api";
import { useShellSession } from "../ShellSessionProvider";
import { ApiFailure } from "../../api";
import { useSession } from "../../auth/SessionProvider";
import { applyDomain, loadShellSession } from "../api";
import { reloadWithoutPaging } from "../browser";
import {
  settingsRegistry as registry,
  checkedTarget,
  type Target,
  type Section,
  type AssetResume,
} from "./registry";
import { matches, rememberDomain, scope, takeDomain } from "./domainResume";
import { readAccess } from "./access";
import "./settings.css";

const sectionIcons: Record<Section, string> = {
  profile: "user",
  permissions: "govern",
  preferences: "sliders",
  personas: "menu-persona",
  navigation: "menu",
  members: "team",
  properties: "tags",
  assets: "database",
};
const groups: Record<string, Section[]> = {
  账户: ["profile", "permissions", "preferences"],
  工作空间: ["personas", "navigation", "members", "properties"],
};
type View = Frame & {
  epoch: number;
  signal: AbortSignal;
  access?: SettingsAccess;
  loaded?: boolean;
  reusing?: boolean;
};
// 仅缓存入口显隐，不缓存分区数据或任何操作授权。读取不延长有效期。
type Admission = { access: SettingsAccess; scope: string; until: number };
function admissionScope(s: ShellSession) {
  return JSON.stringify([
    scope(s),
    s.currentDomain?.fqn,
    s.currentPersona,
    s.personas,
    s.isAdmin,
    s.user.roles,
    s.permissions,
  ]);
}
function CheckingAccess() {
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    const timer = window.setTimeout(() => setVisible(true), 200);
    return () => window.clearTimeout(timer);
  }, []);
  return visible ? <p role="status">正在核实权限…</p> : null;
}
const Capabilities = createContext<SettingsAccess | undefined>(undefined);
export const useCapabilities = () => useContext(Capabilities);
export function SettingsHost({ children }: { children: ReactNode }) {
  const { session } = useShellSession();
  return <Container key={scope(session)}>{children}</Container>;
}
function Container({ children }: { children: ReactNode }) {
  const { session, notify, update } = useShellSession();
  const { recheck } = useSession();
  useSyncExternalStore(registry.subscribe, registry.getSnapshot);
  const [view, set] = useState<View>();
  const [breadcrumbHost, setBreadcrumbHost] = useState<HTMLDivElement | null>(
    null,
  );
  const [mobile, toggle] = useState(false);
  const historyStack = useRef<Frame[]>([]);
  const layers = useRef<(() => void)[]>([]);
  const remembered = useRef<unknown>(undefined);
  const background = useRef("");
  const restoreFocus = useRef(false);
  useEffect(() => {
    if (!view && restoreFocus.current) {
      restoreFocus.current = false;
      document.querySelector<HTMLElement>(".user-trigger")?.focus();
    }
  }, [view]);
  const admission = useRef<Admission | undefined>(undefined);
  const checking = useRef<AbortController | undefined>(undefined);
  const serial = useRef(0);
  const active = useRef<AbortController | undefined>(undefined);
  const panel = useRef<HTMLDivElement>(null);
  const body = useRef<HTMLDivElement>(null);
  const navigation = useRef<HTMLElement>(null);
  const header = useRef<HTMLElement>(null);
  function syncLayer() {
    for (const el of [navigation.current, header.current])
      el?.toggleAttribute("inert", layers.current.length > 0);
  }
  function clear() {
    admission.current = undefined;
    checking.current?.abort();
    active.current?.abort();
    layers.current = [];
    syncLayer();
    remembered.current = undefined;
    toggle(false);
  }
  function close() {
    if (layers.current.length) return;
    clear();
    historyStack.current = [];
    set(undefined);
    if (anchor()) replace(background.current);
    restoreFocus.current = true;
  }
  async function sameLogin(signal: AbortSignal) {
    const latest = await loadShellSession(signal).catch((error: unknown) => {
      if (
        !signal.aborted &&
        error instanceof ApiFailure &&
        error.status === 401
      )
        window.dispatchEvent(new Event("settings-expired"));
      throw error;
    });
    if (signal.aborted) return false;
    if (
      session.loginInstance
        ? matches(session, latest)
        : scope(session) === scope(latest)
    )
      return latest;
    layers.current = [];
    close();
    recheck();
    if (
      latest.user.user_id === session.user.user_id &&
      latest.user.tenant_id === session.user.tenant_id
    )
      update(latest);
    return false;
  }
  async function verify(signal: AbortSignal, prior?: Admission) {
    if (!session.loginInstance) return readAccess(signal);
    const before = await sameLogin(signal);
    if (!before || signal.aborted) return;
    let key = admissionScope(before);
    if (prior && prior.scope === key && prior.until > performance.now()) {
      update(before);
      admission.current = prior;
      return prior.access;
    }
    // 请求期间换登录或领域直接退出。持有、角色等变化则丢弃本轮结果，
    // 以新范围再核一次，持续变化时拒绝挂载，避免无限重试。
    for (let attempt = 0; attempt < 2; attempt++) {
      const result = await readAccess(signal);
      if (signal.aborted) return;
      const after = await sameLogin(signal);
      if (!after || signal.aborted) return;
      update(after);
      const latest = admissionScope(after);
      if (key !== latest) {
        key = latest;
        continue;
      }
      if (
        result?.personal === "visible" &&
        /^[0-9a-f]{64}$/.test(after.loginInstance ?? "") &&
        Object.values(result).every((v) => v === "visible" || v === "denied")
      ) {
        admission.current = {
          access: result,
          scope: key,
          until: performance.now() + 5000,
        };
      }
      return result;
    }
  }
  function begin(frame: Frame) {
    clear();
    const controller = new AbortController();
    active.current = controller;
    remembered.current = frame.restored;
    return { ...frame, signal: controller.signal, epoch: ++serial.current };
  }
  function show(frame: Frame, resume?: AssetResume, prior?: Admission) {
    const next = begin(frame);
    const { signal } = next;
    set({ ...next, reusing: !!prior });
    replace("#" + frame.target.section);
    void (async () => {
      const access = await verify(signal, prior).catch(() => undefined);
      if (signal.aborted) return;
      if (
        resume &&
        (access?.assets !== "visible" || access.personal !== "visible")
      ) {
        close();
        return;
      }
      if (access?.personal !== "visible") historyStack.current = [];
      set({
        ...next,
        access,
        loaded: true,
        restored: resume ?? frame.restored,
      });
    })();
  }
  function enter(input: unknown) {
    const target = checkedTarget(input);
    if (!target) return;
    if (!anchor()) background.current = location.hash;
    historyStack.current = [];
    show({ target });
  }
  function open(input: Target) {
    const target = checkedTarget(input);
    if (!target) return;
    if (!view || view.signal.aborted || layers.current.length) return;
    historyStack.current.push({
      target: view.target,
      restored: remembered.current,
      scroll: body.current?.scrollTop,
      focus: focusKey(document.activeElement),
    });
    // 仅允许面板内无详情参数的正向跳转。返回、重试、恢复与直达都走完整核权。
    const prior =
      Object.keys(target).length === 1 &&
      allowed(target) === "visible" &&
      allowed(view.target) === "visible"
        ? admission.current
        : undefined;
    show({ target }, undefined, prior);
  }
  function back() {
    if (layers.current.length) return;
    const frame = historyStack.current.pop();
    if (frame) show(frame);
    else close();
  }
  const first =
    session.currentPersona.needsChoice &&
    session.currentPersona.state === "unselected";
  useEffect(() => {
    if (first) {
      // 会话重核后可能重新要求首次选择。只保留锚点，选择完成后再核权。
      clear();
      historyStack.current = [];
      set(undefined);
      return;
    }
    // 等待挂载稳定后再消费一次性意图，避免 StrictMode 首次清理吞掉筛选。
    let disposed = false;
    queueMicrotask(() => {
      if (disposed) return;
      const resume = takeDomain(session);
      const target = anchor();
      if (target) enter(target);
      else if (resume && registry.section("assets"))
        show({ target: { section: "assets", tab: resume.tab } }, resume);
    });
    function hash() {
      const link = anchor();
      if (link) enter(link);
      else {
        layers.current = [];
        close();
      }
    }
    function launch(e: Event) {
      enter((e as CustomEvent<Target>).detail);
    }
    function expire() {
      layers.current = [];
      close();
      recheck();
    }
    window.addEventListener("hashchange", hash);
    window.addEventListener("settings-open", launch);
    window.addEventListener("settings-expired", expire);
    return () => {
      disposed = true;
      active.current?.abort();
      window.removeEventListener("hashchange", hash);
      window.removeEventListener("settings-open", launch);
      window.removeEventListener("settings-expired", expire);
    };
    // Container remounts on login change. Only consume a resume once.
  }, [first, recheck]);
  useEffect(() => {
    if (!view) return;
    const root = panel.current;
    root?.focus();
    const stop =
      view.loaded && root && body.current && view.scroll !== undefined
        ? restorePosition(body.current, root, view)
        : undefined;
    function key(e: KeyboardEvent) {
      if (e.defaultPrevented || !root) return;
      if (e.key === "Escape") {
        e.preventDefault();
        const dismiss = layers.current.at(-1);
        if (dismiss) dismiss();
        else if (mobile) toggle(false);
        else back();
      }
      if (e.key === "Tab") {
        const dialog =
          Array.from(root.querySelectorAll<HTMLElement>('[role="dialog"]')).at(
            -1,
          ) ?? root;
        const items = controls(dialog).filter(
          (item) => getComputedStyle(item).visibility !== "hidden",
        );
        const at = items.indexOf(document.activeElement as HTMLElement);
        if (at === -1 || at === (e.shiftKey ? 0 : items.length - 1)) {
          e.preventDefault();
          items.at(e.shiftKey ? -1 : 0)?.focus();
        }
      }
    }
    document.addEventListener("keydown", key);
    return () => {
      stop?.();
      document.removeEventListener("keydown", key);
    };
  }, [view, mobile]);
  // 047 已由 046 按 epoch 通知。宿主只重核会话、本人持有与分区准入。
  async function revalidate(
    current: View,
    source: AbortSignal,
    refresh = false,
  ) {
    if (source.aborted || current.signal.aborted) throw Error("视图已过期");
    admission.current = undefined;
    checking.current?.abort();
    const controller = new AbortController();
    checking.current = controller;
    const signal = AbortSignal.any([controller.signal, source, current.signal]);
    try {
      if (!session.loginInstance && !(await sameLogin(signal)))
        throw Error("会话已变化");
      const next = await verify(signal);
      if (signal.aborted) throw Error("视图已过期");
      if (!next) throw Error("权限未确认");
      const changed = JSON.stringify(next) !== JSON.stringify(current.access);
      if (changed || (refresh && !layers.current.length)) {
        const saved = admission.current;
        const frame = begin({
          target: current.target,
          restored: changed ? undefined : remembered.current,
          scroll: body.current?.scrollTop,
        });
        if (next.personal !== "visible") historyStack.current = [];
        admission.current = saved;
        set({ ...frame, access: next, loaded: true });
      }
      if (changed) throw Error("权限已变化");
    } catch (error) {
      if (!signal.aborted) {
        layers.current = [];
        close();
      }
      throw error;
    }
  }
  useEffect(() => {
    if (!view?.loaded && !view?.reusing) return;
    const current = view;
    let timer: number | undefined;
    function refresh() {
      if (current.signal.aborted) return;
      admission.current = undefined;
      checking.current?.abort();
      // 切换期间失焦后不能信任旧登录请求，改走完整核权。
      // 权限摘要必须同步清旧。其余页面复核后再刷新业务数据，保留活动编辑层。
      if (current.reusing || current.target.section === "permissions") {
        show({ target: current.target, scroll: body.current?.scrollTop });
        return;
      }
      window.clearTimeout(timer);
      timer = window.setTimeout(() => {
        void revalidate(current, current.signal, true).catch(() => {});
      }, 50);
    }
    function visible() {
      admission.current = undefined;
      if (document.visibilityState === "visible") refresh();
    }
    window.addEventListener("focus", refresh);
    window.addEventListener("pageshow", refresh);
    document.addEventListener("visibilitychange", visible);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("focus", refresh);
      window.removeEventListener("pageshow", refresh);
      document.removeEventListener("visibilitychange", visible);
    };
  }, [view]);
  const access = view?.access;
  function allowed(target: Target) {
    const key = target.section;
    if (
      key === "navigation" &&
      target.personaId &&
      access?.personas !== "visible"
    )
      return "denied";
    if (key === "navigation")
      return session.isAdmin
        ? (access?.navigation ??
            (session.loginInstance ? "unknown" : "visible"))
        : "denied";
    if (access?.personal !== "visible") return access?.personal ?? "unknown";
    if (key === "members" && target.userId) return access.memberUsers;
    if (key === "members" && target.initialTeamId) return access.memberTeams;
    if (key === "preferences" || key === "profile" || key === "permissions")
      return access.personal;
    return access[key] ?? "unknown";
  }
  const target = view?.target;
  const page = target?.section;
  const Component = page && registry.section(page);
  const assets = page === "assets";
  function nav(key: Section) {
    if (
      !registry.section(key) ||
      allowed({ section: key } as Target) !== "visible"
    )
      return null;
    return (
      <button
        key={key}
        data-settings-focus={"nav-" + key}
        aria-current={key === page ? "page" : undefined}
        onClick={() => {
          if (key !== page) open({ section: key } as Target);
          else toggle(false);
        }}
      >
        <NavIcon name={sectionIcons[key]} />
        {titles[key]}
      </button>
    );
  }
  return (
    <>
      <div
        style={{ display: "contents" }}
        ref={(el) => {
          el?.toggleAttribute("inert", !!view);
        }}
      >
        {children}
      </div>
      {!first && view && page && target && (
        <div
          className="account-shade"
          onClick={(e) => {
            if (e.target === e.currentTarget) close();
          }}
        >
          <div
            className="account-panel"
            role="dialog"
            aria-label={assets ? titles.assets : "设置"}
            aria-modal="true"
            ref={panel}
            tabIndex={-1}
          >
            {!assets && (
              <nav
                ref={navigation}
                className={mobile ? "is-open" : ""}
                aria-label="设置分区"
              >
                <strong>
                  <NavIcon name="menu-gear" />
                  设置{" "}
                  <button
                    className="account-mobile"
                    onClick={() => toggle(false)}
                  >
                    收起导航
                  </button>
                </strong>
                {Object.entries(groups).map(([group, keys]) => {
                  const rows = keys.map(nav).filter(Boolean);
                  return rows.length ? (
                    <div key={group}>
                      <small>{group}</small>
                      {rows}
                    </div>
                  ) : null;
                })}
                {session.isAdmin && access?.personal === "visible" && (
                  <div>
                    <small>功能</small>
                    <button disabled>
                      <NavIcon name="govern" />
                      治理设置 · 第二批
                    </button>
                  </div>
                )}
                {nav("assets")}
              </nav>
            )}
            <div
              className="account-main"
              ref={(el) => {
                el?.toggleAttribute("inert", mobile);
              }}
            >
              <header ref={header}>
                {!assets && (
                  <button
                    className="account-mobile"
                    onClick={() => {
                      if (!layers.current.length) toggle(true);
                    }}
                  >
                    打开导航
                  </button>
                )}
                {!!historyStack.current.length && (
                  <button aria-label="返回" onClick={back}>
                    ←
                  </button>
                )}
                {page === "members" && (
                  <div className="account-breadcrumb" ref={setBreadcrumbHost} />
                )}
                <div className="account-current">
                  {!assets && <span>设置 / </span>}
                  {titles[page]}
                </div>
                <button aria-label="关闭" onClick={close}>
                  ×
                </button>
              </header>
              <div className="account-body" key={view.epoch} ref={body}>
                <h2>
                  {(page === "profile" || page === "permissions") && (
                    <span className="account-heading-icon">
                      <NavIcon name={sectionIcons[page]} />
                    </span>
                  )}
                  {titles[page]}
                </h2>
                {!view.loaded ? (
                  <CheckingAccess />
                ) : allowed(target) === "denied" ? (
                  <p role="alert">无权访问此分区</p>
                ) : allowed(target) !== "visible" ? (
                  <p className="account-message" role="alert">
                    无法核实权限{" "}
                    <button onClick={() => show({ target })}>重试</button>
                  </p>
                ) : !Component ? (
                  <p>此分区尚未接入</p>
                ) : (
                  <Capabilities.Provider value={access}>
                    <Component
                      breadcrumbHost={
                        page === "members" ? breadcrumbHost : null
                      }
                      target={target}
                      signal={view.signal}
                      epoch={view.epoch}
                      restored={view.restored}
                      open={open}
                      close={() => {
                        if (!view.signal.aborted) close();
                      }}
                      back={() => {
                        if (!view.signal.aborted) back();
                      }}
                      refreshPersonas={
                        page === "personas" && session.loginInstance
                          ? (signal) =>
                              revalidate(
                                view,
                                AbortSignal.any([view.signal, signal]),
                              )
                          : undefined
                      }
                      openMember={(userId) =>
                        open({ section: "members", userId })
                      }
                      remember={(value) => {
                        if (!view.signal.aborted) remembered.current = value;
                      }}
                      pushLayer={(dismiss) => {
                        if (view.signal.aborted) return () => {};
                        layers.current.push(dismiss);
                        syncLayer();
                        return () => {
                          layers.current = layers.current.filter(
                            (layer) => layer !== dismiss,
                          );
                          syncLayer();
                        };
                      }}
                      applyDomain={async (domain, resume) => {
                        if (
                          !session.loginInstance ||
                          view.signal.aborted ||
                          !assets
                        )
                          throw Error("当前会话无法安全恢复");
                        const result = await applyDomain(
                          domain,
                          session.loginInstance,
                        ).catch((error: unknown) => {
                          if (
                            !view.signal.aborted &&
                            error instanceof ApiFailure &&
                            (error.status === 401 ||
                              (error.status === 409 &&
                                error.error.code ===
                                  "settings.session_changed"))
                          )
                            window.dispatchEvent(new Event("settings-expired"));
                          throw error;
                        });
                        if (view.signal.aborted) return;
                        if (
                          domain === null
                            ? result !== null
                            : result?.fqn !== domain
                        )
                          throw Error("领域切换未确认");
                        if (!rememberDomain(session, domain, resume))
                          notify("领域已切换，无法保留筛选");
                        reloadWithoutPaging(location);
                      }}
                    />
                  </Capabilities.Provider>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
