import { useCallback, useEffect, useMemo, useState } from "react";
import { ApiFailure, bff, toApiError } from "../../api";

export type Scope = { signal: AbortSignal; epoch: number };
export const categories = {
  user: "用户",
  table: "表",
  glossaryTerm: "术语",
} as const;
export type Category = keyof typeof categories;

export async function catalog(category: Category, signal: AbortSignal) {
  const { data, error, response } = await bff.GET(
    "/bff/v1/custom-properties/definitions/{category}",
    { params: { path: { category } }, signal, cache: "no-store" },
  );
  if (!data)
    throw new ApiFailure(response.status, toApiError(error, response.status));
  if (
    data.category !== category ||
    data.typeRef?.type !== "type" ||
    !data.typeRef.id ||
    !Array.isArray(data.items)
  )
    throw new ApiFailure(502);
  checkItems(data.items);
  return data;
}

export type Definition = Awaited<ReturnType<typeof catalog>>["items"][number];

function checkItems(items: Definition[]) {
  const names = new Set<string>();
  for (const item of items) {
    if (
      !item ||
      typeof item.name !== "string" ||
      !item.name ||
      names.has(item.name) ||
      typeof item.fieldType !== "string" ||
      !item.fieldType ||
      (item.displayName !== undefined &&
        typeof item.displayName !== "string") ||
      (item.description !== undefined &&
        typeof item.description !== "string") ||
      item.supported !== ["string", "integer"].includes(item.fieldType)
    )
      throw new ApiFailure(502);
    names.add(item.name);
  }
}

export async function values(signal: AbortSignal) {
  const { data, error, response } = await bff.GET(
    "/bff/v1/custom-properties/me/values",
    { signal, cache: "no-store" },
  );
  if (!data)
    throw new ApiFailure(response.status, toApiError(error, response.status));
  if (!Array.isArray(data.items)) throw new ApiFailure(502);
  checkItems(data.items.map((row) => row?.definition));
  for (const row of data.items) {
    if (
      typeof row.editable !== "boolean" ||
      !["present", "absent", "unrepresentable"].includes(row.state) ||
      (row.state === "present"
        ? typeof row.displayValue !== "string" || !row.displayValue
        : row.displayValue !== undefined)
    )
      throw new ApiFailure(502);
  }
  return data;
}

export function useRead<T>(
  { signal, epoch }: Scope,
  load: (signal: AbortSignal) => Promise<T>,
) {
  const [attempt, setAttempt] = useState(0);
  // 任何一次新读取（包括切回同一类别）都必须先清除旧投影。
  const key = useMemo(
    () => ({ signal, epoch, load, attempt }),
    [signal, epoch, load, attempt],
  );
  const [result, setResult] = useState<{
    key: typeof key;
    data?: T;
    failure?: ApiFailure;
  }>();
  useEffect(() => {
    if (signal.aborted) return;
    const controller = new AbortController();
    const reset = () => {
      controller.abort();
      setResult(undefined);
    };
    signal.addEventListener("abort", reset);
    void load(controller.signal).then(
      (data) => {
        if (!controller.signal.aborted) setResult({ key, data });
      },
      (error) => {
        if (controller.signal.aborted) return;
        if (error instanceof ApiFailure && error.status === 401)
          window.dispatchEvent(new Event("settings-expired"));
        setResult({
          key,
          failure: error instanceof ApiFailure ? error : new ApiFailure(0),
        });
      },
    );
    return () => {
      signal.removeEventListener("abort", reset);
      controller.abort();
    };
  }, [signal, load, key]);
  const current = result?.key === key && !signal.aborted ? result : undefined;
  return {
    data: current?.data,
    failure: current?.failure,
    retry: useCallback(() => setAttempt((n) => n + 1), []),
  };
}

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
