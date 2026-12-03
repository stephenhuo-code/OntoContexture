import { useCallback, useEffect } from "react";
import { Link } from "react-router";
import { PageState } from "@contexture/ui";
import { toRequest, useAssetsCriteria } from "./criteria";
import { FilterChips } from "./FilterChips";
import { Pagination } from "./Pagination";
import { QuickFilters } from "./QuickFilters";
import { SortControl } from "./SortControl";
import { effectiveRequest } from "./explore";
import { useSearch, useTypeCounts } from "./queries";
import { ResultCard } from "./ResultCard";
import { SummaryPanel } from "./SummaryPanel";
import { AssistantPanel } from "../agent/AssistantPanel";
import { useAssistant } from "../agent/AssistantContext";
import { pageContext, sameRef } from "../agent/pageContext";
import { SOURCES_BASE } from "../sources/format";

/** 探索视图（FR-001）：页头、结果卡片与只读摘要。数字与内容全部来自 BFF，不内置示例数据。 */
export function ExploreView() {
  const { criteria, dispatch, selected, setSelected } = useAssetsCriteria();
  const assistant = useAssistant();
  const counts = useTypeCounts(criteria, !!criteria.keyword);
  const eff = effectiveRequest(criteria, counts.state);
  const result = useSearch(eff.body);
  const hits = result.state.status === "ready" ? result.state.data.hits : null;
  // 结果更新后自动选中第一条（已选中且仍在结果中的保持不变，FR-013）；无结果时关闭摘要（FR-012）
  useEffect(() => {
    if (!hits) return;
    setSelected(
      selected && hits.some((h) => sameRef(h, selected))
        ? selected
        : (hits[0] ?? null),
    );
  }, [hits]);
  useEffect(() => {
    if (eff.empty) setSelected(null);
  }, [eff.empty, setSelected]);
  // 007：页面助手的「发送时附带」跟随当前选中资产（FR-006）
  useEffect(() => {
    assistant.setAsset(selected ? pageContext(selected) : null);
  }, [selected]);
  const close = useCallback(() => setSelected(null), [setSelected]);
  const hasConditions =
    !!criteria.keyword ||
    criteria.browsePath.length > 0 ||
    Object.keys(criteria.filters).length > 0;
  const total =
    result.state.status === "ready"
      ? result.state.data.total
      : eff.empty
        ? 0
        : null;

  let body;
  if (eff.empty || (hits && hits.length === 0 && hasConditions))
    body = (
      <PageState
        kind="empty"
        title="无匹配结果"
        description="请调整关键词或筛选条件"
        actionLabel="清除条件"
        action={() => dispatch({ type: "clearAll" })}
      />
    );
  else if (hits && hits.length === 0)
    body = (
      <PageState
        kind="empty"
        title="尚未接入任何数据资产"
        description="可以在「添加数据源」中接入源库并采集元数据；开发环境也可以运行开发态元数据导入（make dev-metadata）。"
      />
    );
  else if (result.state.status === "error" || counts.state.status === "error") {
    const err =
      result.state.status === "error"
        ? result.state.error
        : counts.state.status === "error"
          ? counts.state.error
          : null;
    body = err && (
      <PageState
        kind="error"
        title={`搜索失败 · ${err.code}`}
        description={err.message}
        actionLabel="重试"
        action={() =>
          result.state.status === "error" ? result.reload() : counts.reload()
        }
        traceId={err.trace_id}
      />
    );
  } else if (!hits) body = <PageState kind="loading" title="正在搜索" />;
  else
    body = (
      <ul className="asset-results" aria-label="搜索结果">
        {hits.map((h) => (
          <li key={`${h.ref.entityType}:${h.ref.id}:${h.ref.fqn}`}>
            <ResultCard
              hit={h}
              selected={
                selected?.ref.fqn === h.ref.fqn &&
                selected.ref.entityType === h.ref.entityType
              }
              onSelect={() => setSelected(h)}
            />
          </li>
        ))}
      </ul>
    );

  return (
    <section className="asset-explore" aria-label="资产探索">
      <div className="asset-explore__head">
        <div>
          <h2>全部数据资产</h2>
          {total !== null && (
            <span className="asset-explore__count">共 {total} 条</span>
          )}
        </div>
        <div className="asset-explore__actions">
          <button
            type="button"
            className="ctx-button ctx-button--secondary"
            aria-pressed={assistant.open}
            onClick={() => assistant.setOpen(!assistant.open)}
          >
            页面助手
          </button>
          <Link className="ctx-button ctx-button--secondary" to={SOURCES_BASE}>
            数据源管理
          </Link>
          <Link
            className="ctx-button ctx-button--primary"
            to={SOURCES_BASE}
            state={{ addSource: true }}
          >
            添加数据源
          </Link>
        </div>
      </div>
      <div className="asset-explore__toolbar">
        <QuickFilters
          request={eff.body ?? toRequest(criteria)}
          tableType={eff.entityType === "table"}
        />
        <SortControl />
      </div>
      <FilterChips />
      <div
        className={`asset-explore__body${selected || assistant.open ? " has-summary" : ""}`}
      >
        <div className="asset-explore__results">
          {body}
          {result.state.status === "ready" && result.state.data.total > 0 && (
            <Pagination
              total={result.state.data.total}
              windowLimited={result.state.data.windowLimited}
            />
          )}
        </div>
        {/* 007：页面助手打开时替代摘要面板的位置，关闭后摘要恢复（界面基线第 2 条） */}
        {assistant.open ? (
          <AssistantPanel />
        ) : (
          selected &&
          hits &&
          hits.length > 0 && (
            <SummaryPanel
              key={`${selected.ref.entityType}:${selected.ref.fqn}`}
              hit={selected}
              onClose={close}
              onAsk={() => assistant.askAbout(pageContext(selected))}
            />
          )
        )}
      </div>
    </section>
  );
}
