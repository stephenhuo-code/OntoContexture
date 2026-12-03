// 007 会话读取：先订阅实时流，再读快照；流中的事件只用来触发重读快照，同一条目按 ID 只显示一次（research R4）。
import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { listItems, listSessions, streamUrl } from "./api";
import { asApiError } from "../sources/useLoad";

export const AGENT_KEY = ["agent"] as const;
const options = { retry: false, refetchOnWindowFocus: false } as const;

export function useSessions(enabled: boolean, poll = false) {
  return useQuery({
    queryKey: [...AGENT_KEY, "sessions"],
    queryFn: ({ signal }) => listSessions(signal),
    enabled,
    refetchInterval: poll ? 3000 : false,
    ...options,
  });
}

export function useItems(sessionId: string | null, poll: boolean) {
  const client = useQueryClient();
  const q = useQuery({
    queryKey: [...AGENT_KEY, "items", sessionId],
    queryFn: ({ signal }) => listItems(sessionId as string, signal),
    enabled: !!sessionId,
    // 流不可用（或事件稀疏）时以轮询兜底
    refetchInterval: poll ? 2000 : false,
    ...options,
  });
  // 连接状态（FR-014）：EventSource 断开时自动重连；恢复后重读快照补齐
  const [connection, setConnection] = useState<"open" | "reconnecting">("open");
  useEffect(() => {
    setConnection("open");
    if (!sessionId || typeof EventSource === "undefined") return;
    const source = new EventSource(streamUrl(sessionId), {
      withCredentials: true,
    });
    const refresh = () =>
      client.invalidateQueries({
        queryKey: [...AGENT_KEY, "items", sessionId],
      });
    source.onmessage = refresh;
    source.addEventListener("message", refresh);
    source.onerror = () => setConnection("reconnecting");
    source.onopen = () => {
      setConnection("open");
      void refresh();
    };
    return () => source.close();
  }, [sessionId, client]);
  return {
    ...q,
    connection,
    apiError: q.isError ? asApiError(q.error) : null,
  };
}
