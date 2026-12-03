import { useState } from "react";
import { useNavigate } from "react-router";
import { PageState } from "@contexture/ui";
import type { ApiError } from "@contexture/ts-api";
import { ApiFailure } from "../api";
import { createSession } from "../features/agent/api";
import { useSessions } from "../features/agent/useAgentSession";
import { asApiError } from "../features/sources/useLoad";
import { WORKBENCH_BASE } from "../features/agent/omnigent-embed";

/**
 * 新建对话（FR-003、D3）：织境自建轻量页。开始对话后在工作台打开新会话；
 * 「最近对话」来自 Omnigent（经 BFF），含加载中、空、失败状态。
 */
export function NewChatPage() {
  const navigate = useNavigate();
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const recent = useSessions(true);
  const start = async () => {
    const question = text.trim();
    if (!question) return;
    setBusy(true);
    setError(null);
    try {
      const s = await createSession({
        title: question.slice(0, 30),
        first_message: { text: question, context: null },
      });
      navigate(s.workbench_path ?? `${WORKBENCH_BASE}/c/${s.session_id}`);
    } catch (e) {
      setError(e instanceof ApiFailure ? e.error : asApiError(e));
      setBusy(false);
    }
  };
  return (
    <section className="agent-newchat" aria-label="新建对话">
      <h2>新建对话</h2>
      <p className="catalog-note">
        向数据助手提问：它会先经 OpenMetadata
        了解相关资产，再按你的角色只读查询数据，并注明来源。
      </p>
      <label>
        问题
        <textarea
          aria-label="问题"
          rows={4}
          value={text}
          onChange={(e) => setText(e.target.value)}
        />
      </label>
      <label>
        Agent
        {/* D2：本期只有一个默认 Agent */}
        <select aria-label="Agent" value="genius" disabled>
          <option value="genius">Genius（数据助手）</option>
        </select>
      </label>
      {error && (
        <p role="alert" className="agent-banner agent-banner--error">
          {error.code === "agent.unavailable"
            ? "Agent 服务暂时不可用，请稍后重试"
            : error.message}
          {error.trace_id && <small> · 追踪编号 {error.trace_id}</small>}
        </p>
      )}
      <button
        type="button"
        className="ctx-button ctx-button--primary"
        disabled={!text.trim() || busy}
        onClick={() => void start()}
      >
        开始对话
      </button>
      <h3>最近对话</h3>
      {recent.isPending && (
        <PageState kind="loading" title="正在读取最近对话" />
      )}
      {recent.isError && (
        <PageState
          kind="error"
          title={`最近对话读取失败 · ${asApiError(recent.error).code}`}
          description={asApiError(recent.error).message}
          actionLabel="重试"
          action={() => void recent.refetch()}
          traceId={asApiError(recent.error).trace_id}
        />
      )}
      {recent.data?.length === 0 && (
        <PageState kind="empty" title="还没有对话" />
      )}
      {!!recent.data?.length && (
        <ul className="agent-recent" aria-label="最近对话">
          {recent.data.map((s) => (
            <li key={s.session_id}>
              <a
                href={s.workbench_path ?? `${WORKBENCH_BASE}/c/${s.session_id}`}
                onClick={(e) => {
                  e.preventDefault();
                  navigate(
                    s.workbench_path ?? `${WORKBENCH_BASE}/c/${s.session_id}`,
                  );
                }}
              >
                {s.title || "未命名会话"}
              </a>{" "}
              <small>
                {new Date(s.updated_at).toLocaleString("zh-CN", {
                  hour12: false,
                })}
              </small>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
