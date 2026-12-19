import { flushSync } from "react-dom";
import type { ChangeDefault } from "./SystemDefault";
import { useEffect, useRef, useState, type FormEvent } from "react";
import type { components } from "@contexture/ts-api/src/bff";
import { ApiFailure } from "../../api";
import { WriteOutcomeNotice } from "../../shell/feedback/WriteOutcomeNotice";
import { invalidateMemberDetails, type UserRef } from "../members";
import { directChanges, refreshMembers } from "./directMembers";
import { DirectMembers } from "./DirectMembers";
import { isPending, verificationMessage, writeFailure } from "./api";

type Schema = components["schemas"];
type Command =
  | { kind: "create"; body: Schema["PersonaCreate"] }
  | { kind: "edit"; id: string; body: Schema["PersonaEdit"] }
  | { kind: "members"; id: string; body: Schema["PersonaMemberChange"] };
type Result = Schema["PersonaMutation"];
export type PersonaActions = {
  permits?: (path: import("./api").WritePath) => boolean;
  changeDefault?: ChangeDefault;
  write: (command: Command, signal: AbortSignal) => Promise<Result>;
  refresh: (signal: AbortSignal) => Promise<void>;
};
type Props = {
  actions: PersonaActions;
  signal: AbortSignal;
  epoch: number;
  pushLayer?: (dismiss: () => void) => () => void;
  cancel: () => void;
  reload: () => void;
  done: (id: string) => void;
  canChoose: boolean;
} & (
  | { kind: "create"; persona?: never }
  | { kind: "edit" | "members"; persona: Schema["ManagedPersonaDetail"] }
);

function normalizeFields(name: string, display: string, creating: boolean) {
  const fixed = name.trim();
  const text = display.trim();
  if (!fixed) return { issue: "请输入名称" } as const;
  if (Array.from(fixed).length > 128 || Array.from(text).length > 128)
    return { issue: "名称和显示名称最多 128 个字符" } as const;
  if (
    creating &&
    (name.includes("::") ||
      Array.from(name).some((c) => c.charCodeAt(0) < 32 || '>"'.includes(c)))
  )
    return { issue: "名称包含不允许的字符" } as const;
  return { fixed, text };
}

