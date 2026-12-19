import { scope } from "./settings/domainResume";
import { personaLabel as label } from "./settings/PersonaLabel";
// 设置 → Persona 导航（FR-043–FR-045，D7 乙）：仅管理员；以管理员本人身份写 OM
import type {
  NavigationItem,
  PersonaRef,
  ShellNavigation,
  WriteOutcome,
} from "@contexture/ts-api";
import { Button } from "@contexture/ui";
import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import type { SectionContext } from "./settings/registry";
import { ApiFailure } from "../api";
import { zh } from "../i18n/zh-CN";
import { loadAllPersonas, loadNavigation, saveNavigation } from "./api";
import { NavIcon } from "./icons";
import { MODULES, moduleById } from "./modules";
import { useShellSession } from "./ShellSessionProvider";

const t = zh.shell.editor;
const MORE = "more";
const DEFAULT_ORDER = MODULES.map((m) => m.id);

interface Row {
  id: string;
  hidden: boolean;
  pageId?: string;
  title?: string;
}
interface Draft {
  /** 一级列表，含“更多”节点 */
  top: Row[];
  more: Row[];
  moreHidden: boolean;
}

const known = (id: string) => moduleById(id) !== undefined;
const row = (i: NavigationItem): Row => ({
  id: i.id,
  hidden: i.isHidden,
  pageId: i.pageId,
  title: i.title,
});

/** 已存文档 → 草稿：只取已知项；补上从未出现的模块；缺少“更多”时补在一级列表末尾（FR-042） */
export function draftFrom(raw: NavigationItem[] | undefined): Draft {
  const items = raw ?? [];
  const moreNode = items.find((i) => i.id === MORE);
  const draft: Draft = {
    top: items.filter((i) => i.id === MORE || known(i.id)).map(row),
    more: (moreNode?.children ?? []).filter((c) => known(c.id)).map(row),
    moreHidden: moreNode?.isHidden ?? false,
  };
  const seen = new Set([...draft.top, ...draft.more].map((r) => r.id));
  for (const id of DEFAULT_ORDER)
    if (!seen.has(id)) draft.top.push({ id, hidden: false });
  if (!moreNode) draft.top.push({ id: MORE, hidden: false });
  return draft;
}

const item = (r: Row): NavigationItem => ({
  id: r.id,
  pageId: r.pageId ?? r.id,
  title: r.title ?? moduleById(r.id)?.label ?? r.id,
  isHidden: r.hidden,
});

export function itemsFrom(draft: Draft): NavigationItem[] {
  return draft.top.map((r) =>
    r.id === MORE
      ? {
          ...item({ ...r, hidden: draft.moreHidden }),
          title: r.title ?? t.more,
          children: draft.more.map(item),
        }
      : item(r),
  );
}

// 读回不能用草稿补齐缺失模块。只核对编辑器管理的项，保留 OM 独有项。
function matchesSaved(
  raw: NavigationItem[],
  expected: NavigationItem[],
): boolean {
  const actual = raw.filter((i) => known(i.id) || i.id === MORE);
  return (
    actual.length === expected.length &&
    actual.every((entry, index) => {
      const wanted = expected[index];
      return (
        entry.id === wanted.id &&
        entry.pageId === wanted.pageId &&
        entry.title === wanted.title &&
        entry.isHidden === wanted.isHidden &&
        (wanted.children
          ? Array.isArray(entry.children) &&
            matchesSaved(entry.children, wanted.children)
          : !entry.children?.length)
      );
    })
  );
}

export function anyVisible(draft: Draft) {
  return (
    draft.top.some((r) => r.id !== MORE && !r.hidden) ||
    (!draft.moreHidden && draft.more.some((r) => !r.hidden))
  );
}

const labelOf = (id: string) =>
  id === MORE ? t.more : (moduleById(id)?.label ?? id);

function move<T>(list: T[], from: number, to: number) {
  const next = [...list];
  const [it] = next.splice(from, 1);
  next.splice(to, 0, it);
  return next;
}

function expireLogin(error: unknown, lifetime: AbortSignal) {
  if (
    !lifetime.aborted &&
    error instanceof ApiFailure &&
    error.status === 401
  ) {
    window.dispatchEvent(new Event("settings-expired"));
    return true;
  }
  return false;
}

function failureText(error: unknown) {
  if (!(error instanceof ApiFailure)) return zh.httpFailure;
  const { code, message } = error.error;
  return error.status === 403
    ? `${t.forbidden}：${message}（${code}）`
    : `${message}（${code}）`;
}

function outcomeText(outcome: WriteOutcome, current: boolean) {
  const o = zh.shell.outcome;
  if (outcome.status === "pending_approval")
    return `${o.pendingTitle}。${o.pendingBody}`;
  if (outcome.status === "in_progress")
    return `${o.progressTitle}。${o.progressBody}`;
  return current ? t.savedCurrent : t.savedOther;
}

