import { useEffect, useState, type ReactNode } from "react";
import type { MemberDetail, ApiError, PersonaLabel } from "@contexture/ts-api";
import { bff, toApiError } from "../../api";
import { MemberLabel, Failure } from "./MemberDirectory";

type Watcher = { epoch: number; userId: string; reload: () => Promise<void> };
const watchers = new Set<Watcher>();
export async function invalidateMemberDetails(
  epoch: number,
  userIds?: readonly string[],
) {
  const ids = userIds && new Set(userIds);
  await Promise.all(
    [...watchers]
      .filter((w) => w.epoch === epoch && (!ids || ids.has(w.userId)))
      .map((w) => w.reload()),
  );
}
export function personaName(p: PersonaLabel) {
  return p.disambiguate && p.displayName && p.displayName !== p.name
    ? p.displayName + "（" + p.name + "）"
    : p.displayName || p.name;
}
function labels(refs: { name: string; displayName?: string }[]) {
  return refs.map((r) => r.displayName || r.name).join("、") || "无";
}
function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-wrap justify-between gap-3 border-b border-slate-100 py-3">
      <dt>{label}</dt>
      <dd className="break-words text-slate-600">{children}</dd>
    </div>
  );
}
function Details({ data, retry }: { data: MemberDetail; retry: () => void }) {
  const { teams, roles, personas } = data;
  function issue(state: string) {
    return state === "denied" ? (
      "访问受限"
    ) : (
      <button type="button" onClick={retry}>
        加载失败，重试
      </button>
    );
  }
  return (
    <>
      <div className="flex items-center gap-3">
        <MemberLabel row={{ user: data.user }} />
      </div>
      {data.description && (
        <p className="whitespace-pre-wrap break-words text-slate-600">
          {data.description}
        </p>
      )}
      <h3 className="font-medium">工作空间</h3>
      <dl>
        <Row label="团队">
          {teams.state === "ready" ? labels(teams.value) : issue(teams.state)}
        </Row>
        {roles.state === "ready" ? (
          <>
            <Row label="直接角色">{labels(roles.value.direct)}</Row>
            <Row label="继承角色">{labels(roles.value.inherited)}</Row>
          </>
        ) : (
          <Row label="角色">{issue(roles.state)}</Row>
        )}
      </dl>
      <h3 className="font-medium">Persona</h3>
      {personas.state === "ready" ? (
        <dl>
          <Row label="直接分配">
            {personas.value.direct.map((p) => (
              <span className="mr-2" key={p.id}>
                {personaName(p)}
              </span>
            ))}
            {!personas.value.direct.length && "无"}
          </Row>
          <Row label="团队继承">
            {personas.value.inherited.map(({ persona, sources }) => (
              <div key={persona.id}>
                <span>{personaName(persona)}</span>
                {sources.length > 0 && <small> · {labels(sources)}</small>}
              </div>
            ))}
            {!personas.value.inherited.length && "无"}
          </Row>
        </dl>
      ) : (
        issue(personas.state)
      )}
    </>
  );
}

type Props = {
  userId: string;
  epoch?: number;
  onClose: () => void;
  signal?: AbortSignal;
};
type Result = { data: MemberDetail } | { error: ApiError };
function Detail({ userId, epoch = 0, onClose, signal }: Props) {
  const [result, setResult] = useState<Result>();
  const [attempt, retry] = useState(0);
  useEffect(() => {
    if (signal?.aborted) return;
    let current: AbortController | undefined;
    async function reload() {
      current?.abort();
      setResult(undefined);
      const request = new AbortController();
      current = request;
      try {
        const { data, error, response } = await bff.GET(
          "/bff/v1/members/users/{userId}",
          { params: { path: { userId } }, signal: request.signal },
        );
        if (!request.signal.aborted)
          setResult(
            data?.user.id === userId
              ? { data }
              : { error: toApiError(error, response.status) },
          );
      } catch {
        if (!request.signal.aborted) setResult({ error: toApiError(null, 0) });
      }
    }
    const instance = { userId, epoch, reload };
    watchers.add(instance);
    function dispose() {
      current?.abort();
      watchers.delete(instance);
    }
    function cancel() {
      dispose();
      setResult(undefined);
    }
    signal?.addEventListener("abort", cancel, { once: true });
    void reload();
    return () => {
      dispose();
      signal?.removeEventListener("abort", cancel);
    };
  }, [userId, epoch, signal, attempt]);
  const again = () => retry((n) => n + 1);
  return (
    <section
      role="dialog"
      aria-label="成员详情"
      className="max-h-full space-y-4 overflow-auto bg-white p-5 text-sm"
    >
      <header className="flex justify-between">
        <h2 className="text-base font-semibold">成员详情</h2>
        <button type="button" onClick={onClose} aria-label="关闭成员详情">
          关闭
        </button>
      </header>
      {!result ? (
        <p role="status">加载中…</p>
      ) : "error" in result ? (
        <Failure error={result.error} retry={again} />
      ) : (
        <Details data={result.data} retry={again} />
      )}
    </section>
  );
}
export function MemberDetailDialog(props: Props) {
  return (
    <Detail key={JSON.stringify([props.epoch, props.userId])} {...props} />
  );
}
