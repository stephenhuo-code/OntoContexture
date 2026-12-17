// 042 US1：FR-001 无全局顶栏、FR-002 主栏顺序、FR-003 图标条、FR-007 长名称、FR-016 对话位置、
// FR-022 未开放页、会话初始化进行中与失败（Edge Cases）
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "../App";
import { openShell, setWidth, stubIdentity } from "./shell-test-utils";

afterEach(() => {
  vi.unstubAllGlobals();
  setWidth(1280);
});

it("没有全局页头：页面标题由页面自身页头承载", async () => {
  stubIdentity();
  await openShell("/home");
  expect(document.querySelector(".page-header")).toBeNull();
  expect(screen.queryByRole("banner")).not.toBeInTheDocument();
  const main = screen.getByRole("main");
  expect(within(main).getByRole("heading", { level: 1 })).toHaveTextContent(
    "你好，真实工程师",
  );
});

it("主栏自上而下：品牌区、对话位置、一级导航、用户卡片", async () => {
  stubIdentity();
  await openShell("/home");
  const nav = screen.getByRole("navigation", { name: "一级导航" });
  const parts = [
    within(nav).getByText("织境"),
    within(nav).getByRole("region", { name: "织境 Agent 对话（未开放）" }),
    within(nav).getByRole("list", { name: "导航" }),
    within(nav).getByLabelText(/当前账号：/),
  ];
  for (let i = 1; i < parts.length; i++)
    expect(
      parts[i - 1]!.compareDocumentPosition(parts[i]!) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  expect(within(nav).getByRole("button", { name: "收起侧栏" })).toBeVisible();
});

it("对话位置：新对话与最近会话标未开放，点击新对话进入对话尚未开放页", async () => {
  stubIdentity();
  await openShell("/home");
  const slot = screen.getByRole("region", {
    name: "织境 Agent 对话（未开放）",
  });
  expect(within(slot).getByText("最近会话")).toBeVisible();
  expect(
    within(slot).getByText("对话功能开放后在这里显示最近会话"),
  ).toBeVisible();
  const link = within(slot).getByRole("link", { name: /新对话/ });
  expect(link).toHaveTextContent("未开放");
  await userEvent.click(link);
  expect(screen.getByRole("heading", { name: "对话尚未开放" })).toBeVisible();
  expect(screen.queryByText(/00[0-9]|0[1-4][0-9]/)).not.toBeInTheDocument();
});

it("图标条：品牌、对话图标、一级导航图标、个人空间与头像，均有无障碍名称；没有展开按钮", async () => {
  stubIdentity();
  await openShell("/home");
  await userEvent.click(screen.getByRole("button", { name: "收起侧栏" }));
  const rail = screen.getByRole("navigation", { name: "一级导航（已收起）" });
  expect(
    within(rail).queryByRole("button", { name: "展开侧栏" }),
  ).not.toBeInTheDocument();
  expect(
    within(rail).getByRole("link", { name: "新对话（未开放）" }),
  ).toBeVisible();
  for (const label of ["首页", "探索", "连接", "治理", "上下文中心"])
    expect(within(rail).getByRole("link", { name: label })).toBeVisible();
  expect(within(rail).getByRole("link", { name: /个人空间/ })).toBeVisible();
  expect(within(rail).getByLabelText(/当前账号：/)).toBeVisible();
  await userEvent.hover(within(rail).getByRole("link", { name: "连接" }));
  expect(await screen.findByRole("tooltip")).toHaveTextContent("连接");
});

it("长名称单行省略，完整名称可读", async () => {
  const name = "非常长的中文账号名称".repeat(10);
  stubIdentity(name, {
    currentDomain: { fqn: "质量", name: "很长的领域名称".repeat(8) },
  });
  await openShell("/home");
  const card = screen.getByLabelText(/当前账号：/);
  const shown = within(card).getByText(name);
  expect(shown).toHaveClass("ellipsis");
  expect(shown).toHaveAttribute("title", name);
});

it("未开放页：页头为模块名与页面名，状态为“<页面名>尚未开放”，无特性编号", async () => {
  stubIdentity();
  await openShell("/context-center/articles");
  const main = screen.getByRole("main");
  expect(within(main).getByText("上下文中心")).toBeVisible();
  expect(
    within(main).getByRole("heading", { level: 1, name: "文章" }),
  ).toBeVisible();
  expect(
    within(main).getByRole("heading", { name: "文章尚未开放" }),
  ).toBeVisible();
  expect(within(main).getByText(/该功能正在建设中/)).toBeVisible();
  expect(within(main).queryByText(/0[0-9]{2}/)).not.toBeInTheDocument();
  await userEvent.click(within(main).getByRole("button", { name: "返回首页" }));
  expect(
    screen.getByRole("heading", { level: 1, name: "你好，真实工程师" }),
  ).toBeVisible();
});

function renderAt(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
}
const me = {
  tenant_id: "local",
  user_id: "subject-1",
  display_name: "真实工程师",
  roles: ["ai-engineer"],
};

it("会话初始化进行中显示加载状态，不先渲染默认导航", async () => {
  let release: (r: Response) => void = () => {};
  vi.stubGlobal(
    "fetch",
    vi.fn(async (req: Request) =>
      new URL(req.url).pathname === "/bff/v1/shell/session"
        ? new Promise<Response>((resolve) => (release = resolve))
        : new Response(JSON.stringify(me), { status: 200 }),
    ),
  );
  renderAt("/home");
  expect(await screen.findByText("正在加载工作空间")).toBeVisible();
  expect(screen.queryByRole("link", { name: "探索" })).not.toBeInTheDocument();
  release(new Response("{}", { status: 502 }));
});

it("会话初始化失败：整页提示、错误码与 trace_id、重试与退出，不进入外壳", async () => {
  const calls: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (req: Request) => {
      const path = new URL(req.url).pathname;
      calls.push(path);
      if (path === "/bff/v1/shell/session")
        return new Response(
          JSON.stringify({
            code: "upstream.unavailable",
            message: "OpenMetadata 不可用",
            trace_id: "trace-42",
          }),
          { status: 502 },
        );
      return new Response(JSON.stringify(me), { status: 200 });
    }),
  );
  renderAt("/home");
  expect(
    await screen.findByRole("heading", { name: "暂时无法加载工作空间" }),
  ).toBeVisible();
  expect(screen.getByText(/upstream\.unavailable/)).toBeVisible();
  expect(screen.getByText(/trace-42/)).toBeVisible();
  expect(screen.getByRole("button", { name: "退出" })).toBeEnabled();
  expect(screen.queryByRole("link", { name: "探索" })).not.toBeInTheDocument();
  expect(screen.queryByText(/示例/)).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "重试" }));
  expect(
    calls.filter((p) => p === "/bff/v1/shell/session").length,
  ).toBeGreaterThanOrEqual(2);
});
