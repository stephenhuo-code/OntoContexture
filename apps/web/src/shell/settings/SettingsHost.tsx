import {
  createContext,
  useContext,
  useEffect,
  useRef,
  useState,
  useSyncExternalStore,
  type ReactNode,
} from "react";
import type { SettingsAccess } from "@contexture/ts-api";
import { useShellSession } from "../ShellSessionProvider";
import { useSession } from "../../auth/SessionProvider";
import { applyDomain, loadShellSession } from "../api";
import { reloadWithoutPaging } from "../browser";
import {
  settingsRegistry as registry,
  type Target,
  type Section,
  type AssetResume,
} from "./registry";
import { matches, rememberDomain, scope, takeDomain } from "./domainResume";
import { readAccess } from "./access";
import "./settings.css";

const titles = {
  profile: "个人资料",
  permissions: "权限",
  preferences: "偏好设置",
  personas: "Persona 管理",
  navigation: "Persona 导航",
  members: "成员与团队",
  properties: "自定义属性",
  assets: "我的数据与关注",
};
const groups: Record<string, Section[]> = {
  账户: ["profile", "permissions", "preferences"],
  工作空间: ["personas", "navigation", "members", "properties"],
};
type Frame = {
  target: Target;
  restored?: unknown;
  scroll?: number;
  focus?: number;
};
type View = Frame & {
  epoch: number;
  signal: AbortSignal;
  access?: SettingsAccess;
  loaded?: boolean;
};
const Capabilities = createContext<SettingsAccess | undefined>(undefined);
export const useCapabilities = () => useContext(Capabilities);
function anchor(): Target | undefined {
  const section = location.hash.slice(1);
  if (Object.hasOwn(titles, section)) return { section } as Target;
  if (section.startsWith("settings/") || section === "settings")
    return { section: "profile" };
}
function replace(hash: string) {
  history.replaceState(
    history.state,
    "",
    location.pathname + location.search + hash,
  );
}
function controls(el: HTMLElement) {
  return Array.from(
    el.querySelectorAll<HTMLElement>(
      'button:not(:disabled),a[href],input:not(:disabled),select:not(:disabled),textarea:not(:disabled),[tabindex="0"]',
    ),
  ).filter((node) => !node.closest("[inert]"));
}
export function SettingsHost({ children }: { children: ReactNode }) {
  const { session } = useShellSession();
  return <Container key={scope(session)}>{children}</Container>;
}
function Container({ children }: { children: ReactNode }) {
  const { session, notify, update } = useShellSession();
  const { recheck } = useSession();
  useSyncExternalStore(registry.subscribe, registry.getSnapshot);
  const [view, set] = useState<View>();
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
  const serial = useRef(0);
  const active = useRef<AbortController | undefined>(undefined);
  const panel = useRef<HTMLDivElement>(null);
  const body = useRef<HTMLDivElement>(null);
  function clear() {
    active.current?.abort();
    layers.current = [];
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
  function show(frame: Frame, resume?: AssetResume) {
    clear();
    const controller = new AbortController();
    active.current = controller;
    const signal = controller.signal;
    const next = { ...frame, signal, epoch: ++serial.current };
    remembered.current = frame.restored;
    set(next);
    replace("#" + frame.target.section);
    void (async () => {
      let access: SettingsAccess | undefined;
      try {
        if (session.loginInstance) {
          const latest = await loadShellSession(signal);
          if (signal.aborted) return;
          if (!matches(session, latest)) {
            close();
            recheck();
            if (
              latest.user.user_id === session.user.user_id &&
              latest.user.tenant_id === session.user.tenant_id
            )
              update(latest);
            return;
          }
        }
        access = await readAccess(signal);
        if (
          resume &&
          (access?.assets !== "visible" ||
            access.personal !== "visible" ||
            !matches(session, await loadShellSession(signal)))
        )
          throw Error();
      } catch {
        if (resume) {
          if (!signal.aborted) close();
          return;
        }
      }
      if (signal.aborted) return;
      if (access?.personal !== "visible") historyStack.current = [];
      set({
        ...next,
        access,
        loaded: true,
        restored: resume ?? frame.restored,
      });
    })();
  }
  function enter(target: Target) {
    if (!anchor()) background.current = location.hash;
    historyStack.current = [];
    show({ target });
  }
  function open(target: Target) {
    if (!view || view.signal.aborted || layers.current.length) return;
    historyStack.current.push({
      target: view.target,
      restored: remembered.current,
      scroll: body.current?.scrollTop,
      focus: body.current
        ? controls(body.current).indexOf(document.activeElement as HTMLElement)
        : -1,
    });
    show({ target });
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
    if (first) return;
    const resume = takeDomain(session);
    const target = anchor();
    if (target) enter(target);
    else if (resume && registry.section("assets"))
      show({ target: { section: "assets", tab: resume.tab } }, resume);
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
    if (body.current) body.current.scrollTop = view.scroll ?? 0;
    if (view.loaded && body.current && view.focus !== undefined)
      controls(body.current)[view.focus]?.focus();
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
    return () => document.removeEventListener("keydown", key);
  }, [view, mobile]);
  useEffect(() => {
    if (!view?.loaded) return;
    let latest = 0;
    const current = view;
    function refresh() {
      if (current.signal.aborted) return;
      if (!layers.current.length) {
        show({
          target: current.target,
          restored: remembered.current,
          scroll: body.current?.scrollTop,
        });
        return;
      }
      const request = ++latest;
      // 重新聚焦时保留仍有权编辑的草稿。身份不一致或资格未知时销毁编辑层。
      void (async () => {
        const identity = await loadShellSession(current.signal);
        if (current.signal.aborted || request !== latest) return;
        if (scope(identity) !== scope(session)) {
          layers.current = [];
          close();
          recheck();
          if (
            identity.user.user_id === session.user.user_id &&
            identity.user.tenant_id === session.user.tenant_id
          )
            update(identity);
          return;
        }
        const next = await readAccess(current.signal);
        if (current.signal.aborted || request !== latest) return;
        if (!next || JSON.stringify(next) !== JSON.stringify(current.access))
          show({ target: current.target });
      })().catch(() => {
        if (!current.signal.aborted && request === latest) {
          layers.current = [];
          close();
        }
      });
    }
    function visible() {
      if (document.visibilityState === "visible") refresh();
    }
    window.addEventListener("focus", refresh);
    window.addEventListener("pageshow", refresh);
    document.addEventListener("visibilitychange", visible);
    return () => {
      latest++;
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
      return session.isAdmin ? (access?.navigation ?? "visible") : "denied";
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
        aria-current={key === page ? "page" : undefined}
        onClick={() => {
          if (key !== page) open({ section: key } as Target);
          else toggle(false);
        }}
      >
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
      {view && page && target && (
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
              <nav className={mobile ? "is-open" : ""} aria-label="设置分区">
                <strong>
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
                    <button disabled>治理设置 · 第二批</button>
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
              <header>
                {!assets && (
                  <button
                    className="account-mobile"
                    onClick={() => toggle(true)}
                  >
                    打开导航
                  </button>
                )}
                {!!historyStack.current.length && (
                  <button aria-label="返回" onClick={back}>
                    ←
                  </button>
                )}
                {!assets && <span>设置 / </span>}
                {titles[page]}
                <button aria-label="关闭" onClick={close}>
                  ×
                </button>
              </header>
              <div className="account-body" key={view.epoch} ref={body}>
                <h2>{titles[page]}</h2>
                {!view.loaded ? (
                  <p role="status">正在核实权限…</p>
                ) : allowed(target) === "denied" ? (
                  <p role="alert">无权访问此分区</p>
                ) : allowed(target) !== "visible" ? (
                  <p role="alert">
                    无法核实权限{" "}
                    <button onClick={() => show({ target })}>重试</button>
                  </p>
                ) : !Component ? (
                  <p>此分区尚未接入</p>
                ) : (
                  <Capabilities.Provider value={access}>
                    <Component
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
                      openMember={(userId) =>
                        open({ section: "members", userId })
                      }
                      remember={(value) => {
                        if (!view.signal.aborted) remembered.current = value;
                      }}
                      pushLayer={(dismiss) => {
                        if (view.signal.aborted) return () => {};
                        layers.current.push(dismiss);
                        return () => {
                          layers.current = layers.current.filter(
                            (layer) => layer !== dismiss,
                          );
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
                        );
                        if (view.signal.aborted) return;
                        if ((result?.fqn ?? null) !== domain)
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
