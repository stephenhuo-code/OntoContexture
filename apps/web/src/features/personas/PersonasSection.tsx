import { useCallback, useEffect, useRef, useState } from "react";
import { ApiFailure } from "../../api";
import { useShellSession } from "../../shell/ShellSessionProvider";
import { loadPage, loadPersona } from "./api";
import "./personas.css";

type Host = {
  target: { section: string; personaId?: string };
  signal: AbortSignal;
  epoch: number;
  open: (target: {
    section: "personas" | "navigation";
    personaId: string;
  }) => void;
  back: () => void;
  openMember: (userId: string) => void;
  remember: (state: unknown) => void;
  restored?: unknown;
};
type Page = Awaited<ReturnType<typeof loadPage>>;
type Detail = Awaited<ReturnType<typeof loadPersona>>;
type Position = {
  q: string;
  cursors: string[];
  focusId?: string;
  scroll?: number;
};

function restore(value: unknown): Position {
  if (
    value &&
    typeof value === "object" &&
    "q" in value &&
    typeof value.q === "string" &&
    "cursors" in value &&
    Array.isArray(value.cursors) &&
    value.cursors.every((c) => typeof c === "string")
  ) {
    return {
      q: value.q,
      cursors: value.cursors,
      focusId:
        "focusId" in value && typeof value.focusId === "string"
          ? value.focusId
          : undefined,
      scroll:
        "scroll" in value && typeof value.scroll === "number"
          ? value.scroll
          : 0,
    };
  }
  return { q: "", cursors: [] };
}

export function PersonasAdapter(host: Host) {
  const id = host.target.personaId;
  if (host.signal.aborted || host.target.section !== "personas") return null;
  return (
    <div className="ctx-personas" key={host.epoch + ":" + (id ?? "list")}>
      {id ? <PersonaDetail host={host} id={id} /> : <Directory host={host} />}
    </div>
  );
}

function useRead<T>(
  signal: AbortSignal,
  load: (request: AbortSignal) => Promise<T>,
) {
  const [result, setResult] = useState<{ data?: T; error?: number }>({});
  useEffect(() => {
    const ctrl = new AbortController();
    function cancel() {
      ctrl.abort();
      setResult({});
    }
    if (signal.aborted) return;
    signal.addEventListener("abort", cancel, { once: true });
    setResult({});
    void load(ctrl.signal).then(
      (data) => {
        if (!ctrl.signal.aborted) setResult({ data });
      },
      (error: unknown) => {
        if (!ctrl.signal.aborted)
          setResult({ error: error instanceof ApiFailure ? error.status : 0 });
      },
    );
    return () => {
      ctrl.abort();
      signal.removeEventListener("abort", cancel);
    };
  }, [signal, load]);
  return result;
}
function Failure({ status, retry }: { status: number; retry: () => void }) {
  const message =
    status === 403
      ? "无权查看 Persona"
      : status === 401
        ? "请重新登录"
        : status === 404
          ? "找不到该 Persona"
          : status === 409
            ? "列表已变化，请从首页重新加载"
            : "未加载完整，请重试";
  return (
    <div role="alert">
      {message}{" "}
      {![401, 403, 404].includes(status) && (
        <button onClick={retry}>重试</button>
      )}
    </div>
  );
}
function Directory({ host }: { host: Host }) {
  const [view, setView] = useState(() => restore(host.restored));
  const { q, cursors } = view;
  const [revision, refresh] = useState(0);
  const list = useRef<HTMLDivElement>(null);
  const query = useCallback(
    (signal: AbortSignal) => loadPage(q.trim(), cursors.at(-1), signal),
    [q, cursors],
  );
  return (
    <>
      <header>
        <h1>Persona 管理</h1>
        <button disabled title="创建能力尚未核实">
          新建 Persona
        </button>
      </header>
      <div className="cp-search">
        <input
          type="search"
          placeholder="搜索 Persona"
          aria-label="搜索 Persona"
          value={q}
          onChange={(e) => setView({ q: e.target.value, cursors: [] })}
        />
        {q && (
          <button onClick={() => setView({ q: "", cursors: [] })}>
            清除搜索
          </button>
        )}
      </div>
      <div className="cp-scroll" ref={list}>
        <Rows
          key={JSON.stringify([q, cursors.at(-1), revision])}
          signal={host.signal}
          load={query}
          view={view}
          retry={(status) => {
            if (status === 409) setView({ q, cursors: [] });
            else refresh(revision + 1);
          }}
          select={(id) => {
            host.remember({
              q,
              cursors,
              focusId: id,
              scroll: list.current?.scrollTop,
            });
            host.open({ section: "personas", personaId: id });
          }}
          previous={() => setView({ q, cursors: cursors.slice(0, -1) })}
          next={(next) => setView({ q, cursors: [...cursors, next] })}
        />
      </div>
    </>
  );
}
function Rows({
  signal,
  load,
  view,
  retry,
  select,
  previous,
  next,
}: {
  signal: AbortSignal;
  load: (signal: AbortSignal) => Promise<Page>;
  view: Position;
  retry: (status: number) => void;
  select: (id: string) => void;
  previous: () => void;
  next: (cursor: string) => void;
}) {
  const { data, error } = useRead(signal, load);
  const rows = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!rows.current || !data) return;
    const viewport = rows.current.parentElement;
    if (viewport) viewport.scrollTop = view.scroll ?? 0;
    if (view.focusId)
      Array.from(rows.current.querySelectorAll("button"))
        .find((b) => b.dataset.id === view.focusId)
        ?.focus({ preventScroll: true });
  }, [data, view]);
  if (error !== undefined)
    return <Failure status={error} retry={() => retry(error)} />;
  if (!data) return <p role="status">正在加载…</p>;
  const cursor = data.next;
  return (
    <>
      <div className="cp-list" ref={rows}>
        {data.items.length === 0 && (
          <p>{view.q.trim() ? "未找到匹配的 Persona" : "暂无 Persona"}</p>
        )}
        {data.items.map((p) => (
          <button
            className="cp-row"
            key={p.id}
            data-id={p.id}
            onClick={() => select(p.id)}
          >
            <span className="cp-icon" aria-hidden="true">
              ◇
            </span>
            <span className="cp-summary">
              <strong>{p.displayName || p.name}</strong>
              {p.displayName && p.displayName !== p.name && (
                <small>{p.name}</small>
              )}
              {p.description && <small>{p.description}</small>}
            </span>
            {p.systemDefault && <span className="cp-tag">系统默认</span>}
            <span>直接成员 · {p.directCount ?? "暂不可用"}</span>
            <span aria-hidden="true">›</span>
          </button>
        ))}
      </div>
      {(view.cursors.length > 0 || cursor) && (
        <footer>
          <button disabled={!view.cursors.length} onClick={previous}>
            上一页
          </button>
          <button disabled={!cursor} onClick={() => cursor && next(cursor)}>
            下一页
          </button>
        </footer>
      )}
    </>
  );
}