export function PersonaForm({
  kind,
  persona,
  actions,
  canChoose,
  signal,
  epoch,
  cancel,
  reload,
  done,
  pushLayer,
}: Props) {
  const [name, setName] = useState(persona?.name ?? "");
  const [display, setDisplay] = useState(persona?.displayName ?? "");
  const [description, setDescription] = useState(persona?.description ?? "");
  const [users, setUsers] = useState<UserRef[]>(() =>
    kind === "members" ? (persona.directMembers ?? []) : [],
  );
  const [candidateReady, setCandidateReady] = useState(false);
  const [restricted, setRestricted] = useState(false);
  const [issue, setIssue] = useState("");
  const [refreshFailed, setRefreshFailed] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [conflict, setConflict] = useState(false);
  const [result, setResult] = useState<Result>();
  const request = useRef<AbortController | null>(null);
  const blocked =
    busy ||
    conflict ||
    !!result ||
    (!canChoose && (kind === "members" || users.length > 0));
  const waitingForCandidates =
    !candidateReady && (kind === "members" || users.length > 0);
  const changes = directChanges(persona?.directMembers ?? [], users);
  const title =
    kind === "create"
      ? "新建 Persona"
      : kind === "edit"
        ? "编辑 Persona"
        : "管理直接成员";
  useEffect(() => {
    const abort = () => request.current?.abort();
    signal.addEventListener("abort", abort);
    return () => {
      abort();
      signal.removeEventListener("abort", abort);
    };
  }, [signal]);
  useEffect(
    () =>
      pushLayer?.(() => {
        if (!busy) {
          if (conflict || result) reload();
          else cancel();
        }
      }),
    [pushLayer, cancel, busy, conflict, result, reload],
  );

  function build(): Command | undefined {
    if (kind === "members") {
      if (!changes || !persona.baseline) return;
      return {
        kind,
        id: persona.id,
        body: { baseline: persona.baseline, ...changes },
      };
    }
    const normalized = normalizeFields(name, display, kind === "create");
    if (normalized.issue !== undefined) {
      setIssue(normalized.issue);
      return;
    }
    const { fixed, text } = normalized;
    if (kind === "create") {
      return {
        kind,
        body: {
          name: fixed,
          ...(text && { displayName: text }),
          ...(description && { description }),
          ...(changes && { directMembers: changes.add }),
        },
      };
    }
    if (!persona.baseline) return;
    const body: Schema["PersonaEdit"] = { baseline: persona.baseline };
    if (text !== (persona.displayName ?? "")) body.displayName = text || null;
    if (description !== (persona.description ?? ""))
      body.description = description || null;
    if (Object.keys(body).length === 1) {
      setIssue("没有可保存的修改");
      return;
    }
    return { kind, id: persona.id, body };
  }
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (blocked || waitingForCandidates || request.current || signal.aborted)
      return;
    const command = build();
    if (!command) return;
    const ctrl = new AbortController();
    request.current = ctrl;
    setBusy(true);
    setIssue("");
    let accepted = false;
    try {
      const reply = await actions.write(command, ctrl.signal);
      if (ctrl.signal.aborted) return;
      accepted = true;
      const id = persona?.id ?? reply.id;
      if (
        reply.outcome.status !== "completed" ||
        reply.verification !== "verified"
      ) {
        setResult(reply);
        return;
      }
      if (!id || (reply.id && reply.id !== id)) {
        setIssue("结果未核实，请重新查看");
        setConflict(true);
        return;
      }
      // Unregister this closing picker before notifying the other active 047 views.
      flushSync(() => setRefreshing(true));
      // A label change can affect disambiguation even outside the direct roster.
      if (
        command.kind === "create" ||
        (command.kind === "edit" && "displayName" in command.body)
      )
        await invalidateMemberDetails(epoch);
      else if (changes && kind === "members")
        await refreshMembers(
          invalidateMemberDetails,
          epoch,
          changes,
          reply.verification,
        );
      if (ctrl.signal.aborted) return;
      await actions.refresh(ctrl.signal);
      if (!ctrl.signal.aborted) done(id);
    } catch (error) {
      if (ctrl.signal.aborted) return;
      setRefreshing(false);
      if (accepted) {
        setRefreshFailed(true);
        setConflict(true);
        setIssue("刷新失败，请重新加载");
      } else if (error instanceof ApiFailure && error.status === 422) {
        setIssue("请核对输入后重新保存");
      } else if (error instanceof ApiFailure && error.status === 409) {
        if (kind === "create") setIssue("名称已被占用，请更换名称");
        else {
          setConflict(true);
          setIssue(
            kind === "members"
              ? "名单已变，请重新加载后核对并确认"
              : "资料已变，请重新加载后核对",
          );
        }
      } else {
        setConflict(true);
        if (
          error instanceof ApiFailure &&
          [401, 403, 404].includes(error.status)
        )
          setRestricted(true);
        setIssue(writeFailure(error));
      }
    } finally {
      if (!ctrl.signal.aborted) {
        request.current = null;
        setBusy(false);
      }
    }
  }
  if (restricted)
    return (
      <div role="alert">
        {issue} <button onClick={reload}>重新加载</button>
        <button disabled>保存</button>
      </div>
    );
  if (refreshing) return <p role="status">正在重新读取…</p>;
  return (
    <form
      className="cp-form"
      role="dialog"
      aria-label={title}
      onSubmit={submit}
    >
      <h2>{title}</h2>
      <fieldset disabled={blocked}>
        {kind !== "members" && (
          <>
            <label>
              {persona ? "名称" : "名称（必填）"}
              <input
                readOnly={!!persona}
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
            </label>
            {!persona && (
              <small>
                最多 128 个字符，不能包含 ::、&gt;、英文双引号或控制字符。
              </small>
            )}
            <label>
              显示名称
              <input
                value={display}
                placeholder="留空时使用名称"
                onChange={(e) => setDisplay(e.target.value)}
              />
            </label>
            <label>
              描述
              <textarea
                rows={3}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
              />
            </label>
          </>
        )}
        {canChoose && !refreshFailed && kind !== "edit" && (
          <DirectMembers
            epoch={epoch}
            signal={signal}
            selected={users}
            onReadyChange={setCandidateReady}
            onChange={setUsers}
            disabled={blocked}
            creating={kind === "create"}
          />
        )}
      </fieldset>
      {!canChoose && users.length > 0 && (
        <p role="alert">成员权限已变化，请重新加载后核对。</p>
      )}
      {issue && <p role="alert">{issue}</p>}
      {result &&
        (!isPending(result.outcome.status) ? (
          <p role="status">
            {verificationMessage(result.outcome.status, result.verification)}
          </p>
        ) : (
          <WriteOutcomeNotice outcome={result.outcome} />
        ))}
      <footer>
        <button
          type="button"
          disabled={busy}
          onClick={conflict || result ? reload : cancel}
        >
          取消
        </button>
        {(conflict || result) && (
          <button type="button" onClick={reload}>
            重新加载
          </button>
        )}
        <button
          type="submit"
          disabled={
            blocked || waitingForCandidates || (kind === "members" && !changes)
          }
        >
          {kind === "create" ? "创建" : "保存"}
        </button>
      </footer>
    </form>
  );
}
