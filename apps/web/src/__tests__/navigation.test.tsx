// 004/006 导航回归，按 042 新外壳改写（T022）：原有深链、标题与选中态在新侧栏中保持
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { openShell, stubIdentity } from "./shell-test-utils";

afterEach(() => vi.unstubAllGlobals());

const primary = () =>
  screen.queryByRole("navigation", { name: "一级导航" }) ??
  screen.getByRole("navigation", { name: "一级导航（已收起）" });

it("身份重新核验期间保留外壳与本次手动折叠状态，不重新初始化外壳", async () => {
  const paths = stubIdentity();
  await openShell();
  await userEvent.click(screen.getByRole("button", { name: "收起侧栏" }));
  let release: (response: Response) => void = () => {};
  vi.mocked(fetch).mockImplementationOnce(
    () =>
      new Promise<Response>((resolve) => {
        release = resolve;
      }),
  );
  fireEvent.focus(window);
  await screen.findByText("正在确认身份");
  release(
    new Response(
      JSON.stringify({
        tenant_id: "local",
        user_id: "subject-1",
        display_name: "真实工程师",
        roles: ["ai-engineer"],
      }),
      { status: 200 },
    ),
  );
  await waitFor(() =>
    expect(
      screen.getByRole("navigation", { name: "一级导航（已收起）" }),
    ).toBeVisible(),
  );
  expect(paths.filter((p) => p === "/bff/v1/shell/session")).toHaveLength(1);
});

it("品牌区为织境标识并回到首页，设备、组件示例与旧入口不在导航中", async () => {
  stubIdentity();
  await openShell();
  const brand = screen.getByRole("link", { name: "织境" });
  expect(brand).toHaveAttribute("href", "/home");
  expect(brand.querySelector("svg")?.getAttribute("data-icon")).toBe("brand");
  expect(
    within(primary()).queryByRole("link", {
      name: /设备|组件示例|数据资产|Agent 工作台|审批中心/,
    }),
  ).not.toBeInTheDocument();
});

it.each([
  ["/home", "你好，真实工程师", "home"],
  ["/home/", "你好，真实工程师", "home"],
  ["/assets", "数据资产", "explore"],
  ["/assets/", "数据资产", "explore"],
  ["/assets/sources", "数据资产", "connections"],
  ["/agents", "对话尚未开放", null],
  ["/agents/new", "对话尚未开放", null],
])("004/006 深链 %s 的标题与侧栏选中一致", async (path, title, module) => {
  stubIdentity();
  await openShell(path);
  expect(screen.getByRole("heading", { name: title })).toBeVisible();
  const current = within(primary())
    .getAllByRole("link")
    .filter((a) => a.getAttribute("aria-current") === "page");
  expect(current.map((a) => a.getAttribute("data-module"))).toEqual(
    module ? [module] : [],
  );
});

it("/approvals 进入个人空间的待办，个人空间按钮选中", async () => {
  stubIdentity();
  await openShell("/approvals");
  // 重定向在首次渲染后生效
  await waitFor(() =>
    expect(
      within(primary()).getByRole("link", { name: /个人空间/ }),
    ).toHaveAttribute("aria-current", "page"),
  );
});

it("一级导航每个入口带对应图标", async () => {
  stubIdentity();
  await openShell("/home");
  const list = within(primary()).getByRole("list", { name: "导航" });
  expect(
    within(list)
      .getAllByRole("link")
      .map((a) => a.querySelector("svg")?.getAttribute("data-icon")),
  ).toEqual(["home", "explore", "connections", "govern", "context-center"]);
});

// 006 D2 / 042 FR-004：浏览树作为探索页自身左侧栏，拖宽行为不变（负责人 2026-11-08 反馈）
it("探索页左侧栏可拖动调整宽度：分隔条可用键盘调整，宽度有上下限", async () => {
  localStorage.removeItem("ctx.secondaryWidth");
  stubIdentity();
  await openShell("/assets");
  const rail = document.getElementById("assets-rail")!;
  expect(rail).toBeVisible();
  expect(screen.getByRole("main")).toContainElement(rail);
  const handle = screen.getByRole("separator", { name: "调整浏览栏宽度" });
  expect(handle).toHaveAttribute("aria-orientation", "vertical");
  const start = Number(handle.getAttribute("aria-valuenow"));
  handle.focus();
  fireEvent.keyDown(handle, { key: "ArrowRight" });
  expect(Number(handle.getAttribute("aria-valuenow"))).toBe(start + 16);
  expect(rail.style.width).toBe(`${start + 16}px`);
  for (let i = 0; i < 60; i++) fireEvent.keyDown(handle, { key: "ArrowRight" });
  expect(handle).toHaveAttribute(
    "aria-valuenow",
    handle.getAttribute("aria-valuemax"),
  );
  fireEvent.keyDown(handle, { key: "Home" });
  expect(handle).toHaveAttribute(
    "aria-valuenow",
    handle.getAttribute("aria-valuemin"),
  );
});
