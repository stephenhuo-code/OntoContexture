import { bff, ApiFailure, toApiError } from "../../api";
import type { WriteOutcome } from "@contexture/ts-api";

async function read<T>(
  signal: AbortSignal,
  send: () => Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  signal.throwIfAborted();
  try {
    const { data, error, response } = await send();
    signal.throwIfAborted();
    if (!response.ok)
      throw new ApiFailure(response.status, toApiError(error, response.status));
    if (!data) throw new ApiFailure(502);
    return data;
  } catch (e) {
    signal.throwIfAborted();
    if (e instanceof ApiFailure) throw e;
    throw new ApiFailure(0);
  }
}

export function loadPage(
  q: string,
  after: string | undefined,
  signal: AbortSignal,
) {
  return read(signal, () =>
    bff.GET("/bff/v1/personas", {
      signal,
      cache: "no-store",
      params: { query: { q, after } },
    }),
  );
}
export function loadPersona(personaId: string, signal: AbortSignal) {
  return read(signal, () =>
    bff.GET("/bff/v1/personas/{personaId}", {
      signal,
      cache: "no-store",
      params: { path: { personaId } },
    }),
  );
}
export function isPending(status: WriteOutcome["status"]) {
  return status === "pending_approval" || status === "in_progress";
}

export function verificationMessage(
  status: WriteOutcome["status"],
  verification: "verified" | "unverified" | "deferred",
) {
  if (status === "pending_approval") return "待审批";
  if (status === "in_progress") return "处理中";
  return status === "completed" && verification === "verified"
    ? "已生效"
    : "结果未核实，请重新查看";
}

export function loadSystemDefault(signal: AbortSignal) {
  return read(signal, () =>
    bff.GET("/bff/v1/personas/system-default", { signal, cache: "no-store" }),
  );
}
