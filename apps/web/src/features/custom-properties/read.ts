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
  const reasons = data.unavailable;
  if (reasons !== undefined) {
    const known = Array.isArray(reasons)
      ? reasons.filter((reason) =>
          [
            "configuration",
            "permissions",
            "fieldTypes",
            "createProtection",
            "editProtection",
          ].includes(reason),
        )
      : [];
    // 未知限制保留可读内容和已知提示，拒绝沿用写能力。
    if (!Array.isArray(reasons) || known.length !== reasons.length)
      return {
        ...data,
        unavailable: known,
        revision: undefined,
        canCreate: false,
        canEdit: false,
      };
  }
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
  if (
    data.unavailable !== undefined &&
    !["configuration", "permissions", "editProtection"].includes(
      data.unavailable,
    )
  )
    return {
      ...data,
      unavailable: undefined,
      revision: undefined,
      items: data.items.map((row) => ({ ...row, editable: false })),
    };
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
