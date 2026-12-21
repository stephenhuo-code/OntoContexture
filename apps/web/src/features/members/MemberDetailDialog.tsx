import { personaLabel as personaName } from "../personas/label";
import { useEffect, useState, type ReactNode } from "react";
import type { MemberDetail, ApiError } from "@contexture/ts-api";
import { bff, toApiError } from "../../api";
import { Failure } from "./MemberDirectory";

import { watchers } from "./detailInvalidation";
function labels(refs: { name: string; displayName?: string }[]) {
  return refs.map((r) => r.displayName || r.name).join("、") || "无";
}
function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-wrap justify-between gap-3 members-field border-b py-3">
      <dt>{label}</dt>
      <dd className="break-words">{children}</dd>
    </div>
  );
}
function Details({ data, retry }: { data: MemberDetail; retry: () => void }) {
  const { teams, roles, personas, domains, defaultPersona } = data;
  function issue(state: string) {
    return state === "denied" ? (
      "访问受限"
    ) : (
      <button className="members-link" type="button" onClick={retry}>
        加载失败，重试
      </button>
    );
  }
  return (
    <>
      <div className="members-identity">
        <span className="members-avatar" aria-hidden>
          {Array.from(data.user.displayName || data.user.name)[0]}
        </span>
        <div>
          <strong>{data.user.displayName || data.user.name}</strong>
          <small>@{data.user.name}</small>
        </div>
      </div>
      <h3 className="members-overview">概览</h3>
      <h3>基本信息</h3>
      <dl>
        <Row label="首选名称">{data.user.displayName || "未设置"}</Row>
        <Row label="描述">
          <span className="whitespace-pre-wrap">
            {data.description === undefined
              ? "未核实"
              : data.description || "无描述"}
          </span>
        </Row>
        <Row label="电子邮箱">
          {data.contactEmail === undefined
            ? "未核实"
            : data.contactEmail || "无"}
        </Row>
      </dl>
      <h3>身份与访问</h3>
      <dl>
        <Row label="管理员">
          {data.isAdmin === undefined ? "未核实" : data.isAdmin ? "是" : "否"}
        </Row>
        <Row label="所属领域">
          {!domains
            ? "未核实"
            : domains.state === "ready"
              ? labels(domains.value)
              : issue(domains.state)}
        </Row>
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
      <dl>
        <Row label="默认 Persona">
          {!defaultPersona
            ? "未核实"
            : defaultPersona.state === "ready"
              ? defaultPersona.value
                ? personaName(defaultPersona.value)
                : "未设置"
              : issue(defaultPersona.state)}
          <small className="block">可能来自系统默认</small>
        </Row>
      </dl>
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
      className="members-view members-detail max-h-full space-y-4 overflow-auto p-5 text-sm"
    >
      <header className="flex justify-between">
        <h2 className="text-base font-semibold">成员详情</h2>
        <button
          className="members-icon"
          type="button"
          onClick={onClose}
          aria-label="关闭成员详情"
        >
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
