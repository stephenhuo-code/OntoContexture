// 007 组件测试夹具：模拟 BFF 助手接口的响应（仅测试使用；断言基于夹具，不基于原型示例值）
import { TABLE_FQN } from "./assets-fixtures";

export const SESSION = {
  session_id: "conv_a1",
  title: "这张表做什么用",
  updated_at: "2026-12-03T08:00:00Z",
  status: "idle",
  workbench_path: "/agents/workbench/c/conv_a1",
};

export const CTX = {
  kind: "asset",
  entity_type: "table",
  fqn: TABLE_FQN,
  display_name: "生产工单",
} as const;

export function userItem(id: string, text: string, ctx: unknown = CTX) {
  return {
    id,
    type: "message",
    raw: {
      id,
      type: "message",
      role: "user",
      content: [{ type: "input_text", text }],
    },
    page_context: ctx,
    user_text: text,
  };
}

export function assistantItem(id: string, text: string) {
  return {
    id,
    type: "message",
    raw: {
      id,
      type: "message",
      role: "assistant",
      content: [{ type: "output_text", text }],
    },
    page_context: null,
    user_text: null,
  };
}

export function callItem(
  id: string,
  name: string,
  args: unknown,
  callId = `call_${id}`,
) {
  return {
    id,
    type: "function_call",
    raw: {
      id,
      type: "function_call",
      name,
      arguments: JSON.stringify(args),
      call_id: callId,
      created_at: 1796281259,
    },
    page_context: null,
    user_text: null,
  };
}

export function outputItem(id: string, callId: string, output: string) {
  return {
    id,
    type: "function_call_output",
    raw: {
      id,
      type: "function_call_output",
      call_id: callId,
      output,
      created_at: 1796281260,
    },
    page_context: null,
    user_text: null,
  };
}
