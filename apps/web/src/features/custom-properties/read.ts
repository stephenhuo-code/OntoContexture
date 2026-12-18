import { useEffect, useState } from "react";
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
  const [result, setResult] = useState<{
    signal: AbortSignal;
    epoch: number;
    load: typeof load;
    attempt: number;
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
    const key = { signal, epoch, load, attempt };
    void load(controller.signal).then(
      (data) => {
        if (!controller.signal.aborted) setResult({ ...key, data });
      },
      (error) => {
        if (!controller.signal.aborted)
          setResult({
            ...key,
            failure: error instanceof ApiFailure ? error : new ApiFailure(0),
          });
      },
    );
    return () => {
      signal.removeEventListener("abort", reset);
      controller.abort();
    };
  }, [signal, epoch, load, attempt]);
  const current =
    result?.signal === signal &&
    result.epoch === epoch &&
    result.load === load &&
    result.attempt === attempt &&
    !signal.aborted
      ? result
      : undefined;
  return {
    data: current?.data,
    failure: current?.failure,
    retry: () => setAttempt((n) => n + 1),
  };
}
