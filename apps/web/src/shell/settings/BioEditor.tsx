import { useEffect, useState, useRef } from "react";
import { bff } from "../../api";
import { useShellSession } from "../ShellSessionProvider";
import type { SectionContext } from "./registry";
import type { WriteOutcome } from "@contexture/ts-api";
import { WriteOutcomeNotice } from "../feedback/WriteOutcomeNotice";
export function BioEditor({
  original,
  ctx,
  cancel,
  reload,
}: {
  original: string | null;
  ctx: SectionContext;
  cancel: () => void;
  reload: () => void;
}) {
  const [pending, setPending] = useState<WriteOutcome>();
  const [value, set] = useState(original ?? "");
  const [busy, wait] = useState(false);
  const [error, fail] = useState("");
  const [locked, lock] = useState(false);
  const entry = useRef<HTMLTextAreaElement>(null);
  const { notify } = useShellSession();
  const active = useRef(false);
  useEffect(() => {
    active.current = true;
    entry.current?.focus();
    const remove = ctx.pushLayer(cancel);
    return () => {
      remove();
      active.current = false;
    };
  }, [ctx, cancel]);
  async function save() {
    wait(true);
    try {
      const { data, response } = await bff.PATCH(
        "/bff/v1/settings/profile/bio",
        {
          body: { originalDescription: original, description: value },
          signal: ctx.signal,
        },
      );
      if (!active.current || ctx.signal.aborted) return;
      if (response.status === 401) {
        window.dispatchEvent(new Event("settings-expired"));
        return;
      }
      if (
        response.status === 200 &&
        data &&
        "description" in data &&
        data.outcome.status === "completed" &&
        (data.description ?? "") === value
      ) {
        notify("简介已更新");
        reload();
        return;
      }
      if (response.status === 409) {
        lock(true);
        fail("简介已被其他窗口修改，存在冲突。");
        return;
      }
      if (response.status === 403) lock(true);
      if (response.status === 202) {
        setPending(data?.outcome);
        lock(true);
        fail(
          data?.outcome.status === "pending_approval"
            ? "等待审批"
            : "更新进行中",
        );
        return;
      }
      fail(
        response.status === 403
          ? "无权编辑简介"
          : response.ok || response.status >= 500
            ? "尚未确认更新"
            : "保存失败，请重试",
      );
    } catch {
      fail("尚未确认更新");
    } finally {
      wait(false);
    }
  }
  return (
    <div
      className="account-shade"
      onClick={(e) => {
        if (e.target === e.currentTarget) cancel();
      }}
    >
      <div
        className="account-edit account-bio"
        role="dialog"
        aria-label="编辑简介"
        aria-modal="true"
      >
        <button style={{ float: "right" }} aria-label="关闭" onClick={cancel}>
          ×
        </button>
        <h3>编辑简介</h3>
        {pending && <WriteOutcomeNotice outcome={pending} />}
        <textarea
          aria-label="简介"
          ref={entry}
          rows={6}
          value={value}
          disabled={busy}
          onChange={(e) => set(e.target.value)}
        />
        {error && (
          <p role="alert">
            {error} 重新读取会放弃当前草稿。
            <button onClick={reload}>重新读取</button>
          </p>
        )}
        <button className="account-plain" onClick={cancel}>
          取消
        </button>
        <button
          className="account-primary"
          disabled={busy || locked || value === (original ?? "")}
          onClick={() => void save()}
        >
          保存
        </button>
      </div>
    </div>
  );
}
