import { Button } from "@contexture/ui";
import type { ReactNode } from "react";
import { WriteOutcomeNotice } from "../../shell/feedback/WriteOutcomeNotice";
import type { usePropertyEditor } from "./usePropertyEditor";

export function PropertyWriteFeedback({
  title,
  editor,
  submit,
  children,
}: {
  title: string;
  editor: ReturnType<typeof usePropertyEditor>;
  submit: () => void;
  children: ReactNode;
}) {
  const { form, cancel, pending, error, busy, locked, reread } = editor;
  return (
    <div
      className="account-shade"
      onClick={(e) => {
        if (e.target === e.currentTarget) cancel();
      }}
    >
      <form
        role="dialog"
        aria-label={title}
        aria-modal="true"
        className="account-edit cp-editor"
        ref={form}
        onSubmit={(e) => {
          e.preventDefault();
          if (!busy && !locked) submit();
        }}
      >
        <h3>{title}</h3>
        <fieldset disabled={busy || locked}>{children}</fieldset>
        {pending && <WriteOutcomeNotice outcome={pending} />}
        {error && <p role="alert">{error}</p>}
        {locked && <p>重新读取会放弃当前草稿。</p>}
        <div className="cp-actions">
          <Button
            type="button"
            variant="ghost"
            disabled={busy}
            onClick={cancel}
          >
            取消
          </Button>
          {locked ? (
            <Button type="button" onClick={reread}>
              重新读取
            </Button>
          ) : (
            <Button type="submit" disabled={busy}>
              保存
            </Button>
          )}
        </div>
      </form>
    </div>
  );
}
