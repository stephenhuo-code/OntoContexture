import type { WriteOutcome } from "@contexture/ts-api";
import type { components } from "@contexture/ts-api/src/bff";
import { useEffect, useRef, useState } from "react";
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
  write?: (
    submission: Submission,
    signal: AbortSignal,
  ) => Promise<WriteOutcome>;
};
export type EditorProps = Editing & {
  signal: AbortSignal;
  revision: string;
  close: () => void;
  reload: () => void;
};
export function usePropertyEditor({
  signal,
  write,
  close,
  reload,
  pushLayer,
  invalidateSelf,
}: EditorProps) {
  const [error, fail] = useState("");
  const [pending, setPending] = useState<WriteOutcome>();
  const [busy, setBusy] = useState(false);
  const [locked, lock] = useState(false);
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
  useEffect(
    () =>
      pushLayer?.(() => {
        if (!submitting.current) close();
      }),
    [pushLayer, close],
  );
  function cancel() {
    if (!submitting.current) close();
  }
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
      locked ||
      signal.aborted
    )
      return;
    submitting.current = true;
    setBusy(true);
    fail("");
    try {
      const outcome = await write(submission, active);
      if (active.aborted) return;
      if (outcome.status === "completed" && !outcome.pendingChangeCount) {
        reread();
        invalidateSelf?.();
        return;
      }
      lock(true);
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
          lock(true);
          fail("其他窗口已修改，存在冲突。请重新读取后编辑。");
          return;
        }
        if (reason.status === 404) {
          lock(true);
          fail("属性已不存在。");
          return;
        }
      }
      lock(true);
      fail("保存结果未确认，请重新读取。");
    } finally {
      submitting.current = false;
      if (!active.aborted) setBusy(false);
    }
  }
  return { form, error, fail, pending, busy, locked, cancel, reread, save };
}
