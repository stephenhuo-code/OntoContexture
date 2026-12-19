import { type FollowState, TableFollow } from "./TableFollow";
import { Button } from "@contexture/ui";
import { useCallback, useEffect, useMemo, useState } from "react";
import { ApiFailure } from "../../api";
import { AssetSummary } from "./AssetSummary";
import {
  denied,
  failure,
  search,
  summary,
  type Page,
  type Search,
  type Summary,
} from "./api";
import { requestSlot } from "./scope";

function identity(asset: Summary["item"]["asset"]) {
  return JSON.stringify([
    asset.entityType,
    asset.id,
    asset.parentTableId,
    asset.fqn,
  ]);
}

type Props = {
  preferred: { current: string | undefined };
  filters: Omit<Search, "page" | "priorPrefix">;
  signal: AbortSignal;
  clear: () => void;
  follow?: FollowState;
  revoke: () => void;
};
type Loaded = { result: Page; query: Search };
const stopLabels = {
  duplicate: "发现重复资产",
  drift: "结果顺序已变化",
  incomplete: "暂时无法核实完整结果",
  syncing: "关注列表同步中",
};
export function AssetBrowser({
  filters,
  preferred,
  signal,
  clear,
  revoke,
  follow,
}: Props) {
  const slots = useMemo(
    () => ({ list: requestSlot(signal), detail: requestSlot(signal) }),
    [signal],
  );
  const [history, setHistory] = useState<string[]>([]);
  const [loaded, setLoaded] = useState<Loaded>();
  const [selected, setSelected] = useState(0);
  const [detail, setDetail] = useState<Summary>();
  const [problem, setProblem] = useState("");
  const [retry, setRetry] = useState(0);
  const [busy, setBusy] = useState(true);
  const [detailError, setDetailError] = useState("");
  const [detailRetry, setDetailRetry] = useState(0);
  const result = loaded?.result;
  const items =
    result?.items
      .map((row, i) => ({ row, i }))
      .filter(
        ({ row }) =>
          filters.tab !== "following" || follow?.current(row)?.value !== false,
      ) ?? [];
  // 取消会改变所有后续页的前缀。末行移除后重新获取首页，不复用旧游标。
  const restart =
    loaded &&
    loaded.query.page > 1 &&
    loaded.result.items.length > 0 &&
    !items.length;
  const resetResults = useCallback(() => {
    setLoaded(undefined);
    setDetail(undefined);
    setHistory([]);
  }, []);
  useEffect(() => {
    if (!restart) return;
    preferred.current = undefined;
    resetResults();
  }, [restart, preferred, resetResults]);
  const chosen = items.find(({ i }) => i === selected) ?? items[0];
  const item = chosen?.row;
  useEffect(() => {
    const current = slots.list.next();
    const query: Search = {
      ...filters,
      page: history.length + 1,
      ...(history.length ? { priorPrefix: history.at(-1) } : {}),
    };
    setBusy(true);
    setProblem("");
    search(query, current)
      .then((result) => {
        if (current.aborted) return;
        if (result.pageState === "interrupted") {
          setProblem(stopLabels[result.stopReason ?? "incomplete"]);
          return;
        }
        setLoaded({ result, query });
        setDetail(undefined);
        const match = result.items.findIndex(
          (row) => identity(row.asset) === preferred.current,
        );
        setSelected(Math.max(0, match));
        if (!result.items.length) preferred.current = undefined;
      })
      .catch((err) => {
        if (current.aborted) return;
        if (denied(err)) revoke();
        else setProblem(failure(err));
      })
      .finally(() => {
        if (!current.aborted) setBusy(false);
      });
    return () => slots.list.cancel();
  }, [filters, history, slots, retry, revoke, preferred]);
  useEffect(() => {
    if (!loaded || !item) return;
    preferred.current = identity(item.asset);
    const current = slots.detail.next();
    setDetail(undefined);
    setDetailError("");
    summary(loaded.query, item, current)
      .then((value) => {
        if (current.aborted) return;
        if (identity(value.item.asset) !== identity(item.asset))
          throw new ApiFailure(409);
        setDetail(value);
      })
      .catch((err) => {
        if (current.aborted) return;
        if (denied(err)) revoke();
        else if (err instanceof ApiFailure && [404, 409].includes(err.status)) {
          preferred.current = undefined;
          setLoaded(undefined);
          setProblem("资产已变更");
        } else setDetailError(failure(err));
      });
    return () => slots.detail.cancel();
  }, [item, loaded, slots, detailRetry, revoke, preferred]);

  const filtered = !!(filters.keyword || filters.type);
  const activePage = loaded?.query.page ?? 1;
  return (
    <>
      {busy && <p role="status">加载中…</p>}
      {problem && (
        <div role="alert">
          {problem}{" "}
          <Button variant="ghost" onClick={() => setRetry((x) => x + 1)}>
            重试
          </Button>
          <Button variant="ghost" onClick={resetResults}>
            重新检索
          </Button>
        </div>
      )}
      {result?.overflow && (
        <p role="status">仅可浏览前 10,000 条结果，请缩小检索范围。</p>
      )}
      {result?.issues.some((issue) => issue.reason === "unsupported") && (
        <p role="status">
          {filters.type ? "当前类型" : "部分类型"}不支持读取关注关系
        </p>
      )}
      {result?.issues.some((issue) => issue.reason !== "unsupported") && (
        <p role="status">部分类型暂时无法核实关注关系</p>
      )}
      {result &&
        !restart &&
        !items.length &&
        (!result.issues.length ||
          (!filters.type &&
            result.issues.every(
              (issue) => issue.reason === "unsupported",
            ))) && (
          <p>
            {filtered ? "无匹配结果" : "暂无记录"}
            {filtered && (
              <Button variant="ghost" onClick={clear}>
                清除筛选
              </Button>
            )}
          </p>
        )}
      {result && (activePage > 1 || result.more) && (
        <nav aria-label="分页">
          <Button
            disabled={busy || !!problem || activePage === 1}
            variant="secondary"
            onClick={() => setHistory((h) => h.slice(0, -1))}
          >
            上一页
          </Button>
          <span>第 {activePage} 页</span>
          <Button
            disabled={
              busy ||
              !!problem ||
              !result.more ||
              !result.prefix ||
              activePage >= 400
            }
            variant="secondary"
            onClick={() => {
              if (result.prefix) setHistory((h) => [...h, result.prefix!]);
            }}
          >
            下一页
          </Button>
        </nav>
      )}
      {result && item && (
        <div className="md-split">
          <div aria-label="资产列表">
            {items.map(({ row, i }) => (
              <button
                key={identity(row.asset)}
                aria-pressed={i === chosen?.i}
                onClick={() => {
                  if (i !== selected) {
                    setDetail(undefined);
                    setSelected(i);
                  }
                }}
              >
                <span>
                  {row.displayName || row.name}
                  {(follow?.current(row)?.value ??
                    row.follow === "following") && (
                    <span aria-label="已关注"> ★</span>
                  )}
                </span>
                <small>{row.displayName ? row.name : row.asset.fqn}</small>
              </button>
            ))}
          </div>
          {detailError ? (
            <div role="alert">
              {detailError}
              <Button
                variant="ghost"
                onClick={() => setDetailRetry((n) => n + 1)}
              >
                重试摘要
              </Button>
            </div>
          ) : detail && identity(detail.item.asset) === identity(item.asset) ? (
            <>
              <AssetSummary data={detail} />
              {follow && <TableFollow summary={detail} state={follow} />}
            </>
          ) : (
            <p role="status">正在读取摘要…</p>
          )}
        </div>
      )}
    </>
  );
}
