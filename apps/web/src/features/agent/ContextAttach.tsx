import { useAssistant } from "./AssistantContext";
import { contextLine } from "./MessageList";

/** 输入区上方的「发送时附带」（FR-006）：可移除、可恢复；未选中资产时提示不附带 */
export function ContextAttach() {
  const { asset, attach, setAttach } = useAssistant();
  if (!asset)
    return (
      <p className="agent-attach agent-attach--none">
        未选中资产，本条消息不附带页面上下文
      </p>
    );
  if (!attach)
    return (
      <p className="agent-attach agent-attach--removed">
        不附带页面上下文{" "}
        <button
          type="button"
          className="link-button"
          onClick={() => setAttach(true)}
        >
          附带当前资产
        </button>
      </p>
    );
  return (
    <p className="agent-attach">
      发送时附带：{contextLine(asset)}{" "}
      <button
        type="button"
        className="link-button"
        aria-label="移除附带的资产"
        onClick={() => setAttach(false)}
      >
        ×
      </button>
    </p>
  );
}
