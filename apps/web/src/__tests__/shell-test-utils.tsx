import { render, screen } from "@testing-library/react";
import { MemoryRouter, useNavigate } from "react-router";
import { vi } from "vitest";
import type { ShellSession } from "@contexture/ts-api";
import { App } from "../App";
import { shellSession } from "./shell-fixtures";

export function stubIdentity(
  name = "真实工程师",
  session: Partial<ShellSession> = {},
) {
  const paths: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const path = new URL(request.url, "http://localhost").pathname;
      paths.push(path);
      // 042：外壳会话初始化与身份；业务接口一律 404（本工具只验证外壳）
      const body =
        path === "/bff/v1/shell/session"
          ? shellSession(session, name)
          : path === "/bff/v1/me"
            ? {
                tenant_id: "local",
                user_id: "subject-1",
                display_name: name,
                roles: ["ai-engineer"],
              }
            : { code: "test.unmatched", message: path, trace_id: "" };
      const known = path === "/bff/v1/shell/session" || path === "/bff/v1/me";
      return new Response(JSON.stringify(body), {
        status: known ? 200 : 404,
        headers: { "Content-Type": "application/json" },
      });
    }),
  );
  return paths;
}
function HistoryButtons() {
  const navigate = useNavigate();
  return (
    <aside aria-label="测试历史">
      <button onClick={() => navigate(-1)}>测试后退</button>
      <button onClick={() => navigate(1)}>测试前进</button>
    </aside>
  );
}
/** 把窗口设为指定宽度并通知外壳（≤ 850px 为窄屏） */
export function setWidth(width: number) {
  Object.defineProperty(window, "innerWidth", {
    configurable: true,
    writable: true,
    value: width,
  });
  window.dispatchEvent(new Event("resize"));
}
export async function openShell(path = "/home", history = false) {
  const view = render(
    <MemoryRouter initialEntries={[path]}>
      <App />
      {history && <HistoryButtons />}
    </MemoryRouter>,
  );
  await screen.findByLabelText(/当前账号：/);
  return view;
}

type Handler = (body: unknown) => { status?: number; body: unknown };
/**
 * 042 US2 起：外壳接口桩。`/bff/v1/me` 与 `/bff/v1/shell/session` 默认应答；
 * `handlers` 以 “方法 路径” 为键返回其他外壳接口的响应；记录全部请求（方法、路径、正文）。
 */
export function stubShellApi(
  session: Partial<ShellSession> = {},
  handlers: Record<string, Handler> = {},
  name = "真实工程师",
) {
  const calls: { method: string; path: string; body?: unknown }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const url = new URL(request.url, "http://localhost");
      const text = request.method === "GET" ? "" : await request.clone().text();
      const body = text ? (JSON.parse(text) as unknown) : undefined;
      calls.push({ method: request.method, path: url.pathname, body });
      const key = `${request.method} ${url.pathname}`;
      let out: { status?: number; body: unknown };
      if (handlers[key]) out = handlers[key](body);
      else if (key === "GET /bff/v1/shell/session")
        out = { body: shellSession(session, name) };
      else if (key === "GET /bff/v1/me")
        out = {
          body: {
            tenant_id: "local",
            user_id: "subject-1",
            display_name: name,
            roles: ["ai-engineer"],
          },
        };
      else
        out = {
          status: 404,
          body: { code: "test.unmatched", message: key, trace_id: "" },
        };
      return new Response(JSON.stringify(out.body), {
        status: out.status ?? 200,
        headers: { "Content-Type": "application/json" },
      });
    }),
  );
  return calls;
}
