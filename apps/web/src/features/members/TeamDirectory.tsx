import { TeamAssets } from "./TeamAssets";
import { useState, useCallback, useEffect } from "react";
import type { MemberTeamNode, MemberTeamDetail } from "@contexture/ts-api";
import { bff } from "../../api";
import { Failure, MemberLabel } from "./MemberDirectory";
import { personaName } from "./MemberDetailDialog";
import { useTeamRead, pathSerializer } from "./teamQuery";

export type TreePosition = { selection?: Selection; expanded: string[] };
type Props = {
  initial?: TreePosition;
  save?: (position: TreePosition) => void;
  initialTeamId?: string;
  users: boolean;
  openMember: (id: string) => void;
  domainFqn?: string | null;
};
type TreeProps = {
  selected?: string;
  choose: (node: MemberTeamNode) => void;
  expanded: Set<string>;
  toggle: (key: string) => void;
  parent?: string[];
};
function Level({ after, ...props }: TreeProps & { after?: string }) {
  const { parent, choose, selected, expanded, toggle } = props;
  const [more, showMore] = useState(false);
  const load = useCallback(
    (signal: AbortSignal) =>
      bff.GET("/bff/v1/members/teams", {
        params: { query: { parentPath: parent, after } },
        querySerializer: pathSerializer,
        signal,
      }),
    [parent, after],
  );
  const { value, error, retry } = useTeamRead(
    JSON.stringify([parent, after]),
    load,
  );
  if (error) return <Failure error={error} retry={retry} />;
  if (!value) return <p role="status">加载中…</p>;
  return (
    <ul className={parent ? "pl-3" : ""}>
      {value.items.length === 0 && <li>暂无可见团队</li>}
      {value.items.map((node) => {
        const key = node.path.join(",");
        const name = node.team.displayName || node.team.name;
        return (
          <li key={key}>
            <div className="flex items-center gap-1 py-1">
              {node.hasVisibleChildren ? (
                <button
                  type="button"
                  aria-expanded={expanded.has(key)}
                  aria-label={(expanded.has(key) ? "收起" : "展开") + name}
                  onClick={() => toggle(key)}
                >
                  {expanded.has(key) ? "⌄" : "›"}
                </button>
              ) : (
                <span className="w-2" />
              )}
              <button
                type="button"
                className="truncate rounded px-2 py-1 aria-current:bg-slate-100 aria-current:text-brand"
                aria-current={selected === key}
                onClick={() => choose(node)}
              >
                {name}
              </button>
            </div>
            {node.hasVisibleChildren && expanded.has(key) && (
              <Level {...props} parent={node.path} />
            )}
          </li>
        );
      })}
      {value.next && (
        <li>
          {more ? (
            <Level {...props} after={value.next} />
          ) : (
            <button type="button" onClick={() => showMore(true)}>
              加载更多团队
            </button>
          )}
        </li>
      )}
    </ul>
  );
}

