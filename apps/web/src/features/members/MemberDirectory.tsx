import { MemberAccessLoss } from "./memberAccess";
import {
  useContext,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import type { ApiError, MemberRow } from "@contexture/ts-api";
import { bff, toApiError } from "../../api";

export function Failure({
  error,
  retry,
}: {
  error: ApiError;
  retry: () => void;
}) {
  const invalidate = useContext(MemberAccessLoss);
  useEffect(() => {
    if (
      [
        "members.access_unknown",
        "auth.invalid_token",
        "authz.denied",
        "auth.web_access_denied",
      ].includes(error.code)
    )
      invalidate?.(error);
  }, [error, invalidate]);
  const message: Record<string, string> = {
    "members.not_configured": "尚未配置，请联系管理员。",
    "members.access_unknown": "暂时无法确认查看权限。",
    "members.changed": "结果已变化，请重新读取。",
    "authz.denied": "访问受限。",
    "auth.om_forbidden": "访问受限。",
    "auth.invalid_token": "会话已失效。",
    "upstream.not_found": "对象已不可用。",
  };
  return (
    <div role="alert" className="py-3 text-sm">
      {message[error.code] ?? "加载失败。"}{" "}
      <button type="button" className="text-brand" onClick={retry}>
        重试
      </button>
    </div>
  );
}

export function MemberLabel({ row }: { row: MemberRow }) {
  const { user, teams } = row;
  const name = user.displayName || user.name;
  return (
    <>
      <span
        aria-hidden
        className="grid size-8 shrink-0 place-items-center rounded-full bg-slate-100 text-sm"
      >
        {Array.from(name)[0]}
      </span>
      <span className="min-w-0 flex-1 text-left">
        <strong className="block truncate font-medium">{name}</strong>
        {name !== user.name && <small>{user.name}</small>}
      </span>
      {teams?.length ? (
        <small className="max-w-1/2 truncate text-slate-500">
          {teams.map((t) => t.displayName || t.name).join("、")}
        </small>
      ) : null}
    </>
  );
}
type Result = {
  key: object;
  rows: MemberRow[];
  next?: string;
  error?: ApiError;
};
export type SearchPosition = { input: string; pages: string[] };
type PositionProps = {
  initial?: SearchPosition;
  save?: (position: SearchPosition) => void;
};
export function UserList({
  initial,
  save,
  renderRow,
  disabled = false,
  onReadyChange,
}: {
  renderRow: (row: MemberRow) => ReactNode;
  disabled?: boolean;
  onReadyChange?: (ready: boolean) => void;
} & PositionProps) {
  const [input, setInput] = useState(initial?.input ?? "");
  const composing = useRef(false);
  const [q, setQuery] = useState(initial?.input.trim() ?? "");
  const [pages, setPages] = useState<string[]>(initial?.pages ?? []);
  useEffect(() => save?.({ input, pages }), [input, pages, save]);
  const [attempt, retry] = useState(0);
  const [result, setResult] = useState<Result>();
  const after = pages.at(-1);
  const key = useMemo(() => ({ q, after, attempt }), [q, after, attempt]);
  function search(value: string) {
    setQuery(value.trim());
    setPages([]);
  }
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    bff
      .GET("/bff/v1/members/users", {
        params: { query: { q: q || undefined, after } },
        signal,
      })
      .then(({ data, error, response }) => {
        if (signal.aborted) return;
        if (data) setResult({ key, rows: data.items, next: data.next });
        else
          setResult({
            key,
            rows: [],
            error: toApiError(error, response.status),
          });
      })
      .catch(() => {
        if (!signal.aborted)
          setResult({ key, rows: [], error: toApiError(null, 0) });
      });
    return () => controller.abort();
  }, [q, after, key]);
  const current = result?.key === key ? result : undefined;
  const ready = !!current && !current.error;
  useLayoutEffect(() => {
    onReadyChange?.(ready);
  }, [ready, onReadyChange]);
  useLayoutEffect(() => () => onReadyChange?.(false), [onReadyChange]);
  return (
    <div className="space-y-3">
      <input
        type="search"
        disabled={disabled}
        aria-label="搜索姓名或用户名"
        placeholder="搜索姓名或用户名"
        className="w-full rounded-md border border-slate-200 px-3 py-2 text-sm"
        value={input}
        onCompositionStart={() => {
          composing.current = true;
        }}
        onCompositionEnd={(e) => {
          composing.current = false;
          search(e.currentTarget.value);
        }}
        onChange={(e) => {
          setInput(e.target.value);
          if (!composing.current) search(e.target.value);
        }}
      />
      {!current ? (
        <p role="status">加载中…</p>
      ) : current.error ? (
        <Failure
          error={current.error}
          retry={() => {
            if (
              [
                "members.changed",
                "members.access_unknown",
                "authz.denied",
                "auth.om_forbidden",
                "auth.invalid_token",
                "members.not_configured",
              ].includes(current.error?.code ?? "")
            )
              setPages([]);
            retry((n) => n + 1);
          }}
        />
      ) : (
        <>
          {current.rows.length ? (
            <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200">
              {current.rows.map((row) => (
                <li key={row.user.id}>{renderRow(row)}</li>
              ))}
            </ul>
          ) : (
            <p>{q ? "没有匹配的成员" : "暂无可见成员"}</p>
          )}
          <div className="flex justify-end gap-3 text-sm text-brand">
            {after && (
              <button
                type="button"
                disabled={disabled}
                onClick={() => setPages((p) => p.slice(0, -1))}
              >
                上一页
              </button>
            )}
            {current.next && (
              <button
                type="button"
                disabled={disabled}
                onClick={() => setPages([...pages, current.next!])}
              >
                下一页
              </button>
            )}
          </div>
        </>
      )}
    </div>
  );
}
export type RestoreFocus = (
  id: string,
  button: HTMLButtonElement | null,
) => void;
export function MemberButton({
  row,
  openMember,
  restoreFocus,
  className,
}: {
  row: MemberRow;
  openMember: (id: string) => void;
  restoreFocus?: RestoreFocus;
  className: string;
}) {
  return (
    <button
      type="button"
      className={className}
      ref={(button) => restoreFocus?.(row.user.id, button)}
      onClick={() => openMember(row.user.id)}
    >
      <MemberLabel row={row} />
    </button>
  );
}
export function MemberDirectory({
  restoreFocus,
  openMember,
  ...position
}: {
  openMember: (id: string) => void;
  restoreFocus?: RestoreFocus;
} & PositionProps) {
  return (
    <UserList
      {...position}
      renderRow={(row) => (
        <MemberButton
          row={row}
          openMember={openMember}
          restoreFocus={restoreFocus}
          className="flex w-full items-center gap-3 p-3 hover:bg-slate-50"
        />
      )}
    />
  );
}
