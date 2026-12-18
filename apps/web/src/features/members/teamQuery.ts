import { useState, useEffect } from "react";
import type { ApiError } from "@contexture/ts-api";
import { toApiError } from "../../api";
export const pathSerializer = {
  array: { style: "form", explode: false },
} as const;
type ResponseData<T> = { data?: T; error?: unknown; response: Response };
type State<T> = { value?: T; error?: ApiError; key: string };
export function useTeamRead<T>(
  identity: string,
  load: (signal: AbortSignal) => Promise<ResponseData<T>>,
) {
  const [result, setResult] = useState<State<T>>();
  const [attempt, setAttempt] = useState(0);
  const key = JSON.stringify([identity, attempt]);
  useEffect(() => {
    const control = new AbortController();
    load(control.signal)
      .then(({ data, error, response }) => {
        if (control.signal.aborted) return;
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
    return () => control.abort();
  }, [key, load]);
  return {
    ...(result?.key === key ? result : {}),
    retry: () => setAttempt((n) => n + 1),
  };
}
