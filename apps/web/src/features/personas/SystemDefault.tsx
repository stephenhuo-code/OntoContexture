import { useEffect, useState, useRef } from "react";
import type { components } from "@contexture/ts-api/src/bff";
import { ApiFailure } from "../../api";
import { WriteOutcomeNotice } from "../../shell/feedback/WriteOutcomeNotice";
import { isPending, loadSystemDefault, writeFailure } from "./api";
import { refreshConfirmation } from "./defaults";
import { personaLabel } from "./label";

type Schema = components["schemas"];
export type ChangeDefault = (
  body: Schema["PersonaDefaultChange"],
  signal: AbortSignal,
) => Promise<Schema["PersonaMutation"]>;
type Props = {
  persona: Schema["ManagedPersonaRef"];
  removing: boolean;
  change: ChangeDefault;
  signal: AbortSignal;
  refresh?: (signal: AbortSignal) => Promise<void>;
  close: () => void;
  pushLayer?: (dismiss: () => void) => () => void;
};

export function SystemDefault({
  persona,
  removing,
  signal,
  change,
  close,
  refresh,
  pushLayer,
}: Props) {
  const [attempt, reload] = useState(0);
  const [state, setState] = useState<Schema["PersonaDefaultState"]>();
  const [stale, setStale] = useState(false);
  const [failed, setFailed] = useState(false);
  const [failedWrite, setFailedWrite] = useState("");
  const [result, setResult] = useState<Schema["PersonaMutation"]>();
  const [busy, setBusy] = useState(false);
  const ctrl = useRef<AbortController>();
  useEffect(() => {
    const c = new AbortController();
    ctrl.current = c;
    const stop = () => c.abort();
    if (signal.aborted) return stop;
    signal.addEventListener("abort", stop);
    setFailed(false);
    void loadSystemDefault(c.signal).then(
      (data) => {
        if (c.signal.aborted) return;
        const { current } = data;
        if (
          typeof data.canChange !== "boolean" ||
          (data.canChange &&
            (typeof data.baseline !== "string" || !data.baseline.trim())) ||
          (current !== null &&
            (!current?.id ||
              typeof current.name !== "string" ||
              !current.name.trim() ||
              (current.type !== undefined && current.type !== "persona") ||
              typeof current.nameCollision !== "boolean" ||
              (current.displayName != null &&
                typeof current.displayName !== "string")))
        )
          setFailed(true);
        else setState(data);
      },
      () => {
        if (!c.signal.aborted) setFailed(true);
      },
    );
    return () => {
      stop();
      signal.removeEventListener("abort", stop);
    };
  }, [signal, attempt]);
  useEffect(
    () =>
      pushLayer?.(() => {
        if (!busy) close();
      }),
    [pushLayer, busy, close],
  );
  if (failed)
    return (
      <p role="alert">
        系统默认读取失败{" "}
        <button onClick={() => reload((n) => n + 1)}>重试</button>
      </p>
    );
  if (!state) return <p role="status">正在加载…</p>;
  const { current, canChange, baseline } = state;
  const label = personaLabel(removing && current ? current : persona);
  const old = current ? personaLabel(current) : "未设置";
  const changed = stale || (current?.id === persona.id) !== removing;
  const obsolete =
    changed &&
    refreshConfirmation(removing ? null : persona, current).kind !== "confirm";
  const closed = obsolete || !canChange || !baseline || !!result;
  async function confirm() {
    const c = ctrl.current;
    if (closed || busy || !c || c.signal.aborted || !baseline) return;
    let accepted = false;
    setBusy(true);
    try {
      const reply = await change(
        {
          baseline,
          expectedId: current?.id ?? null,
          targetId: removing ? null : persona.id,
        },
        c.signal,
      );
      if (c.signal.aborted) return;
      accepted = true;
      if (
        reply.outcome.status === "completed" &&
        reply.verification === "verified"
      ) {
        await refresh?.(c.signal);
        if (!c.signal.aborted) close();
      } else setResult(reply);
    } catch (e) {
      if (c.signal.aborted) return;
      if (!accepted && e instanceof ApiFailure && e.status === 409) {
        setStale(true);
        setState(undefined);
        reload((n) => n + 1);
      } else
        setFailedWrite(accepted ? "刷新失败，请重新加载" : writeFailure(e));
    } finally {
      if (!c.signal.aborted) setBusy(false);
    }
  }
  return (
    <section role="dialog" aria-label="更改系统默认 Persona">
      <h2>更改系统默认 Persona</h2>
      {changed && (
        <p role="alert">
          系统默认已变化，本次修改未保存。最新系统默认：{old}。
        </p>
      )}
      {!obsolete && (!canChange || !baseline) && (
        <p role="alert">更改系统默认暂不可用</p>
      )}
      {result && isPending(result.outcome.status) && (
        <WriteOutcomeNotice outcome={result.outcome} />
      )}
      {(failedWrite || (result && !isPending(result.outcome.status))) && (
        <p role="alert">{failedWrite || "结果未核实，请重新查看"}</p>
      )}
      {closed || failedWrite ? (
        <button onClick={close}>返回详情</button>
      ) : (
        <>
          <p>
            {removing
              ? `取消「${label}」的系统默认设置？个人默认值保持不变。`
              : `将「${label}」设为系统默认？${current ? `将替换「${old}」。` : ""}没有个人默认值时，OpenMetadata 会回退到此值。此操作不会分配成员，也不会切换当前 Persona。`}
          </p>
          <footer>
            <button disabled={busy} onClick={close}>
              取消
            </button>
            <button disabled={busy} onClick={() => void confirm()}>
              确认
            </button>
          </footer>
        </>
      )}
    </section>
  );
}
