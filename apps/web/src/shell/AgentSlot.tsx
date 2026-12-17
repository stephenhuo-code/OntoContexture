// 对话位置（FR-016）：留给织境 Agent，未开放；不参与 Persona 定制
import { Tooltip } from "@contexture/ui";
import { Link } from "react-router";
import { zh } from "../i18n/zh-CN";
import { NavIcon } from "./icons";

const t = zh.shell.agent;

export function AgentSlot({ rail }: { rail: boolean }) {
  // 图标条同样占用对话位置的固定高度，使一级导航图标不随展开收起移动（FR-007）
  if (rail)
    return (
      <section className="agent-slot" aria-label={t.slot}>
        <Tooltip content={t.newChatHint}>
          <Link
            to="/agents/new"
            className="shell-item"
            aria-label={t.newChatHint}
          >
            <NavIcon name="chat" strokeWidth={1.5} />
          </Link>
        </Tooltip>
      </section>
    );
  return (
    <section className="agent-slot" aria-label={t.slot}>
      <Link to="/agents/new" className="shell-item is-not-open">
        <NavIcon name="chat" strokeWidth={1.5} />
        <span className="ellipsis">{t.newChat}</span>
        <span className="not-open-tag">{zh.shell.notOpenTag}</span>
      </Link>
      <div className="shell-section-title">
        <span>{t.recent}</span>
        <span className="not-open-tag">{zh.shell.notOpenTag}</span>
      </div>
      <p className="shell-note">{t.recentEmpty}</p>
    </section>
  );
}
