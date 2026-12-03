import type { ToolCall, ToolStatus } from "./model";

const STATUS: Record<ToolStatus, string> = {
  running: "进行中",
  completed: "完成",
  failed: "失败",
  cancelled: "已取消",
};

/** 工具调用块（FR-008）：名称、状态、参数与调用身份 */
export function ToolCallBlock({ call, who }: { call: ToolCall; who: string }) {
  return (
    <details className={`agent-tool agent-tool--${call.status}`}>
      <summary>
        <span className="agent-tool__name">{call.name}</span>
        <span className="agent-tool__status">{STATUS[call.status]}</span>
      </summary>
      <dl className="agent-tool__body">
        <div>
          <dt>参数</dt>
          <dd>
            <pre>{JSON.stringify(call.args, null, 2)}</pre>
          </dd>
        </div>
        <div>
          <dt>调用身份</dt>
          <dd>{who}（经默认 Agent Genius，委托身份）</dd>
        </div>
        {call.status === "failed" && call.output && (
          <div>
            <dt>错误</dt>
            <dd>{call.output}</dd>
          </div>
        )}
      </dl>
    </details>
  );
}
