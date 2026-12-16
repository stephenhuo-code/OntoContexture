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
      // 042：外壳会话初始化；其余（/bff/v1/me）返回身份
      const body =
        path === "/bff/v1/shell/session"
          ? shellSession(session, name)
          : {
              tenant_id: "local",
              user_id: "subject-1",
              display_name: name,
              roles: ["ai-engineer"],
            };
      return new Response(JSON.stringify(body), {
        status: 200,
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
