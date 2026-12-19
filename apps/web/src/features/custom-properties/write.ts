import { ApiFailure, bff, toApiError } from "../../api";
import type { Submission } from "./usePropertyEditor";
// 仅由本区装配决定哪些操作已有独立实证，不从请求、配置或服务端标志扩权。
export function browserWriter(verified: readonly Submission["kind"][] = []) {
  if (!verified.length) return undefined;
  const allowed = new Set(verified);
  const permits = (kind: Submission["kind"]) => allowed.has(kind);
  async function write(input: Submission, signal: AbortSignal) {
    if (!permits(input.kind)) throw new ApiFailure(503);
    signal.throwIfAborted();
    const definitions = "/bff/v1/custom-properties/definitions/{category}";
    const response =
      input.kind === "value"
        ? await bff.PATCH("/bff/v1/custom-properties/me/values", {
            signal,
            body: input.body,
          })
        : input.kind === "create"
          ? await bff.POST(definitions, {
              signal,
              params: { path: { category: input.category } },
              body: input.body,
            })
          : await bff.PATCH(definitions, {
              signal,
              params: { path: { category: input.category } },
              body: input.body,
            });
    const {
      data,
      error,
      response: { status },
    } = response;
    if (status !== 200 || !data)
      throw new ApiFailure(status, toApiError(error, status));
    return data;
  }
  return Object.assign(write, { permits });
}
