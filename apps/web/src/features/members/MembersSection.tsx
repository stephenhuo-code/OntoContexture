import type { ApiError } from "@contexture/ts-api";
import { MemberAccessLoss } from "./memberAccess";
import { Failure } from "./MemberDirectory";
import { useState, useEffect, useRef, useCallback } from "react";
import { MemberDirectory, type SearchPosition } from "./MemberDirectory";
import { MemberDetailDialog } from "./MemberDetailDialog";
import { TeamDirectory, type TreePosition } from "./TeamDirectory";

function CategoryIcon({ kind }: { kind: string }) {
  return (
    <svg
      width="22"
      height="22"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.5"
      strokeLinecap="round"
    >
      {kind === "团队" ? (
        <>
          <circle cx="12" cy="8" r="3.5" />
          <path d="M5 20v-1a5 5 0 0 1 5-5h4a5 5 0 0 1 5 5v1M5 7a3 3 0 0 0 0 6m14-6a3 3 0 0 1 0 6M1 19a4 4 0 0 1 3-4m19 4a4 4 0 0 0-3-4" />
        </>
      ) : kind === "管理员" ? (
        <>
          <circle cx="9" cy="7" r="4" />
          <path d="M2 21v-2a6 6 0 0 1 6-6h2M18 12l1.6 3.2 3.4.5-2.5 2.5.6 3.5-3.1-1.6-3.1 1.6.6-3.5-2.5-2.5 3.4-.5z" />
        </>
      ) : (
        <>
          <circle cx="12" cy="7" r="4" />
          <path d="M4 21v-2a5 5 0 0 1 5-5h6a5 5 0 0 1 5 5v2" />
        </>
      )}
    </svg>
  );
}
const descriptions = {
  团队: "按组织层级查看团队及其可见信息。",
  管理员: "查看组织中的管理员及其个人资料。",
  用户: "按姓名或用户名查找成员，查看个人资料。",
};
function Title({ kind }: { kind?: keyof typeof descriptions }) {
  return (
    <div className="members-title">
      <span className="account-heading-icon" aria-hidden>
        <CategoryIcon kind={kind ?? "团队"} />
      </span>
      <div>
        <h2>{kind === "团队" ? "组织" : (kind ?? "成员与团队")}</h2>
        <p>{kind ? descriptions[kind] : "查看组织中的团队和成员。"}</p>
      </div>
    </div>
  );
}
type Access = "visible" | "denied" | "unknown";
type Props = {
  access?: { memberUsers: Access; memberTeams: Access };
  target: { section: string; initialTeamId?: string; userId?: string };
  epoch: number;
  signal: AbortSignal;
  openMember: (userId: string) => void;
  back: () => void;
  pushLayer: (dismiss: () => void) => () => void;
  remember: (value: unknown) => void;
  restored?: unknown;
  domainFqn?: string | null;
};
type Position =
  | { tab: "用户" | "管理员"; value: SearchPosition }
  | { tab: "团队"; value: TreePosition };
