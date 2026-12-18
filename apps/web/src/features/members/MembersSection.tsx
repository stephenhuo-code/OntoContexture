import { useState, useEffect } from "react";
import { MemberDirectory } from "./MemberDirectory";
import { MemberDetailDialog } from "./MemberDetailDialog";
import { TeamDirectory } from "./TeamDirectory";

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
  return (
    <MembersSection key={JSON.stringify([epoch, target, access])} {...props} />
  );
}
export function MembersSection(props: Props) {
  const { access, target, epoch, signal, openMember, back, pushLayer } = props;
  const users = access?.memberUsers === "visible";
  const teams = access?.memberTeams === "visible";
  const [tab, select] = useState(
    target.initialTeamId || !users ? "团队" : "用户",
  );
  const id = target.userId;
  useEffect(() => {
    if (id && users) return pushLayer(back);
  }, [id, users, pushLayer, back]);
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
      <p role="alert">
        {unknown ? "暂时无法确认查看权限，请重试。" : "没有查看权限。"}
      </p>
    );
  }
  if (id)
    return (
      <MemberDetailDialog
        userId={id}
        epoch={epoch}
        signal={signal}
        onClose={back}
      />
    );
  return (
    <section className="space-y-4">
      <h1 className="text-lg font-semibold">成员与团队</h1>
      <div role="tablist" className="flex gap-5 border-b border-slate-200">
        {(["用户", "团队"] as const).map(
          (t) =>
            (t === "用户" ? users : teams) && (
              <button
                key={t}
                type="button"
                role="tab"
                aria-selected={tab === t}
                className="border-b-2 border-transparent pb-2 aria-selected:border-current aria-selected:text-brand"
                onClick={() => select(t)}
              >
                {t}
              </button>
            ),
        )}
      </div>
      {tab === "用户" ? (
        <MemberDirectory openMember={openMember} />
      ) : (
        <TeamDirectory
          initialTeamId={target.initialTeamId}
          users={users}
          openMember={openMember}
          domainFqn={props.domainFqn}
        />
      )}
    </section>
  );
}
