import { createPortal } from "react-dom";
import { useCallback, useMemo } from "react";
import type { MemberTeamNode } from "@contexture/ts-api";
import { bff } from "../../api";
import { pathSerializer, useTeamRead } from "./teamQuery";
import { Failure } from "./MemberDirectory";

type Jump = (path: string[]) => void;
function Ancestor({
  path,
  index,
  jump,
}: {
  path: string[];
  index: number;
  jump: Jump;
}) {
  const prefix = useMemo(() => path.slice(0, index + 1), [path, index]);
  const teamId = path[index];
  const load = useCallback(
    (signal: AbortSignal) =>
      bff.GET("/bff/v1/members/teams/{teamId}", {
        params: { path: { teamId }, query: { path: prefix } },
        signal,
        querySerializer: pathSerializer,
      }),
    [prefix, teamId],
  );
  const { value, error, retry } = useTeamRead(prefix.join(","), load);
  if (error) return <Failure error={error} retry={retry} />;
  const node = value?.node;
  if (
    !node ||
    node.team.id !== teamId ||
    node.path.join(",") !== prefix.join(",")
  )
    return null;
  return (
    <button type="button" onClick={() => jump(prefix)}>
      {node.team.displayName || node.team.name}
    </button>
  );
}
export function TeamPath({
  host,
  home,
  organization,
  node,
  jump,
}: {
  host?: HTMLElement | null;
  home?: () => void;
  organization?: () => void;
  node?: MemberTeamNode;
  jump?: Jump;
}) {
  const trail = (
    <nav className="members-path" aria-label="成员路径">
      {home && (
        <button type="button" onClick={home}>
          成员与团队
        </button>
      )}
      {organization ? (
        <button type="button" onClick={organization}>
          组织
        </button>
      ) : (
        <span aria-current="page">组织</span>
      )}
      {node &&
        jump &&
        node.path
          .slice(0, -1)
          .map((id, index) => (
            <Ancestor key={id} path={node.path} index={index} jump={jump} />
          ))}
      {node && (
        <span aria-current="page">
          {node.team.displayName || node.team.name}
        </span>
      )}
    </nav>
  );
  return host ? createPortal(trail, host) : trail;
}
