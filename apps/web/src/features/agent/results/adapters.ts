// 007 T074：工具输出 → 织境结果类型（contracts/schemas/result-types.json，research R12）。
// 数据只来自工具真实输出；无法识别时退化为原文（unknown），不猜测、不补造。
import type { ToolCall } from "../model";

export const ROW_LIMIT = 1000;

export interface TableResult {
  type: "table";
  title?: string;
  columns: { key: string; label?: string }[];
  rows: Record<string, unknown>[];
  truncated: boolean;
  limit: number;
  source?: {
    kind: "om_asset" | "data_query";
    tool: string;
    data_source?: string;
    fqn?: string;
    row_count?: number;
    read_at?: number | null;
  };
}
export interface UnknownResult {
  type: "unknown";
  raw: string;
  tool: string;
}
export interface LineageResult {
  type: "lineage";
  center: string;
  nodes: { fqn: string; entity_type: string; display_name?: string }[];
  edges: { from: string; to: string }[];
}
export interface ObjectCardResult {
  type: "object_card";
  object_type: string;
  id: string;
  fields: { label: string; value: string }[];
  link: string | null;
}
export interface MetricDiffResult {
  type: "metric_diff";
  left_label: string;
  right_label: string;
  items: { aspect: string; left: string; right: string; differs?: boolean }[];
}
export type Result =
  | TableResult
  | UnknownResult
  | LineageResult
  | ObjectCardResult
  | MetricDiffResult;

type OmNode = {
  id?: string;
  fullyQualifiedName?: string;
  type?: string;
  displayName?: string;
  name?: string;
};
type OmEdge = {
  fromEntity?: string | { id?: string };
  toEntity?: string | { id?: string };
};

/** OM 血缘接口（get_entity_lineage）：节点以 id 关联，边为 fromEntity → toEntity */
function lineage(output: string): LineageResult | null {
  const data = parse(output) as
    | {
        entity?: OmNode;
        nodes?: OmNode[];
        upstreamEdges?: OmEdge[];
        downstreamEdges?: OmEdge[];
      }
    | undefined;
  if (!data?.entity?.fullyQualifiedName) return null;
  const all = [data.entity, ...(data.nodes ?? [])];
  const byId = new Map(all.filter((n) => n.id).map((n) => [n.id as string, n]));
  const ref = (e: OmEdge["fromEntity"]) => {
    const id = typeof e === "string" ? e : e?.id;
    return id ? byId.get(id)?.fullyQualifiedName : undefined;
  };
  const edges = [...(data.upstreamEdges ?? []), ...(data.downstreamEdges ?? [])]
    .map((e) => ({ from: ref(e.fromEntity), to: ref(e.toEntity) }))
    .filter((e): e is { from: string; to: string } => !!e.from && !!e.to);
  return {
    type: "lineage",
    center: data.entity.fullyQualifiedName,
    nodes: all
      .filter((n) => n.fullyQualifiedName)
      .map((n) => ({
        fqn: n.fullyQualifiedName as string,
        entity_type: n.type ?? "table",
        display_name: n.displayName || n.name,
      })),
    edges,
  };
}

const DATA_SOURCES: Record<string, string> = {
  doris_ctx_sql: "ctx-doris",
  doris_dw_sql: "ctx-doris-dw",
  mes_sql: "mock-mes",
  qms_sql: "mock-qms",
};

function columnsOf(rows: Record<string, unknown>[]) {
  const keys: string[] = [];
  for (const row of rows)
    for (const k of Object.keys(row)) if (!keys.includes(k)) keys.push(k);
  return keys.map((key) => ({ key }));
}

function jsonLines(output: string): Record<string, unknown>[] | null {
  const lines = output.split("\n").filter((l) => l.trim());
  const rows: Record<string, unknown>[] = [];
  for (const line of lines) {
    try {
      const v = JSON.parse(line);
      if (!v || typeof v !== "object" || Array.isArray(v)) return null;
      rows.push(v as Record<string, unknown>);
    } catch {
      return null;
    }
  }
  return rows;
}

function parse(output: string): unknown {
  try {
    return JSON.parse(output);
  } catch {
    return undefined;
  }
}

export function adaptResult(call: ToolCall): Result | null {
  if (call.status !== "completed" || call.output == null) return null;
  const output = call.output;
  if (call.name in DATA_SOURCES) {
    const rows = jsonLines(output);
    if (rows) {
      return {
        type: "table",
        columns: columnsOf(rows),
        rows: rows.slice(0, ROW_LIMIT),
        truncated: rows.length > ROW_LIMIT,
        limit: ROW_LIMIT,
        source: {
          kind: "data_query",
          tool: call.name,
          data_source: DATA_SOURCES[call.name],
          row_count: Math.min(rows.length, ROW_LIMIT),
          read_at: call.at,
        },
      };
    }
  }
  if (call.name === "get_entity_details") {
    const entity = parse(output) as
      { columns?: Record<string, unknown>[] } | undefined;
    if (entity && Array.isArray(entity.columns)) {
      const rows = entity.columns.map((c) => ({
        name: c.name,
        dataType: c.dataTypeDisplay ?? c.dataType,
        description: c.description ?? "",
      }));
      return {
        type: "table",
        title: "字段",
        columns: [
          { key: "name", label: "名称" },
          { key: "dataType", label: "类型" },
          { key: "description", label: "描述" },
        ],
        rows,
        truncated: false,
        limit: ROW_LIMIT,
        source: {
          kind: "om_asset",
          tool: call.name,
          fqn: String(call.args.fqn ?? ""),
          read_at: call.at,
        },
      };
    }
  }
  if (call.name === "get_entity_lineage") {
    const result = lineage(output);
    if (result) return result;
  }
  return { type: "unknown", raw: output, tool: call.name };
}