function Users({
  node,
  openMember,
}: {
  node: MemberTeamNode;
  openMember: Props["openMember"];
}) {
  const [pages, setPages] = useState<string[]>([]);
  const after = pages.at(-1);
  const load = useCallback(
    (signal: AbortSignal) =>
      bff.GET("/bff/v1/members/teams/{teamId}/users", {
        params: {
          path: { teamId: node.team.id },
          query: { path: node.path, after },
        },
        querySerializer: pathSerializer,
        signal,
      }),
    [node, after],
  );
  const { value, error, retry } = useTeamRead(
    JSON.stringify([node.path, after]),
    load,
  );
  if (error)
    return (
      <Failure
        error={error}
        retry={() => {
          if (error.code === "members.changed") setPages([]);
          retry();
        }}
      />
    );
  if (!value) return <p role="status">加载中…</p>;
  return (
    <>
      <h3>{node.teamType === "Group" ? "成员" : "成员（含下级团队）"}</h3>
      {value.items.map((row) => (
        <button
          key={row.user.id}
          type="button"
          className="flex w-full items-center gap-2 py-2"
          onClick={() => openMember(row.user.id)}
        >
          <MemberLabel row={row} />
        </button>
      ))}
      {!value.items.length && <p>暂无可见成员</p>}
      {after && (
        <button type="button" onClick={() => setPages((p) => p.slice(0, -1))}>
          上一页
        </button>
      )}
      {value.next && (
        <button type="button" onClick={() => setPages([...pages, value.next!])}>
          下一页
        </button>
      )}
    </>
  );
}
const types = {
  BusinessUnit: "业务单元",
  Department: "部门",
  Division: "分部",
  Group: "组",
};
function TeamInfo({
  domainFqn,
  data,
  users,
  openMember,
  retry,
}: { data: MemberTeamDetail; retry: () => void } & Props) {
  const { node, defaultRoles: roles, defaultPersona: persona } = data;
  const block = (state: string) =>
    state === "denied" ? (
      "访问受限"
    ) : (
      <button type="button" onClick={retry}>
        加载失败，重试
      </button>
    );
  return (
    <article className="min-w-0 space-y-3">
      <h2 className="font-semibold">
        {node.team.displayName || node.team.name}
      </h2>
      <p>{types[node.teamType]}</p>
      <dl className="space-y-2">
        <dt>默认角色</dt>
        <dd>
          {roles.state === "ready"
            ? roles.value.map((r) => r.displayName || r.name).join("、") || "无"
            : block(roles.state)}
        </dd>
        {node.teamType === "Group" && persona && (
          <>
            <dt>默认 Persona</dt>
            <dd>
              {persona.state === "ready"
                ? persona.value
                  ? personaName(persona.value)
                  : "无"
                : block(persona.state)}
            </dd>
          </>
        )}
      </dl>
      {users && (
        <Users key={node.path.join(",")} node={node} openMember={openMember} />
      )}
      <TeamAssets node={node} domainFqn={domainFqn} users={users} />
    </article>
  );
}
type Selection = { teamId: string; path?: string[] };
function SelectionPanel({
  selection,
  located,
  ...props
}: Props & { selection: Selection; located: (path: string[]) => void }) {
  const { teamId, path } = selection;
  const load = useCallback(
    (signal: AbortSignal) =>
      bff.GET("/bff/v1/members/teams/{teamId}", {
        params: { path: { teamId }, query: { path } },
        signal,
        querySerializer: pathSerializer,
      }),
    [teamId, path],
  );
  const { value, error, retry } = useTeamRead(JSON.stringify(selection), load);
  useEffect(() => {
    if (value && !path) located(value.node.path);
  }, [value, path, located]);
  if (error) return <Failure error={error} retry={retry} />;
  return value ? (
    <TeamInfo {...props} data={value} retry={retry} />
  ) : (
    <p role="status">加载中…</p>
  );
}
export function TeamDirectory(props: Props) {
  const [selection, setSelection] = useState<Selection | undefined>(
    props.initial?.selection ??
      (props.initialTeamId ? { teamId: props.initialTeamId } : undefined),
  );
  const [expanded, expand] = useState(new Set<string>(props.initial?.expanded));
  const { save } = props;
  useEffect(
    () => save?.({ selection, expanded: [...expanded] }),
    [selection, expanded, save],
  );
  const locate = useCallback((path: string[]) => {
    expand(
      new Set(path.slice(0, -1).map((_, i) => path.slice(0, i + 1).join(","))),
    );
    setSelection({ teamId: path[path.length - 1], path });
  }, []);
  return (
    <div className="grid gap-5 text-sm md:grid-cols-[minmax(9rem,1fr)_2fr]">
      <nav aria-label="团队树">
        <h2 className="font-semibold">组织</h2>
        <Level
          selected={selection?.path?.join(",")}
          choose={(n) => setSelection({ teamId: n.team.id, path: n.path })}
          expanded={expanded}
          toggle={(key) =>
            expand((old) => {
              const next = new Set(old);
              if (next.has(key)) next.delete(key);
              else next.add(key);
              return next;
            })
          }
        />
      </nav>
      {selection ? (
        <SelectionPanel {...props} selection={selection} located={locate} />
      ) : (
        <p>请选择团队</p>
      )}
    </div>
  );
}
