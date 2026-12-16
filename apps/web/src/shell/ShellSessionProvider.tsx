// 042 外壳会话（FR-013、FR-055、SC-002）：进入工作空间时读取一次 /bff/v1/shell/session，
// 模块与二级项切换、身份重新核验均不重新读取；初始化完成前不显示外壳导航。
import type { ShellSession } from "@contexture/ts-api";
import { Button } from "@contexture/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, useContext, type ReactNode } from "react";
import { ApiFailure } from "../api";
import { useSession } from "../auth/SessionProvider";
import { zh } from "../i18n/zh-CN";
import { loadShellSession } from "./api";

/**
 * 按登录用户区分：身份核验后换了用户时重新初始化。
 * 键以 "session" 开头：SessionProvider 换用户时会清除其他查询，新用户的外壳初始化须保留；
 * 旧用户的条目在其外壳卸载后由 gcTime: 0 回收。
 */
export const shellSessionKey = (userId: string) =>
  ["session", "shell", userId] as const;

interface ShellContextValue {
  session: ShellSession;
  /** 用写接口返回的结果更新当前会话（US2 起使用），不重新初始化 */
  update: (change: Partial<ShellSession>) => void;
}

const ShellContext = createContext<ShellContextValue | null>(null);

export function useShellSession() {
  const value = useContext(ShellContext);
  if (!value)
    throw new Error("useShellSession 须在 ShellSessionProvider 内使用");
  return value;
}

export function ShellSessionProvider({ children }: { children: ReactNode }) {
  const client = useQueryClient();
  const auth = useSession();
  const userId =
    auth.state.status === "authenticated" ? auth.state.user.user_id : "";
  const key = shellSessionKey(userId);
  const query = useQuery({
    queryKey: key,
    queryFn: ({ signal }) => loadShellSession(signal),
    staleTime: Infinity,
    gcTime: 0,
    retry: false,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  });
  if (query.data)
    return (
      <ShellContext.Provider
        value={{
          session: query.data,
          update: (change) =>
            client.setQueryData<ShellSession>(key, (old) =>
              old ? { ...old, ...change } : old,
            ),
        }}
      >
        {children}
      </ShellContext.Provider>
    );
  if (query.isError)
    return (
      <ShellLoadFailure
        error={query.error}
        retry={() => void query.refetch()}
        retrying={query.isFetching}
      />
    );
  return (
    <div className="shell-boot" role="status" aria-busy="true">
      <span className="ctx-spinner" aria-hidden="true" />
      <p>{zh.shell.loading}</p>
    </div>
  );
}

function ShellLoadFailure({
  error,
  retry,
  retrying,
}: {
  error: unknown;
  retry: () => void;
  retrying: boolean;
}) {
  const session = useSession();
  const detail =
    error instanceof ApiFailure ? error.error : { code: "", trace_id: "" };
  return (
    <div className="shell-boot" role="alert">
      <h1>{zh.shell.loadFailed}</h1>
      <p>{zh.shell.loadFailedDescription}</p>
      <dl className="shell-boot-facts">
        {detail.code && (
          <div>
            <dt>{zh.shell.errorCode}</dt>
            <dd>{detail.code}</dd>
          </div>
        )}
        {detail.trace_id && (
          <div>
            <dt>{zh.shell.traceId}</dt>
            <dd>{detail.trace_id}</dd>
          </div>
        )}
      </dl>
      <div className="shell-boot-actions">
        <Button onClick={retry} busy={retrying}>
          {zh.shell.retry}
        </Button>
        <Button
          variant="secondary"
          busy={session.logoutPending}
          onClick={() => void session.logout()}
        >
          {zh.shell.logout}
        </Button>
      </div>
      {session.logoutError && <p role="alert">{zh.session.logoutFailure}</p>}
    </div>
  );
}
