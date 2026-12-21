import type { MemberScope } from "./detailInvalidation";
import { TeamAssets } from "./TeamAssets";
import { Fragment, useRef, useState, useCallback, useEffect } from "react";
import type {
  ApiError,
  MemberTeamNode,
  MemberOrganization,
  MemberTeamDetail,
} from "@contexture/ts-api";
import { bff } from "../../api";
import { Failure, MemberButton, type RestoreFocus } from "./MemberDirectory";
import { personaLabel as personaName } from "../personas/label";
import { useTeamRead, pathSerializer } from "./teamQuery";

export type TreePosition = {
  filter?: string;
  selection?: Selection;
  expanded: string[];
  pages?: string[];
  loaded?: string[];
};
type Props = MemberScope & {
  initial?: TreePosition;
  save?: (position: TreePosition) => void;
  initialTeamId?: string;
  users: boolean;
  openMember: (id: string) => void;
  restoreFocus?: RestoreFocus;
  domainFqn?: string | null;
};
type TreeProps = {
  users: boolean;
  filter: string;
  selected?: string;
  choose: (node: MemberTeamNode) => void;
  expanded: Set<string>;
  toggle: (key: string) => void;
  loaded: Set<string>;
  showPage: (cursor: string) => void;
  parent?: string[];
};
function Level({
  after,
  matched = false,
  ...props
}: TreeProps & { after?: string; matched?: boolean }) {
  const { parent, choose, selected, expanded, toggle } = props;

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
  // 只沿已核实路径在同级续页查找，一旦遇到该段就停止自动翻页。
  const selectedPath = selected?.split(",") ?? [];
  const depth = parent?.length ?? 0;
  const target = parent?.some((value, i) => selectedPath[i] !== value)
    ? undefined
    : selectedPath[depth];
  const found =
    matched || !!value?.items.some((node) => node.team.id === target);
  const { loaded, showPage } = props;
  const cursor = value?.next;
  useEffect(() => {
    if (target && cursor && !found && !loaded.has(cursor)) showPage(cursor);
  }, [target, cursor, found, loaded, showPage]);
  if (error)
    return (
      <tr>
        <td colSpan={props.users ? 6 : 5}>
          <Failure error={error} retry={retry} />
        </td>
      </tr>
    );
  if (!value)
    return (
      <tr>
        <td colSpan={props.users ? 6 : 5}>
          <p role="status">加载中…</p>
        </td>
      </tr>
    );
  return (
    <>
      {value.items.length === 0 && (
        <tr>
          <td colSpan={props.users ? 6 : 5}>暂无可见团队</td>
        </tr>
      )}
      {value.items.map((node) => {
        const key = node.path.join(",");
        const name = node.team.displayName || node.team.name;
        return (
          <Fragment key={key}>
            <tr
              data-path={key}
              hidden={
                !!props.filter &&
                !expanded.has(key) &&
                ![name, node.team.name].some((n) =>
                  n.toLocaleLowerCase().includes(props.filter),
                )
              }
            >
              <td style={{ paddingInlineStart: 8 + Math.min(depth, 5) * 12 }}>
                <div className="flex items-center gap-1 py-1">
                  {node.hasVisibleChildren ? (
                    <button
                      type="button"
                      className="members-icon"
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
                    className="members-node truncate"
                    aria-current={selected === key}
                    onClick={() => choose(node)}
                  >
                    {name}
                  </button>
                </div>
              </td>
              <td>{node.teamType}</td>
              <td>{node.childCount ?? "未核实"}</td>
              {props.users && <td>{node.userCount ?? "未核实"}</td>}
              <td>
                {node.teamType === "Group"
                  ? (node.assetCount ?? "未核实")
                  : "—"}
              </td>
              <td>{field(node.description)}</td>
            </tr>
            {node.hasVisibleChildren && expanded.has(key) && (
              <Level {...props} parent={node.path} />
            )}
          </Fragment>
        );
      })}
      {value.next &&
        (props.loaded.has(value.next) ? (
          <Level {...props} after={value.next} matched={found} />
        ) : (
          <tr>
            <td colSpan={props.users ? 6 : 5}>
              <button
                className="members-link"
                type="button"
                onClick={() => props.showPage(value.next!)}
              >
                加载更多团队
              </button>
            </td>
          </tr>
        ))}
    </>
  );
}

type Paging = { pages: string[]; setPages: (pages: string[]) => void };
function Users({
  epoch,
  signal,
  restrict,
  pages,
  setPages,
  node,
  openMember,
  restoreFocus,
}: {
  node: MemberTeamNode;
  restrict: (error: ApiError) => void;
  openMember: Props["openMember"];
  restoreFocus?: RestoreFocus;
} & Paging &
  MemberScope) {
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
    restrict,
    { epoch, signal },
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
        <MemberButton
          key={row.user.id}
          row={row}
          openMember={openMember}
          restoreFocus={restoreFocus}
          className="flex w-full items-center gap-2 py-2"
        />
      ))}
      {!value.items.length && <p>暂无可见成员</p>}
      {after && (
        <button
          className="members-link"
          type="button"
          onClick={() => setPages(pages.slice(0, -1))}
        >
          上一页
        </button>
      )}
      {value.next && (
        <button
          className="members-link"
          type="button"
          onClick={() => setPages([...pages, value.next!])}
        >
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
function field(value?: string) {
  return value === undefined ? "未核实" : value || "无";
}
function OverviewFields({
  data,
  users,
}: {
  data: MemberOrganization;
  users: boolean;
}) {
  const owners = data.owners?.filter((owner) => users || owner.type === "team");
  return (
    <>
      <div>
        <dt>域</dt>
        <dd>{field(data.domains?.map((domain) => domain.name).join("、"))}</dd>
      </div>
      <div>
        <dt>所有者</dt>
        <dd>
          {owners?.length !== data.owners?.length && !owners?.length
            ? "未核实"
            : field(
                owners
                  ?.map((owner) => owner.displayName || owner.name || "未核实")
                  .join("、"),
              )}
        </dd>
      </div>
      <div>
        <dt>电子邮箱</dt>
        <dd>{field(data.email)}</dd>
      </div>
      <div>
        <dt>订阅</dt>
        <dd>{field(data.subscription)}</dd>
      </div>
      {users && (
        <div>
          <dt>可见用户数</dt>
          <dd>{data.userCount ?? "未核实"}</dd>
        </div>
      )}
      <div className="members-description">
        <dt>描述</dt>
        <dd>{field(data.description)}</dd>
      </div>
    </>
  );
}
function readOrganization(signal: AbortSignal) {
  return bff.GET("/bff/v1/members/organization", { signal });
}
function Organization({ users, signal }: Pick<Props, "users" | "signal">) {
  const { value, error, retry } = useTeamRead(
    "organization",
    readOrganization,
    undefined,
    { signal },
  );
  return (
    <section aria-label="组织概览" className="members-organization space-y-3">
      {error ? (
        <Failure error={error} retry={retry} />
      ) : value ? (
        <>
          <h3>{field(value.name)}</h3>
          <dl>
            <OverviewFields users={users} data={value} />
          </dl>
        </>
      ) : (
        <p role="status">加载中…</p>
      )}
    </section>
  );
}
type RosterAccess = {
  userFailure?: ApiError;
  deny: (failure: ApiError | undefined) => void;
};
function TeamInfo({
  userFailure,
  deny,
  epoch,
  signal,
  pages,
  setPages,
  domainFqn,
  data,
  reveal,
  users,
  openMember,
  restoreFocus,
  retry,
}: {
  data: MemberTeamDetail;
  retry: () => void;
  reveal: (title: HTMLHeadingElement | null) => void;
} & Props &
  Paging &
  RosterAccess) {
  const restrict = useCallback(
    (error: ApiError) => {
      setPages([]);
      deny(error);
    },
    [setPages, deny],
  );
  const { node, defaultRoles: roles, defaultPersona: persona } = data;
  const block = (state: string) =>
    state === "denied" ? (
      "访问受限"
    ) : (
      <button className="members-link" type="button" onClick={retry}>
        加载失败，重试
      </button>
    );
  return (
    <article className="min-w-0 space-y-3">
      <h2 ref={reveal} tabIndex={-1} className="font-semibold">
        {node.team.displayName || node.team.name}
      </h2>
      <h3 className="font-medium">团队信息</h3>
      <dl>
        <div>
          <dt>团队类型</dt>
          <dd>
            {types[node.teamType]} · {node.teamType}
          </dd>
        </div>
        <div>
          <dt>默认角色</dt>
          <dd>
            {roles.state === "ready"
              ? roles.value.map((r) => r.displayName || r.name).join("、") ||
                "未设置"
              : block(roles.state)}
          </dd>
        </div>
        {node.teamType === "Group" && persona && (
          <div>
            <dt>默认 Persona</dt>
            <dd>
              {persona.state === "ready"
                ? persona.value
                  ? personaName(persona.value)
                  : "未设置"
                : block(persona.state)}
            </dd>
          </div>
        )}
        <OverviewFields data={data} users={users && !userFailure} />
      </dl>
      {users &&
        (userFailure ? (
          <Failure error={userFailure} retry={() => deny(undefined)} />
        ) : (
          <Users
            epoch={epoch}
            signal={signal}
            restrict={restrict}
            pages={pages}
            setPages={setPages}
            key={node.path.join(",")}
            node={node}
            restoreFocus={restoreFocus}
            openMember={openMember}
          />
        ))}
      <TeamAssets
        node={node}
        domainFqn={domainFqn}
        users={users && !userFailure}
      />
    </article>
  );
}
type Selection = { teamId: string; path?: string[] };
function SelectionPanel({
  selection,
  located,
  lost,
  ...props
}: Props &
  Paging &
  RosterAccess & {
    reveal: (title: HTMLHeadingElement | null) => void;
    selection: Selection;
    lost: (error: ApiError) => void;
    located: (path: string[]) => void;
  }) {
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
  const { value, error, retry } = useTeamRead(
    JSON.stringify(selection),
    load,
    lost,
  );
  useEffect(() => {
    if (value && !path) located(value.node.path);
  }, [value, path, located]);
  if (error) return <Failure error={error} retry={retry} />;
  return value && path ? (
    <TeamInfo key={path.join(",")} {...props} data={value} retry={retry} />
  ) : (
    <p role="status">加载中…</p>
  );
}
export function TeamDirectory(props: Props) {
  // 只定位用户刚选中的团队。重读或从成员详情返回时保留原焦点。
  const pending = useRef(false);
  const title = useRef<HTMLHeadingElement | null>(null);
  const reveal = useCallback((heading: HTMLHeadingElement | null) => {
    title.current = heading;
    if (heading && pending.current) {
      pending.current = false;
      heading.focus({ preventScroll: true });
      heading.scrollIntoView?.({ block: "start" });
    }
  }, []);
  const [filter, setFilter] = useState(props.initial?.filter ?? "");
  const [selection, setSelection] = useState<Selection | undefined>(
    props.initial?.selection ??
      (props.initialTeamId ? { teamId: props.initialTeamId } : undefined),
  );
  const [expanded, expand] = useState(new Set<string>(props.initial?.expanded));
  const [pages, setPages] = useState(
    props.users ? (props.initial?.pages ?? []) : [],
  );
  const [loaded, setLoaded] = useState(new Set(props.initial?.loaded));
  const [unavailable, setUnavailable] = useState<ApiError>();
  const lost = useCallback((error: ApiError) => {
    setSelection(undefined);
    setPages([]);
    setUnavailable(error);
  }, []);
  const [revision, restart] = useState(0);
  const [userFailure, deny] = useState<ApiError>();
  const showUsers = props.users && !userFailure;
  const retryUsers = useCallback((error: ApiError | undefined) => {
    deny(error);
    if (!error) restart((n) => n + 1);
  }, []);
  const { save } = props;
  useEffect(
    () =>
      save?.({
        filter,
        selection,
        expanded: [...expanded],
        pages,
        loaded: [...loaded],
      }),
    [filter, selection, expanded, pages, loaded, save],
  );
  const locate = useCallback((path: string[]) => {
    expand(
      new Set(path.slice(0, -1).map((_, i) => path.slice(0, i + 1).join(","))),
    );
    setSelection({ teamId: path[path.length - 1], path });
  }, []);
  return (
    <div className="members-view members-teams space-y-4 text-sm">
      <Organization users={showUsers} key={revision} signal={props.signal} />
      <nav aria-label="团队树" className="members-sheet">
        <input
          className="members-search"
          type="search"
          placeholder="筛选已加载的团队"
          aria-label="筛选已加载的团队"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
        />
        {filter.trim() && (
          <p role="status">
            仅筛选已加载的团队，保留展开的上级。可清空筛选后展开或加载更多。
          </p>
        )}
        <table aria-label="团队列表">
          <thead>
            <tr>
              <th>团队</th>
              <th>类型</th>
              <th>子团队</th>
              {showUsers && <th>用户</th>}
              <th>资产</th>
              <th>描述</th>
            </tr>
          </thead>
          <tbody>
            <Level
              users={showUsers}
              filter={filter.trim().toLocaleLowerCase()}
              key={revision}
              selected={selection?.path?.join(",")}
              loaded={loaded}
              showPage={(cursor) =>
                setLoaded((old) => new Set(old).add(cursor))
              }
              choose={(n) => {
                pending.current = true;
                if (selection?.path?.join(",") === n.path.join(","))
                  reveal(title.current);
                setUnavailable(undefined);
                setPages([]);
                setSelection({ teamId: n.team.id, path: n.path });
              }}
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
          </tbody>
        </table>
      </nav>
      {unavailable ? (
        <Failure
          error={unavailable}
          retry={() => {
            setUnavailable(undefined);
            setLoaded(new Set());
            expand(new Set());
            restart((n) => n + 1);
          }}
        />
      ) : selection ? (
        <SelectionPanel
          key={revision}
          deny={retryUsers}
          userFailure={userFailure}
          reveal={reveal}
          lost={lost}
          {...props}
          pages={pages}
          setPages={setPages}
          selection={selection}
          located={locate}
        />
      ) : null}
    </div>
  );
}
