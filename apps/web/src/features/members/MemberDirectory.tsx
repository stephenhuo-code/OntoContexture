import "./members.css";
import { MemberAccessLoss } from "./memberAccess";
import {
  useContext,
  useEffect,
  useLayoutEffect,
  useCallback,
  useRef,
  useState,
  type ReactNode,
} from "react";
import type { ApiError, MemberRow } from "@contexture/ts-api";
import type { MemberScope } from "./detailInvalidation";
import { useTeamRead } from "./teamQuery";
import { bff } from "../../api";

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
    <div role="alert" className="members-view py-3 text-sm">
      {message[error.code] ?? "加载失败。"}{" "}
      <button type="button" className="members-link" onClick={retry}>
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
        className="grid size-8 shrink-0 place-items-center rounded-full members-avatar text-sm"
      >
        {Array.from(name)[0]}
      </span>
      <span className="min-w-0 flex-1 text-left">
        <strong className="block truncate font-semibold">{name}</strong>
        {name !== user.name && <small>{user.name}</small>}
      </span>
      {teams?.length ? (
        <small className="max-w-1/2 truncate">
          {teams.map((t) => t.displayName || t.name).join("、")}
        </small>
      ) : null}
    </>
  );
}
export function RoleNames({
  roles,
  retry,
}: {
  roles: MemberRow["roles"];
  retry: () => void;
}) {
  if (!roles) return "未核实";
  if (roles.state === "denied") return "访问受限";
  if (roles.state !== "ready")
    return (
      <button type="button" className="members-link" onClick={retry}>
        加载失败，重试
      </button>
    );
  const { direct, inherited } = roles.value;
  return (
    [...direct, ...inherited].map((r) => r.displayName || r.name).join("、") ||
    "无"
  );
}
export type SearchPosition = { input: string; pages: string[] };
type PositionProps = MemberScope & {
  adminsOnly?: boolean;
  showTeams?: boolean;
  initial?: SearchPosition;
  save?: (position: SearchPosition) => void;
};
export function UserList({
  epoch,
  signal,
  initial,
  save,
  renderRow,
  adminsOnly = false,
  showTeams = false,
  table = false,
  disabled = false,
  onReadyChange,
}: {
  table?: boolean;
  renderRow: (row: MemberRow) => ReactNode;
  disabled?: boolean;
  onReadyChange?: (ready: boolean) => void;
} & PositionProps) {
  const [input, setInput] = useState(initial?.input ?? "");
  const composing = useRef(false);
  const [q, setQuery] = useState(initial?.input.trim() ?? "");
  const [pages, setPages] = useState<string[]>(initial?.pages ?? []);
  useEffect(() => save?.({ input, pages }), [input, pages, save]);
  const after = pages.at(-1);
  function search(value: string) {
    setQuery(value.trim());
    setPages([]);
  }
  const load = useCallback(
    (signal: AbortSignal) =>
      bff.GET("/bff/v1/members/users", {
        params: {
          query: {
            q: q || undefined,
            after,
            adminsOnly: adminsOnly || undefined,
          },
        },
        signal,
      }),
    [q, after, adminsOnly],
  );
  const { value, error, retry } = useTeamRead(
    JSON.stringify([q, after, adminsOnly]),
    load,
    undefined,
    { epoch, signal },
  );
  const ready = !!value;

  useLayoutEffect(() => {
    onReadyChange?.(ready);
  }, [ready, onReadyChange]);
  useLayoutEffect(() => () => onReadyChange?.(false), [onReadyChange]);
  return (
    <div
      className={
        table ? "members-view members-sheet" : "members-view space-y-3"
      }
    >
      <input
        type="search"
        disabled={disabled}
        aria-label="搜索姓名或用户名"
        placeholder="搜索姓名或用户名"
        className="members-search w-full px-3 py-2 text-sm"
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
      {!value && !error ? (
        <p role="status">加载中…</p>
      ) : error ? (
        <Failure
          error={error}
          retry={() => {
            if (
              [
                "members.changed",
                "members.access_unknown",
                "authz.denied",
                "auth.om_forbidden",
                "auth.invalid_token",
                "members.not_configured",
              ].includes(error?.code ?? "")
            )
              setPages([]);
            retry();
          }}
        />
      ) : (
        <>
          {value!.items.length ? (
            table ? (
              <table aria-label={adminsOnly ? "管理员列表" : "用户列表"}>
                <thead>
                  <tr>
                    <th>姓名</th>
                    <th>电子邮箱</th>
                    {showTeams && <th>团队</th>}
                    <th>角色</th>
                  </tr>
                </thead>
                <tbody>
                  {value!.items.map((row) => (
                    <tr key={row.user.id}>
                      <td>{renderRow(row)}</td>
                      <td>
                        {row.contactEmail === undefined
                          ? "未核实"
                          : row.contactEmail || "无"}
                      </td>
                      {showTeams && (
                        <td>
                          {row.teams
                            ?.map((t) => t.displayName || t.name)
                            .join("、") || (row.teams ? "无" : "未核实")}
                        </td>
                      )}
                      <td>
                        {row.isAdmin === true && (
                          <strong className="members-admin">管理员</strong>
                        )}
                        <RoleNames roles={row.roles} retry={retry} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <ul className="members-list rounded-lg border">
                {value!.items.map((row) => (
                  <li key={row.user.id}>{renderRow(row)}</li>
                ))}
              </ul>
            )
          ) : (
            <p>{q ? "没有匹配的成员" : "暂无可见成员"}</p>
          )}
          <div className="flex justify-end gap-3 text-sm">
            {after && (
              <button
                className="members-link"
                type="button"
                disabled={disabled}
                onClick={() => setPages((p) => p.slice(0, -1))}
              >
                上一页
              </button>
            )}
            {value!.next && (
              <button
                className="members-link"
                type="button"
                disabled={disabled}
                onClick={() => setPages([...pages, value!.next!])}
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
      className={`members-row ${className}`}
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
      table
      renderRow={(row) => (
        <button
          type="button"
          className="members-row members-name"
          aria-label={
            row.user.displayName
              ? row.user.displayName + " " + row.user.name
              : row.user.name
          }
          ref={(button) => restoreFocus?.(row.user.id, button)}
          onClick={() => openMember(row.user.id)}
        >
          <span className="members-avatar" aria-hidden>
            {Array.from(row.user.displayName || row.user.name)[0]}
          </span>
          <span>
            {row.user.displayName || row.user.name}
            {row.user.displayName && row.user.displayName !== row.user.name && (
              <small className="block">{row.user.name}</small>
            )}
          </span>
        </button>
      )}
    />
  );
}
