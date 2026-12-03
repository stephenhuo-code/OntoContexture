// 007 页面助手接口封装：一律经 BFF（契约 contracts/openapi/bff.yaml 0.4.0）。
// 宪法 v2.2.0：错误原样抛出（含错误码与 trace_id），不得捕获后返回示例数据或伪造成功。
import type {
  AssistantSession,
  MessageAccepted,
  MessageInput,
  SessionItem,
} from "@contexture/ts-api";
import { ApiFailure, bff, toApiError } from "../../api";

type Call = Promise<{ data?: unknown; error?: unknown; response: Response }>;

async function unwrap<T>(call: Call, ok: number[] = [200]): Promise<T> {
  let result: Awaited<Call>;
  try {
    result = await call;
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") throw e;
    throw new ApiFailure(0);
  }
  const { data, error, response } = result;
  if (!ok.includes(response.status))
    throw new ApiFailure(response.status, toApiError(error, response.status));
  return data as T;
}

export const listSessions = async (signal?: AbortSignal) =>
  (
    await unwrap<{ items: AssistantSession[] }>(
      bff.GET("/bff/v1/assistant/sessions", {
        params: { query: { limit: 50 } },
        signal,
      }),
    )
  ).items;

export const createSession = (body: {
  title?: string;
  first_message?: MessageInput;
}) =>
  unwrap<AssistantSession>(
    bff.POST("/bff/v1/assistant/sessions", { body }),
    [201],
  );

export const listItems = async (sessionId: string, signal?: AbortSignal) =>
  (
    await unwrap<{ items: SessionItem[] }>(
      bff.GET("/bff/v1/assistant/sessions/{sessionId}/items", {
        params: { path: { sessionId }, query: { limit: 200 } },
        signal,
      }),
    )
  ).items;

export const sendMessage = (sessionId: string, body: MessageInput) =>
  unwrap<MessageAccepted>(
    bff.POST("/bff/v1/assistant/sessions/{sessionId}/messages", {
      params: { path: { sessionId } },
      body,
    }),
    [202],
  );

export const interruptSession = (sessionId: string) =>
  unwrap<unknown>(
    bff.POST("/bff/v1/assistant/sessions/{sessionId}/interrupt", {
      params: { path: { sessionId } },
    }),
    [202],
  );

/** SSE 地址（同源，浏览器携带会话 Cookie；令牌不进入浏览器） */
export const streamUrl = (sessionId: string) =>
  `/bff/v1/assistant/sessions/${encodeURIComponent(sessionId)}/stream`;