function strings(value: unknown): value is string[] {
  return Array.isArray(value) && value.every((v) => typeof v === "string");
}
function restore(data: unknown): Position | undefined {
  if (
    !data ||
    typeof data !== "object" ||
    !("tab" in data) ||
    !("value" in data)
  )
    return;
  const value = data.value;
  if (!value || typeof value !== "object") return;
  if (
    (data.tab === "用户" || data.tab === "管理员") &&
    "input" in value &&
    typeof value.input === "string" &&
    "pages" in value &&
    strings(value.pages)
  )
    return { tab: data.tab, value: { input: value.input, pages: value.pages } };
  if (data.tab === "团队" && "expanded" in value && strings(value.expanded)) {
    const selection = "selection" in value ? value.selection : undefined;
    if (
      selection &&
      typeof selection === "object" &&
      "teamId" in selection &&
      typeof selection.teamId === "string" &&
      "path" in selection &&
      strings(selection.path)
    )
      return {
        tab: "团队",
        value: {
          filter:
            "filter" in value && typeof value.filter === "string"
              ? value.filter
              : "",
          expanded: value.expanded,
          loaded:
            "loaded" in value && strings(value.loaded) ? value.loaded : [],
          pages: "pages" in value && strings(value.pages) ? value.pages : [],
          selection: { teamId: selection.teamId, path: selection.path },
        },
      };
  }
}
export function MembersAdapter(props: Props) {
  const [expired, setExpired] = useState<AbortSignal>();
  const { signal, epoch, access, target } = props;
  useEffect(() => {
    const expire = () => setExpired(signal);
    signal.addEventListener("abort", expire, { once: true });
    return () => signal.removeEventListener("abort", expire);
  }, [signal]);
  if (expired === signal || signal.aborted || target.section !== "members")
    return null;
  if (target.initialTeamId && target.userId)
    return (
      <p role="alert" className="members-view">
        无效的成员与团队入口。
      </p>
    );
  return (
    <MembersSection key={JSON.stringify([epoch, target, access])} {...props} />
  );
}
export function MembersSection(props: Props) {
  const { access, target, epoch, signal, openMember, back, pushLayer } = props;
  const users = access?.memberUsers === "visible";
  const teams = access?.memberTeams === "visible";
  const [position, setPosition] = useState(() => restore(props.restored));
  const [directory, enter] = useState(!!target.initialTeamId || !!position);
  const [tab, select] = useState<keyof typeof descriptions>(
    (teams && (target.initialTeamId || position?.tab === "团队")) || !users
      ? "团队"
      : position?.tab === "管理员"
        ? "管理员"
        : "用户",
  );
  const current = useRef(position);
  const restored = props.restored;
  const focus = useRef(
    users &&
      position &&
      restored &&
      typeof restored === "object" &&
      "focus" in restored &&
      typeof restored.focus === "string"
      ? restored.focus
      : undefined,
  );
  function remember(next: Position | undefined) {
    current.current = next;
    props.remember(next);
  }
  function show(userId: string) {
    props.remember({ ...current.current, focus: userId });
    openMember(userId);
  }
  function restoreFocus(id: string, button: HTMLButtonElement | null) {
    if (button && focus.current === id) {
      button.focus();
      focus.current = undefined;
    }
  }
  const [failure, setFailure] = useState<ApiError>();
  const { remember: save } = props;
  const invalidate = useCallback(
    (error: ApiError) => {
      current.current = undefined;
      focus.current = undefined;
      setPosition(undefined);
      save(undefined);
      setFailure(error);
    },
    [save],
  );
  const returnFocus = useRef(false);
  function home() {
    remember(undefined);
    setPosition(undefined);
    focus.current = undefined;
    returnFocus.current = true;
    enter(false);
  }
  const id = target.userId;
  const unregister = useRef<(() => void) | undefined>(undefined);
  const close = useCallback(() => {
    unregister.current?.();
    unregister.current = undefined;
    if (!signal.aborted) back();
  }, [signal, back]);
  useEffect(() => {
    if (!id || !users) return;
    const remove = pushLayer(close);
    unregister.current = remove;
    return () => {
      if (unregister.current === remove) {
        remove();
        unregister.current = undefined;
      }
    };
  }, [id, users, pushLayer, close]);
  if (
    (!users && !teams) ||
    (id && !users) ||
    (target.initialTeamId && !teams)
  ) {
    const unknown =
      !access ||
      access.memberUsers === "unknown" ||
      access.memberTeams === "unknown";
    return (
      <p role="alert" className="members-view">
        {unknown ? "暂时无法确认查看权限，请重试。" : "没有查看权限。"}
      </p>
    );
  }
  if (failure)
    return <Failure error={failure} retry={() => setFailure(undefined)} />;
  if (id)
    return (
      <MemberAccessLoss.Provider value={invalidate}>
        <MemberDetailDialog
          userId={id}
          epoch={epoch}
          signal={signal}
          onClose={close}
        />
      </MemberAccessLoss.Provider>
    );
  if (!directory)
    return (
      <section className="members-view members-home">
        <Title />
        <nav aria-label="成员分类" className="members-cards">
          {(["团队", "用户", "管理员"] as const).map(
            (kind) =>
              (kind === "团队" ? teams : users) && (
                <button
                  type="button"
                  key={kind}
                  ref={(button) => {
                    if (button && returnFocus.current && kind === tab) {
                      button.focus();
                      returnFocus.current = false;
                    }
                  }}
                  aria-label={kind}
                  onClick={() => {
                    select(kind);
                    enter(true);
                  }}
                >
                  <span aria-hidden className="members-badge">
                    <CategoryIcon kind={kind} />
                  </span>
                  <span>
                    <strong>{kind}</strong>
                    <small>{descriptions[kind]}</small>
                  </span>
                </button>
              ),
          )}
        </nav>
      </section>
    );
  return (
    <MemberAccessLoss.Provider value={invalidate}>
      <section
        className="members-view members-directory space-y-4"
        onKeyDown={(event) => {
          if (
            event.key === "Escape" &&
            !event.nativeEvent.isComposing &&
            !target.initialTeamId
          ) {
            event.preventDefault();
            home();
          }
        }}
      >
        <div className="members-top">
          <Title kind={tab} />
          <button
            type="button"
            className="members-link"
            autoFocus={!position && !target.initialTeamId}
            onClick={home}
          >
            <span aria-hidden>← </span>返回成员分类
          </button>
        </div>
        {tab !== "团队" ? (
          <MemberDirectory
            epoch={epoch}
            signal={signal}
            openMember={show}
            restoreFocus={restoreFocus}
            adminsOnly={tab === "管理员"}
            showTeams={teams}
            initial={position?.tab === tab ? position.value : undefined}
            save={(value) => remember({ tab, value })}
          />
        ) : (
          <TeamDirectory
            epoch={epoch}
            signal={signal}
            initial={position?.tab === "团队" ? position.value : undefined}
            save={(value) => remember({ tab: "团队", value })}
            initialTeamId={target.initialTeamId}
            users={users}
            openMember={show}
            restoreFocus={restoreFocus}
            domainFqn={props.domainFqn}
          />
        )}
      </section>
    </MemberAccessLoss.Provider>
  );
}
