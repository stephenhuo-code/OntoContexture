import type { WriteOutcome } from "@contexture/ts-api";
import type { components } from "@contexture/ts-api/src/bff";
import { useCallback, useEffect, useRef, useState } from "react";
import { ApiFailure } from "../../api";
import type { ProfileExtensionProps } from "../../shell/settings";
import type { Category } from "./read";

type Schemas = components["schemas"];
export type Submission =
  | { kind: "create"; category: Category; body: Schemas["PropertyCreate"] }
  | { kind: "edit"; category: Category; body: Schemas["PropertyEdit"] }
  | { kind: "value"; body: Schemas["MyPropertyEdit"] };

// 只有经门禁批准、独立读回核对后才可交付 completed。宿主当前不装配写适配器。
export type Editing = Partial<
  Pick<ProfileExtensionProps, "pushLayer" | "invalidateSelf">
> & {
  invalidateDefinitions?: (category: Category) => void;
  write?: ((
    submission: Submission,
    signal: AbortSignal,
  ) => Promise<WriteOutcome>) & {
    permits?: (kind: Submission["kind"]) => boolean;
  };
};
export type EditorProps = Editing & {
  signal: AbortSignal;
  revision: string;
  close: () => void;
  reload: () => void;
};
function inconsistent(outcome: WriteOutcome) {
  const count =
    outcome.pendingChangeCount === undefined ? 0 : outcome.pendingChangeCount;
  return (
    !["completed", "pending_approval", "in_progress"].includes(
      outcome.status,
    ) ||
    !Number.isSafeInteger(count) ||
    count < 0 ||
    (outcome.status === "pending_approval" &&
      !outcome.changeRequestId?.trim()) ||
    (outcome.status === "completed" &&
      (outcome.jobId !== undefined || outcome.changeRequestId !== undefined))
  );
}

export function usePropertyEditor({
  signal,
  write,
  close,
  reload,
  pushLayer,
  invalidateSelf,
  invalidateDefinitions,
}: EditorProps) {
  const [error, fail] = useState("");
  const [pending, setPending] = useState<WriteOutcome>();
  const [busy, setBusy] = useState(false);
  const [locked, setLocked] = useState(false);
  const stale = useRef(false);
  function lock() {
    stale.current = true;
    setLocked(true);
  }
  const submitting = useRef(false);
  const request = useRef<AbortController | null>(null);
  const form = useRef<HTMLFormElement>(null);
  useEffect(() => {
    const opener = document.activeElement;
    const controller = new AbortController();
    request.current = controller;
    const abort = () => controller.abort();
    signal.addEventListener("abort", abort);

    form.current
      ?.querySelector<HTMLElement>("input:enabled,textarea:enabled")
      ?.focus();
    return () => {
      signal.removeEventListener("abort", abort);
      abort();
      if (!signal.aborted && opener instanceof HTMLElement) opener.focus();
    };
  }, [signal]);
  const cancel = useCallback(() => {
    if (submitting.current) return;
    close();
    if (stale.current) reload();
  }, [close, reload]);
  useEffect(() => pushLayer?.(cancel), [pushLayer, cancel]);
  function reread() {
    close();
    reload();
  }
  async function save(submission: Submission) {
    const active = request.current?.signal;
    if (
      !active ||
      active.aborted ||
      !write ||
      submitting.current ||
      stale.current ||
      signal.aborted
    )
      return;
    submitting.current = true;
    setBusy(true);
    fail("");
    try {
      const outcome = await write(submission, active);
      if (active.aborted) return;
      if (inconsistent(outcome)) {
        lock();
        fail("保存结果未确认，请重新读取。");
        return;
      }
      if (outcome.status === "completed" && !outcome.pendingChangeCount) {
        reread();
        if (submission.kind !== "value")
          invalidateDefinitions?.(submission.category);
        if (submission.kind === "value" || submission.category === "user")
          invalidateSelf?.();
        return;
      }
      lock();
      if (
        outcome.status === "pending_approval" ||
        outcome.status === "in_progress"
      )
        setPending(outcome);
      else if ((outcome.pendingChangeCount ?? 0) > 0)
        setPending({ ...outcome, status: "in_progress" });
      else fail("保存结果未确认，请重新读取。");
    } catch (reason) {
      if (active.aborted) return;
      if (reason instanceof ApiFailure) {
        if (reason.status === 401 || reason.status === 403) {
          reread();
          if (reason.status === 401)
            window.dispatchEvent(new Event("settings-expired"));
          return;
        }
        if (reason.status === 422) {
          fail("输入不合法，请检查后重试。");
          return;
        }
        if (
          reason.status === 409 &&
          reason.error.code === "properties.name_conflict"
        ) {
          fail("属性名已存在");
          return;
        }
        if (
          reason.status === 409 &&
          reason.error.code === "properties.conflict"
        ) {
          lock();
          fail("其他窗口已修改，存在冲突。请重新读取后编辑。");
          return;
        }
        if (
          reason.status === 409 &&
          reason.error.code === "upstream.rejected"
        ) {
          fail("保存被拒绝，请检查输入后重试。");
          return;
        }
        if (reason.status === 404) {
          lock();
          fail("属性已不存在。");
          return;
        }
      }
      lock();
      fail("保存结果未确认，请重新读取。");
    } finally {
      submitting.current = false;
      if (!active.aborted) setBusy(false);
    }
  }
  return { form, error, fail, pending, busy, locked, cancel, reread, save };
}
