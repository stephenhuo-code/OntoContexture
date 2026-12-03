import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router";
import { useQueryClient } from "@tanstack/react-query";
import type { ApiError } from "@contexture/ts-api";
import { ApiFailure } from "../../api";
import { useSession } from "../../auth/SessionProvider";
import { createSession, interruptSession, sendMessage } from "./api";
import { useAssistant } from "./AssistantContext";
import { ContextAttach } from "./ContextAttach";
import { MessageList } from "./MessageList";
import { buildTurns, sessionExpired } from "./model";
import { AGENT_KEY, useItems, useSessions } from "./useAgentSession";
import "./agent.css";

const failure = (e: unknown): ApiError =>
  e instanceof ApiFailure
    ? e.error
    : {
        code: "agent.unavailable",
        message: "Agent 服务暂时不可用",
        trace_id: "",
      };

/** 页面助手侧栏（FR-004、界面基线第 3 条）：会话与消息全部来自 Omnigent（经 BFF） */
export function AssistantPanel() {
  const a = useAssistant();
  const { state } = useSession();
  const who =
    state.status === "authenticated"
      ? state.user.display_name || state.user.user_id
      : "当前用户";
  const navigate = useNavigate();
  const client = useQueryClient();
  const [text, setText] = useState("");
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [history, setHistory] = useState(false);
  const [stopped, setStopped] = useState(false);
  const sent = useRef<string | null>(null);
  const sessions = useSessions(true, generating);
  const current = sessions.data?.find((s) => s.session_id === a.sessionId);
  const items = useItems(a.sessionId, generating);
  const running = generating || current?.status === "running";
  const turns = useMemo(
    () => buildTurns(items.data ?? [], running),
    [items.data, running],
  );
  const reconnecting = items.connection === "reconnecting";
  const delegationExpired = turns.some((t) =>
    t.entries.some(
      (e) =>
        e.kind === "tool" &&
        e.call.status === "failed" &&
        sessionExpired(e.call.output),
    ),
  );
  const expired = delegationExpired || error?.code === "auth.session_expired";
  const relogin = `/bff/v1/auth/login?return_to=${encodeURIComponent(
    `${window.location.pathname}${window.location.search}`,
  )}`;

  // 本轮完成：服务端会话已不在运行，且最后一轮（本次发送）已有回答或错误
  useEffect(() => {
    if (!generating) return;
    const last = turns.at(-1);
    const answered =
      last?.user?.text === sent.current &&
      last.entries.some((e) => e.kind === "text" || e.kind === "error");
    if (current?.status === "failed") setGenerating(false);
    else if (answered && current && current.status !== "running")
      setGenerating(false);
  }, [generating, turns, current]);

  const send = async () => {
    const body = text.trim();
    if (!body || generating || reconnecting) return;
    const input = { text: body, context: a.attach ? a.asset : null };
    setError(null);
    setStopped(false);
    setGenerating(true);
    sent.current = body;
    try {
      if (a.sessionId) {
        await sendMessage(a.sessionId, input);
      } else {
        const created = await createSession({
          title: body.slice(0, 30),
          first_message: input,
        });
        a.setSessionId(created.session_id);
      }
      setText("");
      await client.invalidateQueries({ queryKey: [...AGENT_KEY] });
    } catch (e) {
      setGenerating(false);
      setError(failure(e));
    }
  };

  const stop = async () => {
    if (!a.sessionId) return;
    try {
      await interruptSession(a.sessionId);
      setStopped(true);
      setGenerating(false);
      await client.invalidateQueries({ queryKey: [...AGENT_KEY] });
    } catch (e) {
      setError(failure(e));
    }
  };

  return (
    <aside className="agent-panel" aria-label="页面助手">
      <header className="agent-panel__head">
        <div>
          <h3>页面助手</h3>
          <small>
            Genius
            {current?.title
              ? ` · ${current.title}`
              : a.sessionId
                ? ""
                : " · 新会话"}
          </small>
        </div>
        <div className="agent-panel__actions">
          <button
            type="button"
            className="link-button"
            onClick={() => {
              a.setSessionId(null);
              setHistory(false);
              setError(null);
            }}
          >
            新会话
          </button>
          <button
            type="button"
            className="link-button"
            aria-expanded={history}
            onClick={() => setHistory(!history)}
          >
            历史会话
          </button>
          <button
            type="button"
            className="link-button"
            disabled={!current}
            onClick={() =>
              current && navigate(current.workbench_path ?? "/agents/workbench")
            }
          >
            在工作台继续
          </button>
          <button
            type="button"
            className="link-button"
            aria-label="关闭页面助手"
            onClick={() => a.setOpen(false)}
          >
            ✕
          </button>
        </div>
      </header>
      {expired && (
        <p role="alert" className="agent-banner agent-banner--error">
          登录已过期，会话与消息已保留。 <a href={relogin}>重新登录</a>
        </p>
      )}
      {reconnecting && (
        <p role="status" className="agent-banner">
          连接中断，正在重连…
        </p>
      )}
      {error && !expired && (
        <p role="alert" className="agent-banner agent-banner--error">
          {error.code === "agent.unavailable"
            ? "Agent 服务暂时不可用，请稍后重试"
            : error.message}
          {error.trace_id && <small> · 追踪编号 {error.trace_id}</small>}
        </p>
      )}
      {items.apiError && (
        <p role="alert" className="agent-banner agent-banner--error">
          会话读取失败 · {items.apiError.code}
        </p>
      )}
      {history ? (
        <ul className="agent-history" aria-label="历史会话">
          {sessions.isPending && <li>正在读取…</li>}
          {sessions.isError && <li role="alert">历史会话读取失败</li>}
          {sessions.data?.length === 0 && <li>还没有会话</li>}
          {sessions.data?.map((s) => (
            <li key={s.session_id}>
              <button
                type="button"
                className="link-button"
                onClick={() => {
                  a.setSessionId(s.session_id);
                  setHistory(false);
                }}
              >
                {s.title || "未命名会话"}
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <div className="agent-panel__body">
          {turns.length === 0 && !a.sessionId && (
            <p className="catalog-note">
              就当前资产提问，Agent 会先读取元数据再回答，并列出来源。
            </p>
          )}
          <MessageList turns={turns} who={who} />
          {generating && <p className="agent-progress">正在处理…</p>}
          {current?.status === "failed" && !generating && (
            <p role="alert" className="agent-banner agent-banner--error">
              本轮运行失败，请重试；如持续失败请联系管理员
            </p>
          )}
          {stopped && !generating && (
            <p className="agent-progress">已停止生成</p>
          )}
        </div>
      )}
      <footer className="agent-panel__input">
        <ContextAttach />
        <textarea
          aria-label="输入问题"
          value={text}
          rows={3}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (
              e.key === "Enter" &&
              !e.shiftKey &&
              !e.nativeEvent.isComposing
            ) {
              e.preventDefault();
              void send();
            }
          }}
        />
        {running && !stopped ? (
          <button
            type="button"
            className="ctx-button ctx-button--secondary"
            onClick={() => void stop()}
          >
            停止
          </button>
        ) : (
          <button
            type="button"
            className="ctx-button ctx-button--primary"
            disabled={!text.trim() || reconnecting}
            onClick={() => void send()}
          >
            发送
          </button>
        )}
        <small className="agent-panel__note">
          Agent 可读取元数据，并按你的角色只读查询源系统库与
          Doris（限时、限行、每次记录审计）；不执行终端、代码或定时任务。
        </small>
      </footer>
    </aside>
  );
}
