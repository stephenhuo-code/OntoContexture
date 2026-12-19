import { useState, useLayoutEffect, useMemo } from "react";
import type { ApiError } from "@contexture/ts-api";
import { toApiError } from "../../api";
import { watchers, type MemberScope } from "./detailInvalidation";
export const pathSerializer = {
  array: { style: "form", explode: false },
} as const;
type ResponseData<T> = { data?: T; error?: unknown; response: Response };
type State<T> = { value?: T; error?: ApiError; key: object };
export function useTeamRead<T>(
  identity: string,
  load: (signal: AbortSignal) => Promise<ResponseData<T>>,
  invalidate?: (error: ApiError) => void,
  scope?: MemberScope,
) {
  const [result, setResult] = useState<State<T>>();
  const [attempt, setAttempt] = useState(0);
  const epoch = scope ? (scope.epoch ?? 0) : undefined;
  const signal = scope?.signal;
  const key = useMemo(
    () => ({ identity, attempt, epoch, signal }),
    [identity, attempt, epoch, signal],
  );
  useLayoutEffect(() => {
    if (signal?.aborted) return;
    let active: AbortController | undefined;
    function read() {
      active?.abort();
      const control = new AbortController();
      active = control;
      return load(control.signal)
        .then(({ data, error, response }) => {
          if (control.signal.aborted) return;
          if (!data && invalidate) {
            const failure = toApiError(error, response.status);
            if (
              [401, 403, 404, 409].includes(response.status) ||
              failure.code === "members.access_unknown" ||
              failure.code === "members.not_configured"
            ) {
              invalidate(failure);
              return;
            }
          }
          setResult(
            data
              ? { value: data, key }
              : { error: toApiError(error, response.status), key },
          );
        })
        .catch(() => {
          if (!control.signal.aborted)
            setResult({ key, error: toApiError(null, 0) });
        });
    }
    const watcher = {
      epoch: epoch ?? 0,
      reload: async () => {
        setResult(undefined);
        await read();
      },
    };
    if (epoch !== undefined) watchers.add(watcher);
    function cleanup() {
      watchers.delete(watcher);
      active?.abort();
    }
    function expire() {
      cleanup();
      setResult(undefined);
    }
    signal?.addEventListener("abort", expire, { once: true });
    void read();
    return () => {
      signal?.removeEventListener("abort", expire);
      cleanup();
    };
  }, [key, load, invalidate, epoch, signal]);
  return {
    ...(result?.key === key ? result : {}),
    retry: () => setAttempt((n) => n + 1),
  };
}
