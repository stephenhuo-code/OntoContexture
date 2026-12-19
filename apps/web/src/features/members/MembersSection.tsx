import type { ApiError } from "@contexture/ts-api";
import { MemberAccessLoss } from "./memberAccess";
import { Failure } from "./MemberDirectory";
import { useState, useEffect, useRef, useCallback } from "react";
import { MemberDirectory, type SearchPosition } from "./MemberDirectory";
import { MemberDetailDialog } from "./MemberDetailDialog";
import { TeamDirectory, type TreePosition } from "./TeamDirectory";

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
  { tab: "用户"; value: SearchPosition } | { tab: "团队"; value: TreePosition };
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
    data.tab === "用户" &&
    "input" in value &&
    typeof value.input === "string" &&
    "pages" in value &&
    strings(value.pages)
  )
    return { tab: "用户", value: { input: value.input, pages: value.pages } };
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
  const [tab, select] = useState(
    (teams && (target.initialTeamId || position?.tab === "团队")) || !users
      ? "团队"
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
  return (
    <MemberAccessLoss.Provider value={invalidate}>
      <section className="members-view space-y-4">
        <div role="tablist" className="members-tabs flex gap-5">
          {(["用户", "团队"] as const).map(
            (t) =>
              (t === "用户" ? users : teams) && (
                <button
                  key={t}
                  type="button"
                  role="tab"
                  aria-selected={tab === t}
                  className="members-tab"
                  onClick={() => {
                    if (t !== tab) {
                      select(t);
                      setPosition(undefined);
                      focus.current = undefined;
                      remember(undefined);
                    }
                  }}
                >
                  {t}
                </button>
              ),
          )}
        </div>
        {tab === "用户" ? (
          <MemberDirectory
            epoch={epoch}
            signal={signal}
            openMember={show}
            restoreFocus={restoreFocus}
            initial={position?.tab === "用户" ? position.value : undefined}
            save={(value) => remember({ tab: "用户", value })}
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
