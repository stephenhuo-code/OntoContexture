// 007 页面助手的显示模型：由 Omnigent 条目（经 BFF 透传）推导，不另存消息副本（FR-011）。
// 工具调用块与来源区只来自 Agent 实际发起的工具调用（FR-008），不补造。
import type { PageContext, SessionItem } from "@contexture/ts-api";

export type ToolStatus = "running" | "completed" | "failed" | "cancelled";

export interface ToolCall {
  id: string;
  /** 去掉 Omnigent MCP 服务器前缀后的工具名（如 metadata__get_entity_details → get_entity_details） */
  name: string;
  rawName: string;
  args: Record<string, unknown>;
  status: ToolStatus;
  output: string | null;
  at: number | null;
}

export interface Source {
  kind: "om_asset" | "data_query";
  key: string;
  fqn?: string;
  entityType?: string;
  tool: string;
  dataSource?: string;
  rowCount?: number;
  readAt: number | null;
}

export type Entry =
  | { kind: "user"; id: string; text: string; context: PageContext | null }
  | { kind: "text"; id: string; text: string }
  | { kind: "tool"; id: string; call: ToolCall }
  | { kind: "error"; id: string; text: string };

export interface Turn {
  user: Extract<Entry, { kind: "user" }> | null;
  entries: Entry[];
  sources: Source[];
}

const OM_TOOLS = new Set(["get_entity_details", "get_entity_lineage"]);
// 测试环境与平台的只读 SQL 工具（contracts/agent-data-tools.md §2）；工具名 → 数据源
const DATA_TOOLS: Record<string, string> = {
  doris_ctx_sql: "ctx-doris",
  doris_dw_sql: "ctx-doris-dw",
  mes_sql: "mock-mes",
  qms_sql: "mock-qms",
};

export const toolName = (raw: string) => raw.split("__").pop() ?? raw;

/** Agent 的委托身份失效（MCP 请求头提供器抛出 SessionExpired，FR-021） */
export const sessionExpired = (output: string | null) =>
  !!output && /auth\.session_expired|织境登录已过期/.test(output);

function parseArgs(raw: unknown): Record<string, unknown> {
  if (raw && typeof raw === "object") return raw as Record<string, unknown>;
  if (typeof raw !== "string") return {};
  try {
    const v = JSON.parse(raw);
    return v && typeof v === "object" ? (v as Record<string, unknown>) : {};
  } catch {
    return {};
  }
}

function textOf(content: unknown): string {
  if (typeof content === "string") return content;
  if (!Array.isArray(content)) return "";
  return content
    .map((c) =>
      c && typeof c === "object" && "text" in c ? String(c.text ?? "") : "",
    )
    .join("");
}

function failed(output: string | null, raw: Record<string, unknown>): boolean {
  if (raw.status === "failed" || raw.status === "incomplete") return true;
  return !!output && /^(Error|错误)[:：]/.test(output.trim());
}

/** Toolbox 的 *_sql 工具每行输出一个 JSON 文本块；行数按非空行计 */
function rowCount(output: string | null): number | undefined {
  if (!output) return undefined;
  return output.split("\n").filter((l) => l.trim().startsWith("{")).length;
}

function source(call: ToolCall): Source | null {
  if (call.status !== "completed") return null;
  if (OM_TOOLS.has(call.name)) {
    const fqn = String(call.args.fqn ?? call.args.entityFqn ?? "");
    if (!fqn) return null;
    return {
      kind: "om_asset",
      key: `om:${fqn}`,
      fqn,
      entityType: String(call.args.entityType ?? call.args.entity_type ?? ""),
      tool: call.name,
      readAt: call.at,
    };
  }
  if (call.name in DATA_TOOLS)
    return {
      kind: "data_query",
      key: `data:${call.id}`,
      tool: call.name,
      dataSource: DATA_TOOLS[call.name],
      rowCount: rowCount(call.output),
      readAt: call.at,
    };
  return null;
}

/**
 * 把条目按用户消息分轮：工具调用与输出按 call_id 配对；
 * 会话已不在运行而工具仍无输出的，标为「已取消」（FR-010）。
 */
export function buildTurns(items: SessionItem[], running: boolean): Turn[] {
  const outputs = new Map<string, Record<string, unknown>>();
  for (const it of items) {
    const raw = it.raw as Record<string, unknown>;
    if (it.type === "function_call_output" && typeof raw.call_id === "string")
      outputs.set(raw.call_id, raw);
  }
  const turns: Turn[] = [];
  let current: Turn | null = null;
  const push = (e: Entry) => {
    if (!current) {
      current = { user: null, entries: [], sources: [] };
      turns.push(current);
    }
    current.entries.push(e);
  };
  for (const it of items) {
    const raw = it.raw as Record<string, unknown>;
    if (it.type === "message" && raw.role === "user") {
      const user: Entry = {
        kind: "user",
        id: it.id,
        text: it.user_text ?? textOf(raw.content),
        context: it.page_context ?? null,
      };
      current = { user, entries: [], sources: [] };
      turns.push(current);
    } else if (it.type === "message" && raw.role === "assistant") {
      const text = textOf(raw.content);
      if (text) push({ kind: "text", id: it.id, text });
    } else if (it.type === "function_call") {
      const out = outputs.get(String(raw.call_id ?? ""));
      const output =
        out === undefined
          ? null
          : typeof out.output === "string"
            ? out.output
            : JSON.stringify(out.output ?? "");
      const status: ToolStatus = out
        ? failed(output, out)
          ? "failed"
          : "completed"
        : running
          ? "running"
          : "cancelled";
      const rawName = String(raw.name ?? "");
      const call: ToolCall = {
        id: it.id,
        rawName,
        name: toolName(rawName),
        args: parseArgs(raw.arguments),
        status,
        output,
        at:
          typeof out?.created_at === "number"
            ? out.created_at
            : typeof raw.created_at === "number"
              ? raw.created_at
              : null,
      };
      push({ kind: "tool", id: it.id, call });
      const src = source(call);
      const turn = current as Turn | null;
      if (src && turn && !turn.sources.some((s) => s.key === src.key))
        turn.sources.push(src);
    } else if (it.type === "error") {
      push({
        kind: "error",
        id: it.id,
        text: String(raw.message ?? raw.error ?? "Agent 运行出错"),
      });
    }
  }
  return turns;
}
