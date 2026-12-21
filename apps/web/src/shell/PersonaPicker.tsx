import { personaLabel as label } from "./settings/PersonaLabel";
// 首次选择（FR-032）：只能通过“稍后”或确认选择关闭，Esc 与点击外部不关闭
import { Button } from "@contexture/ui";
import { useState } from "react";
import { createPortal } from "react-dom";
import { zh } from "../i18n/zh-CN";
import { useShellSession } from "./ShellSessionProvider";

const t = zh.shell.persona;

export function PersonaPicker() {
  const { session, choose } = useShellSession();
  const [picked, setPicked] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const current = session.currentPersona;
  if (current.state !== "unselected" || !current.needsChoice) return null;
  const submit = async (id: string | null) => {
    setBusy(true);
    try {
      await choose(id);
    } finally {
      setBusy(false);
    }
  };
  return createPortal(
    <div className="shell-scrim">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="persona-picker-title"
        className="shell-modal"
      >
        <div className="shell-modal-head">
          <h2 id="persona-picker-title">{t.pickTitle}</h2>
        </div>
        <div className="shell-modal-body">
          <p>{t.pickDescription}</p>
          <div role="radiogroup" aria-labelledby="persona-picker-title">
            {session.personas.map((p) => (
              <button
                key={p.id}
                type="button"
                role="radio"
                aria-checked={picked === p.id}
                className={
                  picked === p.id ? "tree-row is-selected" : "tree-row"
                }
                onClick={() => setPicked(p.id)}
              >
                {label(p)}
              </button>
            ))}
          </div>
        </div>
        <div className="shell-modal-foot">
          <span className="shell-muted">{t.saveHint}</span>
          <Button
            variant="secondary"
            disabled={busy}
            onClick={() => void submit(null)}
          >
            {t.later}
          </Button>
          <Button
            disabled={!picked}
            busy={busy}
            onClick={() => void submit(picked)}
          >
            {t.confirm}
          </Button>
        </div>
      </div>
    </div>,
    document.body,
  );
}
