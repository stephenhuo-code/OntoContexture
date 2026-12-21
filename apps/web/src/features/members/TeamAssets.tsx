import { useCallback, useRef, useState } from "react";
import type {
  MemberTeamNode,
  ApiError,
  MemberTeamAssetSummary,
} from "@contexture/ts-api";
import { bff } from "../../api";
import { Failure } from "./MemberDirectory";
import { pathSerializer, useTeamRead } from "./teamQuery";

type Props = {
  node: MemberTeamNode;
  users: boolean;
  domainFqn?: string | null;
};
type PanelProps = Props & { invalidate: (error: ApiError) => void };
function Info({
  invalidate,
  node,
  assetId,
  users,
  close,
}: PanelProps & { assetId: string; close: () => void }) {
  const load = useCallback(
    (signal: AbortSignal) =>
      bff.GET("/bff/v1/members/teams/{teamId}/assets/{assetId}", {
        params: {
          path: { teamId: node.team.id, assetId },
          query: { path: node.path },
        },
        querySerializer: pathSerializer,
        signal,
      }),
    [node, assetId],
  );
  const { value, error, retry } = useTeamRead(assetId, load, invalidate);
  function labels(
    block:
      | MemberTeamAssetSummary["domains"]
      | MemberTeamAssetSummary["teams"]
      | MemberTeamAssetSummary["users"],
  ) {
    if (!block || block.state === "denied") return "访问受限";
    if (block.state !== "ready")
      return (
        <button className="members-link" type="button" onClick={retry}>
          加载失败，重试
        </button>
      );
    return block.value.map((r) => r.displayName || r.name).join("、") || "无";
  }
  return (
    <aside
      aria-label="资产摘要"
      className="members-summary space-y-2 rounded border p-3"
    >
      <button autoFocus className="members-link" type="button" onClick={close}>
        关闭摘要
      </button>
      {error ? (
        <Failure error={error} retry={retry} />
      ) : value ? (
        <>
          <h4>{value.asset.displayName || value.asset.name}</h4>
          <p className="break-all">
            {value.asset.fqn} · {value.asset.entityType}
          </p>
          <dl>
            <dt>领域</dt>
            <dd>{labels(value.domains)}</dd>
            <dt>负责团队</dt>
            <dd>{labels(value.teams)}</dd>
            {users && value.users && (
              <>
                <dt>个人负责人</dt>
                <dd>{labels(value.users)}</dd>
              </>
            )}
          </dl>
        </>
      ) : (
        <p role="status">加载中…</p>
      )}
    </aside>
  );
}
function AssetPage({
  after,
  choose,
  ...props
}: PanelProps & {
  after?: string;
  choose: (id: string, button: HTMLButtonElement) => void;
}) {
  const [more, setMore] = useState(false);
  const { node } = props;
  const load = useCallback(
    (signal: AbortSignal) =>
      bff.GET("/bff/v1/members/teams/{teamId}/assets", {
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
    props.invalidate,
  );
  if (error) return <Failure error={error} retry={retry} />;
  if (!value) return <p role="status">加载中…</p>;
  if (value.state === "unverified")
    return (
      <div role="alert">
        <span>暂时无法核实团队资产</span>{" "}
        <button className="members-link" type="button" onClick={retry}>
          重试
        </button>
      </div>
    );
  if (!value.items.length) return <p>当前范围内暂无可见资产</p>;
  return (
    <>
      <ul className="members-list">
        {value.items.map((asset) => (
          <li key={asset.id}>
            <button
              type="button"
              className="members-row w-full py-2 text-left"
              onClick={(e) => choose(asset.id, e.currentTarget)}
            >
              <span className="block font-medium">
                {asset.displayName || asset.name}
              </span>
              <small className="break-all">
                {asset.fqn} · {asset.entityType}
              </small>
            </button>
          </li>
        ))}
      </ul>
      {value.next &&
        (more ? (
          <AssetPage {...props} after={value.next} choose={choose} />
        ) : (
          <button
            className="members-link"
            type="button"
            onClick={() => setMore(true)}
          >
            加载更多资产
          </button>
        ))}
    </>
  );
}
function Panel(props: Props) {
  const [assetId, choose] = useState<string>();
  const source = useRef<HTMLButtonElement | null>(null);
  function close() {
    choose(undefined);
    source.current?.focus();
  }
  const [failure, invalidate] = useState<ApiError>();
  if (failure)
    return (
      <Failure
        error={failure}
        retry={() => {
          choose(undefined);
          invalidate(undefined);
        }}
      />
    );
  return (
    <section
      className="space-y-2"
      onKeyDown={(e) => {
        if (assetId && e.key === "Escape" && !e.nativeEvent.isComposing) {
          e.preventDefault();
          close();
        }
      }}
    >
      <h3>团队资产</h3>
      {assetId && (
        <Info
          {...props}
          invalidate={invalidate}
          key={assetId}
          assetId={assetId}
          close={close}
        />
      )}
      <AssetPage
        {...props}
        invalidate={invalidate}
        choose={(id, button) => {
          source.current = button;
          choose(id);
        }}
      />
    </section>
  );
}
export function TeamAssets(props: Props) {
  return props.node.teamType === "Group" ? (
    <Panel
      key={JSON.stringify([props.node.path, props.domainFqn, props.users])}
      {...props}
    />
  ) : null;
}
