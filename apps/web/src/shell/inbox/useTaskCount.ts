// 未结任务数（FR-051）：同一用户同一领域 30 秒内不重复请求，不轮询，失败按 0 且不提示
import { useQuery, type QueryClient } from "@tanstack/react-query";
import { loadTaskCount } from "../api";
import { useShellSession } from "../ShellSessionProvider";

const ROOT = ["session", "shell", "task-count"] as const;

export function useTaskCount(): number {
  const { session } = useShellSession();
  const query = useQuery({
    queryKey: [
      ...ROOT,
      session.user.user_id,
      session.currentDomain?.fqn ?? null,
    ],
    queryFn: ({ signal }) => loadTaskCount(signal).catch(() => 0),
    staleTime: 30_000,
    retry: false,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  });
  return query.data ?? 0;
}

/** 待办被处理后由处理方（008）调用，主动刷新徽标 */
export function invalidateTaskCount(client: QueryClient) {
  return client.invalidateQueries({ queryKey: ROOT });
}