function Lists({
  draft,
  setDraft,
}: {
  draft: Draft;
  setDraft: (d: Draft) => void;
}) {
  const rows = (where: "top" | "more") => {
    const list = draft[where];
    const set = (next: Row[]) => setDraft({ ...draft, [where]: next });
    return list.map((r, i) => {
      const label = labelOf(r.id);
      const group = r.id === MORE;
      const icon = group ? "more" : (moduleById(r.id)?.icon ?? "more");
      return (
        <li
          key={r.id}
          data-item={r.id}
          className={r.hidden ? "ed-row is-hidden" : "ed-row"}
        >
          <span className="ed-label">
            <NavIcon name={icon} strokeWidth={1.5} />
            <span className="ellipsis">{label}</span>
            {r.hidden && <span className="ctx-badge">{t.hidden}</span>}
          </span>
          <button
            type="button"
            className="icon-button"
            aria-label={t.up(label)}
            disabled={i === 0}
            onClick={() => set(move(list, i, i - 1))}
          >
            <NavIcon name="up" strokeWidth={1.5} />
          </button>
          <button
            type="button"
            className="icon-button"
            aria-label={t.down(label)}
            disabled={i === list.length - 1}
            onClick={() => set(move(list, i, i + 1))}
          >
            <NavIcon name="down" strokeWidth={1.5} />
          </button>
          {!group && (
            <>
              <button
                type="button"
                className="icon-button"
                aria-label={where === "top" ? t.toMore(label) : t.toTop(label)}
                onClick={() => {
                  const rest = list.filter((_, j) => j !== i);
                  setDraft(
                    where === "top"
                      ? { ...draft, top: rest, more: [...draft.more, r] }
                      : { ...draft, more: rest, top: [...draft.top, r] },
                  );
                }}
              >
                <NavIcon
                  name={where === "top" ? "toMore" : "toTop"}
                  strokeWidth={1.5}
                />
              </button>
              <button
                type="button"
                className="icon-button"
                aria-label={r.hidden ? t.show(label) : t.hide(label)}
                onClick={() =>
                  set(
                    list.map((x, j) =>
                      j === i ? { ...x, hidden: !x.hidden } : x,
                    ),
                  )
                }
              >
                <NavIcon name={r.hidden ? "eyeOff" : "eye"} strokeWidth={1.5} />
              </button>
            </>
          )}
        </li>
      );
    });
  };
  return (
    <>
      <div className="ed-list">
        <div className="ed-cap">
          <span id="ed-top">{t.top}</span>
        </div>
        <ul aria-labelledby="ed-top">{rows("top")}</ul>
        {draft.top.length === 0 && <p className="shell-muted">{t.topEmpty}</p>}
      </div>
      <div className="ed-list">
        <div className="ed-cap">
          <span id="ed-more">{t.more}</span>
          <Button
            variant="secondary"
            onClick={() =>
              setDraft({ ...draft, moreHidden: !draft.moreHidden })
            }
          >
            {draft.moreHidden ? t.showMore : t.hideMore}
          </Button>
        </div>
        {draft.moreHidden && <p className="shell-muted">{t.moreHiddenNote}</p>}
        <ul aria-labelledby="ed-more">{rows("more")}</ul>
        {draft.more.length === 0 && !draft.moreHidden && (
          <p className="shell-muted">{t.moreEmpty}</p>
        )}
      </div>
    </>
  );
}

