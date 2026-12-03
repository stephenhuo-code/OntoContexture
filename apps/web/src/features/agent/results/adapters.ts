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
export type Result = TableResult | UnknownResult;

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
  return { type: "unknown", raw: output, tool: call.name };
}