function PersonaDetail({ host, id }: { host: Host; id: string }) {
  const { session } = useShellSession();
  const [revision, refresh] = useState(0);
  return (
    <>
      <button onClick={host.back}>全部 Persona</button>
      <DetailBody
        key={revision}
        id={id}
        host={host}
        admin={session.isAdmin}
        retry={() => refresh(revision + 1)}
      />
    </>
  );
}

function DetailBody({
  host,
  id,
  admin,
  retry,
}: {
  host: Host;
  id: string;
  admin: boolean;
  retry: () => void;
}) {
  const load = useCallback(
    (signal: AbortSignal) => loadPersona(id, signal),
    [id],
  );
  const { data: p, error } = useRead<Detail>(host.signal, load);
  if (error !== undefined) return <Failure status={error} retry={retry} />;
  if (!p) return <p role="status">正在加载…</p>;
  if (p.id !== id) return <Failure status={502} retry={retry} />;
  return (
    <>
      <header>
        <h1>{p.displayName || p.name}</h1>
        <button disabled>编辑</button>
      </header>
      {p.displayName && p.displayName !== p.name && <p>名称 · {p.name}</p>}
      {p.description && <p>{p.description}</p>}
      <h2>偏好与定制</h2>
      <div className="cp-list">
        <div className="cp-row">
          <strong>系统默认</strong>
          <span>{p.systemDefault ? "是" : "否"}</span>
          <button disabled>{p.systemDefault ? "取消默认" : "设为默认"}</button>
        </div>
        {admin && (
          <div className="cp-row">
            <strong>导航定制</strong>
            <button
              onClick={() =>
                host.open({ section: "navigation", personaId: id })
              }
            >
              定制导航
            </button>
          </div>
        )}
      </div>
      <header>
        <h2>直接成员（{p.directCount ?? "暂不可用"}）</h2>
        <button disabled>管理成员</button>
      </header>
      <div className="cp-list">
        {p.directMembers === null ? (
          <p role="alert">
            成员名单暂不可用 <button onClick={retry}>重试</button>
          </p>
        ) : p.directMembers.length === 0 ? (
          <p>暂无直接成员</p>
        ) : (
          p.directMembers.map((user) => (
            <button
              className="cp-row"
              key={user.id}
              onClick={() => host.openMember(user.id)}
            >
              <strong>{user.displayName || user.name}</strong>
              {user.displayName && user.displayName !== user.name && (
                <small>{user.name}</small>
              )}
              <span aria-hidden="true">›</span>
            </button>
          ))
        )}
      </div>
      <p>这里只列出直接分配的成员。通过团队继承该 Persona 的用户仍可使用。</p>
      <p>管理写入尚未通过安全验证，暂不可用。</p>
    </>
  );
}
