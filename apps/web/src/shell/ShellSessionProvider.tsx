import { switchFeedback } from "../features/personas/defaults";
import { personaLabel } from "./settings/PersonaLabel";
// 042 外壳会话（FR-013、FR-055、SC-002）：进入工作空间时读取一次 /bff/v1/shell/session，
// 模块与二级项切换、身份重新核验均不重新读取；初始化完成前不显示外壳导航。
import type { ShellSession } from "@contexture/ts-api";
import { Button } from "@contexture/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { ApiFailure } from "../api";
import { useSession } from "../auth/SessionProvider";
import { zh } from "../i18n/zh-CN";
import { choosePersona, loadShellSession } from "./api";

/**
 * 按登录用户区分：身份核验后换了用户时重新初始化。
 * 键以 "session" 开头：SessionProvider 换用户时会清除其他查询，新用户的外壳初始化须保留；
 * 旧用户的条目在其外壳卸载后由 gcTime: 0 回收。
 */
export const shellSessionKey = (userId: string) =>
  ["session", "shell", userId] as const;

interface ShellContextValue {
  session: ShellSession;
  /** 用写接口返回的结果更新当前会话，不重新初始化 */
  update: (change: Partial<ShellSession>) => void;
  /** 切换 Persona 期间侧栏导航显示加载状态（FR-035） */
  navLoading: boolean;
  /** 选择 Persona（action = select）或“稍后”（personaId 为 null） */
  choose: (personaId: string | null, signal?: AbortSignal) => Promise<void>;
  notify: (message: string) => void;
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
    auth.state.status === "authenticated"
      ? JSON.stringify([auth.state.user.tenant_id, auth.state.user.user_id])
      : "";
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
  const instance = query.data?.loginInstance;
  const update = useCallback(
    (change: Partial<ShellSession>) =>
      client.setQueryData<ShellSession>(shellSessionKey(userId), (old) =>
        old && old.loginInstance === instance ? { ...old, ...change } : old,
      ),
    [client, userId, instance],
  );
  const refreshIfLost = useCallback(
    async (held: ShellSession["personas"]) => {
      const key = shellSessionKey(userId);
      const old = client.getQueryData<ShellSession>(key);
      if (!old || old.loginInstance !== instance) return;
      const current = old.currentPersona.persona;
      if (!current || !held.some((p) => p.id === current.id)) {
        await client.resetQueries({ queryKey: key, exact: true });
      } else update({ personas: held });
    },
    [client, userId, instance, update],
  );
  if (query.data)
    return (
      <ShellInstance
        key={JSON.stringify([userId, instance])}
        session={query.data}
        update={update}
        refreshIfLost={refreshIfLost}
      >
        {children}
      </ShellInstance>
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

// 通知、选择等待和定时器都属于单次登录。旧请求完成后不能影响新实例。
function ShellInstance({
  session,
  update,
  refreshIfLost,
  children,
}: Pick<ShellContextValue, "session" | "update"> & {
  refreshIfLost: (held: ShellSession["personas"]) => Promise<void>;
  children: ReactNode;
}) {
  const ui = useShellUi(update, refreshIfLost);
  return (
    <ShellContext.Provider value={{ session, update, ...ui }}>
      {children}
      {ui.toast && (
        <div className="shell-toast" role="status">
          {ui.toast}
        </div>
      )}
    </ShellContext.Provider>
  );
}

const t = zh.shell;

function useShellUi(
  update: (change: Partial<ShellSession>) => void,
  refreshIfLost: (held: ShellSession["personas"]) => Promise<void>,
) {
  const [navLoading, setNavLoading] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const timer = useRef<number | undefined>(undefined);
  useEffect(() => () => window.clearTimeout(timer.current), []);
  const notify = useCallback((message: string) => {
    setToast(message);
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setToast(null), 6000);
  }, []);
  const choose = useCallback(
    async (personaId: string | null, signal?: AbortSignal) => {
      setNavLoading(true);
      try {
        const result = await choosePersona(
          personaId ? { action: "select", personaId } : { action: "defer" },
          signal,
        );
        if (signal?.aborted) return;
        update({
          currentPersona: result.currentPersona,
          navigation: result.navigation,
        });
        const persona = result.currentPersona.persona;
        if (personaId && persona) {
          // 046 判定切换结果。042 菜单与首次选择保留带目标名的提示。
          const feedback = switchFeedback(result);
          const name = personaLabel(persona);
          if (feedback === "已切换，个人默认保存失败")
            notify("已切换到 " + name + "，默认 Persona 保存失败");
          else if (feedback === "已切换，已保存个人默认")
            notify(t.persona.switched(name, true));
          else notify(signal ? feedback : t.persona.switched(name, false));
        } else notify(t.persona.deferred);
      } catch (error) {
        if (signal?.aborted) return;
        const failure = error instanceof ApiFailure ? error : null;
        if (signal && failure?.status === 401) {
          window.dispatchEvent(new Event("settings-expired"));
          return;
        }
        const latest = failure?.error.details?.personas;
        if (
          failure?.error.code === "shell.persona_not_held" &&
          Array.isArray(latest)
        ) {
          await refreshIfLost(latest as ShellSession["personas"]);
          if (!signal?.aborted) notify(t.persona.notHeld);
        } else notify(failure?.error.message ?? t.persona.failed);
      } finally {
        setNavLoading(false);
      }
    },
    [notify, update, refreshIfLost],
  );
  return { navLoading, choose, notify, toast };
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
