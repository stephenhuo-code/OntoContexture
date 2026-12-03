import type { PageContext, SearchHit } from "@contexture/ts-api";

/** 资产搜索结果 → 页面上下文（data-model：资产类型、显示名、完整名称 FQN） */
export const pageContext = (hit: SearchHit): PageContext => ({
  kind: "asset",
  entity_type: hit.ref.entityType,
  fqn: hit.ref.fqn,
  display_name: hit.displayName || hit.name,
});

export const sameRef = (a: SearchHit, b: SearchHit) =>
  a.ref.entityType === b.ref.entityType && a.ref.fqn === b.ref.fqn;
