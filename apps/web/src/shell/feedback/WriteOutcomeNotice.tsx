// 写结果的公共反馈（FR-060、FR-061）：待审批与后台处理；“已完成”的成功提示由调用方给出
import type { WriteOutcome } from "@contexture/ts-api";
import { Link } from "react-router";
import { zh } from "../../i18n/zh-CN";

const t = zh.shell.outcome;

export function WriteOutcomeNotice({ outcome }: { outcome: WriteOutcome }) {
  if (outcome.status === "completed") return null;
  const pending = outcome.status === "pending_approval";
  return (
    <div role="status" className="shell-notice is-info">
      <div className="shell-notice-text">
        <strong>{pending ? t.pendingTitle : t.progressTitle}</strong>
        <span>
          {pending ? t.pendingBody : t.progressBody}
          {!pending && outcome.pendingChangeCount
            ? t.pendingCount(outcome.pendingChangeCount)
            : null}
        </span>
      </div>
      {pending && (
        <Link to="/inbox/tasks" className="shell-notice-link">
          {t.viewTasks}
        </Link>
      )}
    </div>
  );
}
