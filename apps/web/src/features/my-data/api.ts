import type { components } from "@contexture/ts-api/src/bff";
import { ApiFailure, bff, toApiError } from "../../api";
export type Search = components["schemas"]["MyDataSearch"];
export type Item = components["schemas"]["MyDataItem"];
export type Page = components["schemas"]["MyDataPage"];
export type Summary = components["schemas"]["MyDataSummary"];
export type Stats = components["schemas"]["MyDataStats"];

async function unwrap<T>(
  call: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  const { data, error, response } = await call;
  if (response.status !== 200 || !data)
    throw new ApiFailure(response.status, toApiError(error, response.status));
  return data;
}
export function search(body: Search, signal: AbortSignal): Promise<Page> {
  return unwrap(bff.POST("/bff/v1/my-data/search", { body, signal }));
}
export function stats(signal: AbortSignal): Promise<Stats> {
  return unwrap(bff.GET("/bff/v1/my-data/stats", { signal }));
}
export function summary(
  search: Search,
  item: Item,
  signal: AbortSignal,
): Promise<Summary> {
  return unwrap(
    bff.POST("/bff/v1/my-data/summary", {
      body: { search, asset: item.asset },
      signal,
    }),
  );
}
export function denied(reason: unknown) {
  return reason instanceof ApiFailure && [401, 403].includes(reason.status);
}
export function failure(reason: unknown) {
  if (denied(reason)) return "无权查看当前内容";
  if (
    reason instanceof ApiFailure &&
    reason.status === 503 &&
    reason.error.code === "mydata.unverified"
  )
    return "暂时无法核实资产范围";
  if (
    reason instanceof ApiFailure &&
    reason.error.code === "mydata.unconfigured"
  )
    return "我的数据与关注尚未配置";
  if (reason instanceof ApiFailure && reason.status === 409)
    return "资产已变更，请重新检索";
  return "加载失败，请重试";
}

// 仅使用当前会话和摘要明确授权的表，调用者不能指定主体或传入证明。
const followPath = "/bff/v1/my-data/tables/{tableId}/follow";
function followRequest(tableId: string, signal: AbortSignal) {
  if (!/^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/.test(tableId))
    throw new ApiFailure(422);
  return { params: { path: { tableId } }, signal };
}
export const followApi = {
  async changeOwned(id: string, target: boolean, signal: AbortSignal) {
    const options = followRequest(id, signal);
    return target
      ? unwrap(bff.PUT(followPath, options))
      : unwrap(bff.DELETE(followPath, options));
  },
  async read(id: string, signal: AbortSignal) {
    return unwrap(bff.GET(followPath, followRequest(id, signal)));
  },
};
