import { useEffect, useRef, useState } from "react";
import type { components } from "@contexture/ts-api/src/bff";
import { Button } from "@contexture/ui";
import { ApiFailure } from "../../api";
import { WriteOutcomeNotice } from "../../shell/feedback/WriteOutcomeNotice";
import { denied, type Summary, type Item } from "./api";

type Receipt = components["schemas"]["MyDataReceipt"];
type Relation = Receipt["relation"];
// G4 关闭时服务端不授予 canChangeFollow。此端口仅支持可持续核实所有权的表。
export interface FollowPort {
  changeOwned: (
    id: string,
    target: boolean,
    signal: AbortSignal,
  ) => Promise<Receipt>;
  read: (id: string, signal: AbortSignal) => Promise<Relation>;
}
type Entry = {
  label?: string;
  value?: boolean;
  // 已保存或待审批的目标。相反的旧状态即便与索引一致也不能解锁。
  expected?: boolean;
  busy?: boolean;
  outcome?: Receipt["outcome"];
  notice?: string;
  check?: boolean;
};
const syncing = "关注变更已保存，列表同步中";
const uncertain = "关注结果待核对";
function afterReceipt(
  old: Entry,
  target: boolean,
  { outcome, relation }: Receipt,
): Entry {
  if (outcome.status === "pending_approval" || outcome.status === "in_progress")
    return { ...old, outcome, expected: target, check: true };
  if (
    outcome.status !== "completed" ||
    !["unknown", "lagging", "synced"].includes(relation.indexStatus)
  )
    return { ...old, notice: uncertain, check: true };
  if (relation.following !== target)
    return { ...old, notice: uncertain, check: true };
  const check = relation.indexStatus !== "synced";
  return {
    value: target,
    expected: check ? target : undefined,
    check,
    notice: check ? syncing : target ? "已关注" : "已取消关注",
  };
}

function afterRecheck(old: Entry, relation: Relation): Entry {
  if (
    typeof relation.following !== "boolean" ||
    (old.expected !== undefined && relation.following !== old.expected) ||
    !["synced", "lagging", "unknown"].includes(relation.indexStatus)
  )
    return { ...old, check: true };
  if (relation.indexStatus !== "synced")
    return { ...old, value: relation.following, check: true };
  return { value: relation.following };
}

export function useFollow(
  port: FollowPort | undefined,
  signal: AbortSignal,
  revoke: () => void,
) {
  const entries = useRef(new Map<string, Entry>());
  const [, update] = useState(0);
  const [active, select] = useState("");
  const [unconfigured, disableWrites] = useState(false);
  const live = useRef(true);
  useEffect(() => {
    live.current = true;
    return () => {
      live.current = false;
    };
  }, []);
  function save(id: string, value: Entry) {
    if (!live.current || signal.aborted) return;
    entries.current.set(id, {
      label: entries.current.get(id)?.label,
      ...value,
    });
    select(id);
    update((n) => n + 1);
  }
  async function run(id: string, target?: boolean, label?: string) {
    const old = entries.current.get(id) ?? { label };
    if (
      !port ||
      signal.aborted ||
      old.busy ||
      (target !== undefined && (unconfigured || old.check || old.outcome))
    )
      return;
    save(id, { ...old, busy: true });
    try {
      if (target === undefined) {
        const relation = await port.read(id, signal);
        save(id, afterRecheck(old, relation));
        return;
      }
      const receipt = await port.changeOwned(id, target, signal);
      save(id, afterReceipt(old, target, receipt));
    } catch (error) {
      if (!live.current || signal.aborted) return;
      if (
        denied(error) ||
        (error instanceof ApiFailure && error.status === 404)
      )
        return revoke();
      if (target === undefined) return save(id, old);
      if (
        error instanceof ApiFailure &&
        error.status === 503 &&
        error.error.code === "mydata.unconfigured"
      ) {
        disableWrites(true);
        return save(id, { ...old, notice: "我的数据与关注尚未配置" });
      }
      if (error instanceof ApiFailure && [409, 422].includes(error.status))
        return save(id, {
          ...old,
          notice: "关注变更失败，请重新读取资产",
          check: true,
        });
      save(id, { ...old, notice: uncertain, check: true });
    }
  }
  function current(item: Item) {
    return item.asset.entityType === "table"
      ? entries.current.get(item.asset.id)
      : undefined;
  }
  return {
    port: unconfigured ? undefined : port,
    run,
    current,
    notices: [...entries.current].filter(
      ([id, entry]) => entry.check || (id === active && entry.notice),
    ),
  };
}
export type FollowState = ReturnType<typeof useFollow>;

export function FollowNotice({ state }: { state: FollowState }) {
  return state.notices.map(([id, entry]) => (
    <div key={id}>
      {state.notices.length > 1 && <span>{entry.label}</span>}
      {entry.outcome && <WriteOutcomeNotice outcome={entry.outcome} />}
      {entry.notice && <p role="status">{entry.notice}</p>}
      {entry.check && (
        <Button
          busy={entry.busy}
          aria-label={
            state.notices.length > 1 ? "重新核对 " + entry.label : undefined
          }
          onClick={() => void state.run(id)}
        >
          重新核对
        </Button>
      )}
    </div>
  ));
}
export function TableFollow({
  summary,
  state,
}: {
  summary: Summary;
  state: FollowState;
}) {
  const { item } = summary;
  if (
    !state.port ||
    summary.canChangeFollow !== true ||
    summary.recheckProof ||
    item.asset.entityType !== "table" ||
    summary.unavailable.includes("follow") ||
    !["following", "absent"].includes(item.follow)
  )
    return null;
  const entry = state.current(item);
  const following = entry?.value ?? item.follow === "following";
  if (entry?.check) return null;
  return (
    <Button
      busy={entry?.busy}
      onClick={() => void state.run(item.asset.id, !following, item.asset.fqn)}
    >
      {following ? "取消关注" : "关注"}
    </Button>
  );
}