function EditorBody({
  persona,
  personas,
  onPersona,
  lifetime,
  onClose,
}: {
  persona: PersonaRef;
  personas: PersonaRef[];
  onPersona: (id: string) => void;
  lifetime: AbortSignal;
  onClose: () => void;
}) {
  const { session, update, notify } = useShellSession();
  const nav = useQuery({
    queryKey: ["session", "shell", "nav-editor", scope(session), persona.id],
    queryFn: ({ signal }) => loadNavigation(persona.id, signal),
    retry: false,
    gcTime: 0,
    staleTime: Infinity,
  });
  useEffect(() => {
    expireLogin(nav.error, lifetime);
  }, [nav.error, lifetime]);
  const [denied, deny] = useState(false);
  const readable =
    nav.data?.source === "default" ||
    (nav.data?.source === "persona" && Array.isArray(nav.data.raw));
  const [draft, setDraft] = useState<Draft | null>(null);
  const [saving, setSaving] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  useEffect(() => {
    if (nav.data && readable) setDraft(draftFrom(navRaw(nav.data)));
  }, [nav.data, readable]);

  const save = async () => {
    if (!draft || denied || lifetime.aborted || !readable) return;
    setSaving(true);
    setFailure(null);
    try {
      const submitted = itemsFrom(draft);
      const result = await saveNavigation(persona.id, submitted);
      if (lifetime.aborted) return;
      const current =
        session.currentPersona.state === "selected" &&
        session.currentPersona.persona?.id === persona.id;
      if (result.outcome.status === "completed") {
        const verified = await loadNavigation(persona.id, lifetime).catch(
          (err: unknown) => {
            if (!lifetime.aborted && err instanceof ApiFailure) {
              expireLogin(err, lifetime);
              if (err.status === 403) {
                deny(true);
                setDraft(null);
              }
            }
            return undefined;
          },
        );
        if (lifetime.aborted) return;
        if (
          verified?.source === "fallback_error" &&
          verified.error?.code === "auth.om_forbidden"
        ) {
          deny(true);
          setDraft(null);
        }
        if (
          !verified ||
          verified.source !== "persona" ||
          !Array.isArray(verified.raw) ||
          !matchesSaved(verified.raw, submitted)
        ) {
          setFailure("未确认导航已保存，请重新读取配置");
          setSaving(false);
          return;
        }
        if (current) update({ navigation: verified });
      } else if (
        result.outcome.status !== "pending_approval" &&
        result.outcome.status !== "in_progress"
      ) {
        setFailure("未确认导航已保存，请重新读取配置");
        setSaving(false);
        return;
      }
      notify(outcomeText(result.outcome, current));
      onClose();
    } catch (error) {
      if (lifetime.aborted) return;
      if (expireLogin(error, lifetime)) return;
      if (error instanceof ApiFailure && error.status === 403) deny(true);
      setFailure(failureText(error));
      setSaving(false);
    }
  };
  const visible = draft ? anyVisible(draft) : true;
  return (
    <>
      <div className="shell-modal-body settings-body">
        <div className="ed-head">
          <label className="ed-persona">
            <span>{t.persona}</span>
            <select
              className="ctx-input"
              disabled={saving}
              value={persona.id}
              onChange={(e) => onPersona(e.target.value)}
            >
              {personas.map((p) => (
                <option key={p.id} value={p.id}>
                  {label(p)}
                </option>
              ))}
            </select>
          </label>
          {readable && nav.data && (
            <span className="shell-muted">
              {nav.data.source === "persona" ? t.customized : t.usingDefault}
            </span>
          )}
        </div>
        <p className="shell-muted">{t.intro}</p>
        {nav.isPending && (
          <p role="status" className="shell-muted">
            {t.loading}
          </p>
        )}
        {nav.isError && <p role="alert">{failureText(nav.error)}</p>}
        {nav.data && !readable && (
          <p role="alert">
            无法读取导航配置{" "}
            <button onClick={() => void nav.refetch()}>重试</button>
          </p>
        )}
        {draft && readable && (
          <fieldset
            style={{ border: 0, padding: 0, margin: 0 }}
            disabled={saving || denied}
          >
            <Lists draft={draft} setDraft={setDraft} />
          </fieldset>
        )}
        {draft && !visible && (
          <p className="shell-warn" role="status">
            {t.allHidden}
          </p>
        )}
        {failure && (
          <p role="alert" className="shell-warn">
            {failure}
          </p>
        )}
      </div>
      <div className="shell-modal-foot">
        <span className="shell-muted">{t.footHint}</span>
        <Button
          variant="secondary"
          disabled={!draft || saving || denied || !readable}
          onClick={() => setDraft(draftFrom(undefined))}
        >
          {t.reset}
        </Button>
        <Button variant="secondary" onClick={onClose} disabled={saving}>
          {zh.shell.cancel}
        </Button>
        {readable && !denied && (
          <Button
            disabled={!draft || !visible}
            busy={saving}
            onClick={() => void save()}
          >
            {t.save}
          </Button>
        )}
      </div>
    </>
  );
}

/** 已定制时编辑器从原文（含隐藏项）恢复；未定制时为默认，读取失败不允许写入 */
function navRaw(nav: ShellNavigation): NavigationItem[] | undefined {
  return nav.source === "persona"
    ? (nav.raw as NavigationItem[] | undefined)
    : undefined;
}

export function PersonaNavEditor({
  close,
  back,
  target,
  signal,
}: SectionContext) {
  const { session } = useShellSession();
  // OM 中的全部 Persona（与 OM 设置 → Personas 一致）；管理员本人通常不持有 Persona
  const all = useQuery({
    queryKey: ["session", "shell", "all-personas", scope(session)],
    queryFn: ({ signal }) => loadAllPersonas(signal),
    retry: false,
    gcTime: 0,
  });
  useEffect(() => {
    expireLogin(all.error, signal);
  }, [all.error, signal]);
  const personas = all.data ?? [];
  const current = session.currentPersona.persona;
  const [picked, setPicked] = useState<string | undefined>(
    target.section === "navigation" ? target.personaId : undefined,
  );
  const personaId =
    picked ??
    (current && personas.some((p) => p.id === current.id)
      ? current.id
      : personas[0]?.id);
  const persona = personas.find((p) => p.id === personaId);
  return (
    <div className="settings-main">
      {all.isPending ? (
        <div className="shell-modal-body">
          <p role="status" className="shell-muted">
            {t.loading}
          </p>
        </div>
      ) : all.isError ? (
        <div className="shell-modal-body">
          <p role="alert" className="shell-warn">
            {failureText(all.error)}
          </p>
        </div>
      ) : persona ? (
        <EditorBody
          key={persona.id}
          persona={persona}
          personas={personas}
          lifetime={signal}
          onPersona={setPicked}
          onClose={
            target.section === "navigation" && target.personaId ? back : close
          }
        />
      ) : (
        <div className="shell-modal-body">
          <h3>{t.noPersona}</h3>
          <p className="shell-muted">{t.noPersonaHint}</p>
        </div>
      )}
    </div>
  );
}
