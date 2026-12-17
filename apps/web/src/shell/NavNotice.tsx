// 侧栏定制读取失败（FR-041、Edge Cases）：内容区顶部可关闭提示与重试
import { Button } from "@contexture/ui";
import { useState } from "react";
import { zh } from "../i18n/zh-CN";
import { loadNavigation } from "./api";
import { useShellSession } from "./ShellSessionProvider";

const t = zh.shell.navNotice;

export function NavNotice() {
  const { session, update } = useShellSession();
  const [dismissed, setDismissed] = useState(false);
  const [busy, setBusy] = useState(false);
  const nav = session.navigation;
  const persona = session.currentPersona.persona;
  if (nav.source !== "fallback_error" || dismissed) return null;
  const code = (nav.error as { code?: string } | undefined)?.code;
  const retry = async () => {
    if (!persona) return;
    setBusy(true);
    try {
      update({ navigation: await loadNavigation(persona.id) });
    } catch {
      /* 仍为默认导航，保留提示 */
    } finally {
      setBusy(false);
    }
  };
  return (
    <div role="alert" aria-label={t.title} className="shell-notice">
      <div className="shell-notice-text">
        <strong>{t.title}</strong>
        <span>{t.body}</span>
        {code && <small>{code}</small>}
      </div>
      {persona && (
        <Button variant="secondary" busy={busy} onClick={() => void retry()}>
          {zh.shell.retry}
        </Button>
      )}
      <button
        type="button"
        className="icon-button"
        aria-label={t.dismiss}
        onClick={() => setDismissed(true)}
      >
        ×
      </button>
    </div>
  );
}
