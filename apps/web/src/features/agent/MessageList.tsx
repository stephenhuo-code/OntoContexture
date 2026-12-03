import type { PageContext } from "@contexture/ts-api";
import { typeLabel } from "../assets/labels";
import type { Turn } from "./model";
import { SourceList } from "./SourceList";
import { ToolCallBlock } from "./ToolCallBlock";
import { adaptResult } from "./results/adapters";
import { ResultView } from "./results/ResultView";

export function contextLine(c: PageContext) {
  return `${typeLabel(c.entity_type)} ${c.display_name} · ${c.fqn}`;
}

/** 消息区（FR-007、FR-008）：用户消息上方显示发送时附带的上下文；回答依次为工具调用、文字、来源 */
export function MessageList({ turns, who }: { turns: Turn[]; who: string }) {
  return (
    <ol className="agent-messages" aria-label="消息">
      {turns.map((turn, i) => (
        <li key={turn.user?.id ?? `turn-${i}`} className="agent-turn">
          {turn.user && (
            <div className="agent-msg agent-msg--user">
              <small className="agent-msg__context">
                {turn.user.context
                  ? `附带：${contextLine(turn.user.context)}`
                  : "未附带页面上下文"}
              </small>
              <p>{turn.user.text}</p>
            </div>
          )}
          {turn.entries.map((e) =>
            e.kind === "tool" ? (
              <div key={e.id}>
                <ToolCallBlock call={e.call} who={who} />
                <ResultView result={adaptResult(e.call)} />
              </div>
            ) : e.kind === "error" ? (
              <p key={e.id} role="alert" className="agent-msg agent-msg--error">
                {e.text}
              </p>
            ) : e.kind === "text" ? (
              <div key={e.id} className="agent-msg agent-msg--agent">
                {e.text}
              </div>
            ) : null,
          )}
          <SourceList sources={turn.sources} />
        </li>
      ))}
    </ol>
  );
}
