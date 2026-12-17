// 042 US1：FR-015 主栏与二级栏联动（2026-12-17 修订：图标条没有展开按钮，点击一级模块展开）、FR-003 手动操作只在内存
import { act, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { openShell, setWidth, stubIdentity } from "./shell-test-utils";

beforeEach(() => {
  setWidth(1280);
  localStorage.clear();
});
afterEach(() => {
  vi.unstubAllGlobals();
  setWidth(1280);
});

type Panel = "expanded" | "rail" | "absent";
function main(): Panel {
  if (screen.queryByRole("navigation", { name: "一级导航" })) return "expanded";
  if (screen.queryByRole("navigation", { name: "一级导航（已收起）" }))
    return "rail";
  return "absent";
}
function sub(label = "治理"): Panel {
  if (screen.queryByRole("navigation", { name: `${label}导航` }))
    return "expanded";
  if (screen.queryByRole("navigation", { name: `${label}导航（已收起）` }))
    return "rail";
  return "absent";
}
const expandedCount = () =>
  [main(), sub("治理"), sub("上下文中心")].filter((p) => p === "expanded")
    .length;

async function clickModule(label: string) {
  const nav =
    screen.queryByRole("navigation", { name: "一级导航" }) ??
    screen.getByRole("navigation", { name: "一级导航（已收起）" });
  await userEvent.click(within(nav).getByRole("link", { name: label }));
}
/** 主栏图标条没有展开按钮（二级图标条顶部有，FR-015 2026-12-17 再次修订） */
const noExpandButtons = () =>
  expect(
    screen.queryByRole("button", { name: "展开侧栏" }),
  ).not.toBeInTheDocument();

it("普通宽度无二级导航：主栏展开、无二级栏", async () => {
  stubIdentity();
  await openShell("/home");
  expect(main()).toBe("expanded");
  expect(sub()).toBe("absent");
});

it("普通宽度进入治理：主栏图标条、二级栏展开", async () => {
  stubIdentity();
  await openShell("/governance/glossary");
  expect(main()).toBe("rail");
  expect(sub()).toBe("expanded");
});

it.each([
  ["/home", "rail", "absent"],
  ["/governance/glossary", "rail", "rail"],
  ["/context-center/overview", "rail", "rail"],
])("窄屏 %s：主栏 %s，二级 %s", async (path, m, s) => {
  setWidth(800);
  stubIdentity();
  await openShell(path);
  expect(main()).toBe(m);
  const label = path.startsWith("/context") ? "上下文中心" : "治理";
  expect(sub(label)).toBe(s);
});

it("主栏图标条没有展开按钮；二级栏收起后点主栏“治理”重新展开，主栏不展开", async () => {
  stubIdentity();
  await openShell("/governance/metrics", true);
  await userEvent.click(screen.getByRole("button", { name: "收起治理导航" }));
  expect(main()).toBe("rail");
  expect(sub()).toBe("rail");
  noExpandButtons();
  await clickModule("治理");
  expect(main()).toBe("rail");
  expect(sub()).toBe("expanded");
  expect(
    within(screen.getByRole("navigation", { name: "治理导航" })).getByRole(
      "link",
      { name: /术语库/ },
    ),
  ).toHaveAttribute("aria-current", "page");
  expect(expandedCount()).toBe(1);
});

it("二级图标条最上方的展开按钮：二级栏展开、主栏保持图标条", async () => {
  stubIdentity();
  await openShell("/governance/metrics");
  await userEvent.click(screen.getByRole("button", { name: "收起治理导航" }));
  const rail = screen.getByRole("navigation", { name: "治理导航（已收起）" });
  const expand = within(rail).getByRole("button", { name: "展开治理导航" });
  expect(rail.querySelector("button, a")).toBe(expand);
  await userEvent.click(expand);
  expect(main()).toBe("rail");
  expect(sub()).toBe("expanded");
  expect(
    within(screen.getByRole("navigation", { name: "治理导航" })).getByRole(
      "link",
      { name: /指标/ },
    ),
  ).toHaveAttribute("aria-current", "page");
});

it("在无二级导航的模块收起主栏后，点击任一无二级导航的模块（含当前模块）展开主栏并进入", async () => {
  stubIdentity();
  await openShell("/home", true);
  await userEvent.click(screen.getByRole("button", { name: "收起侧栏" }));
  noExpandButtons();
  await clickModule("首页");
  expect(main()).toBe("expanded");
  await userEvent.click(screen.getByRole("button", { name: "收起侧栏" }));
  await clickModule("连接");
  expect(main()).toBe("expanded");
  expect(sub()).toBe("absent");
  expect(
    within(screen.getByRole("navigation", { name: "一级导航" })).getByRole(
      "link",
      { name: "连接" },
    ),
  ).toHaveAttribute("aria-current", "page");
});

it("从治理的图标条点击无二级导航的模块：主栏展开、二级栏消失", async () => {
  stubIdentity();
  await openShell("/governance/glossary", true);
  await clickModule("探索");
  expect(main()).toBe("expanded");
  expect(sub()).toBe("absent");
});

it("点击二级图标条中的项只进入页面，二级栏保持图标条", async () => {
  stubIdentity();
  await openShell("/governance/glossary", true);
  await userEvent.click(screen.getByRole("button", { name: "收起治理导航" }));
  const rail = screen.getByRole("navigation", { name: "治理导航（已收起）" });
  await userEvent.click(within(rail).getByRole("link", { name: "分类" }));
  expect(sub()).toBe("rail");
  expect(main()).toBe("rail");
  expect(
    within(
      screen.getByRole("navigation", { name: "治理导航（已收起）" }),
    ).getByRole("link", { name: "分类" }),
  ).toHaveAttribute("aria-current", "page");
});

it("窄屏点击无二级导航的模块只进入页面，主栏保持图标条；点击治理展开二级栏", async () => {
  setWidth(800);
  stubIdentity();
  await openShell("/home", true);
  noExpandButtons();
  await clickModule("首页");
  expect(main()).toBe("rail");
  await clickModule("探索");
  expect(main()).toBe("rail");
  await clickModule("治理");
  expect(main()).toBe("rail");
  expect(sub()).toBe("expanded");
});

it("手动收起当前展开栏后两者都为图标条", async () => {
  stubIdentity();
  await openShell("/governance/glossary");
  await userEvent.click(screen.getByRole("button", { name: "收起治理导航" }));
  expect(main()).toBe("rail");
  expect(sub()).toBe("rail");
});

it("同模块切换子页与点击二级图标保持当前布局", async () => {
  stubIdentity();
  await openShell("/governance/glossary");
  await userEvent.click(screen.getByRole("button", { name: "收起治理导航" }));
  const rail = screen.getByRole("navigation", { name: "治理导航（已收起）" });
  await userEvent.click(within(rail).getByRole("link", { name: "指标" }));
  expect(main()).toBe("rail");
  expect(sub()).toBe("rail");
  expect(
    within(
      screen.getByRole("navigation", { name: "治理导航（已收起）" }),
    ).getByRole("link", { name: "指标" }),
  ).toHaveAttribute("aria-current", "page");
});

it("跨模块与后退跨模块重新初始化", async () => {
  stubIdentity();
  await openShell("/governance/glossary", true);
  await userEvent.click(screen.getByRole("button", { name: "收起治理导航" }));
  await clickModule("上下文中心");
  expect(main()).toBe("rail");
  expect(sub("上下文中心")).toBe("expanded");
  await userEvent.click(screen.getByRole("button", { name: "测试后退" }));
  expect(main()).toBe("rail");
  expect(sub()).toBe("expanded");
  await clickModule("首页");
  expect(main()).toBe("expanded");
  expect(sub()).toBe("absent");
});

it("跨越窄屏分界重新初始化且保留路由与选中项", async () => {
  stubIdentity();
  await openShell("/governance/metrics");
  await userEvent.click(screen.getByRole("button", { name: "收起治理导航" }));
  act(() => setWidth(800));
  expect(main()).toBe("rail");
  expect(sub()).toBe("rail");
  expect(
    within(
      screen.getByRole("navigation", { name: "治理导航（已收起）" }),
    ).getByRole("link", { name: "指标" }),
  ).toHaveAttribute("aria-current", "page");
  act(() => setWidth(1280));
  expect(main()).toBe("rail");
  expect(sub()).toBe("expanded");
});

it("重新挂载（刷新）按初始规则；手动操作不写本地存储", async () => {
  stubIdentity();
  const setItem = vi.spyOn(Storage.prototype, "setItem");
  const view = await openShell("/home");
  await userEvent.click(screen.getByRole("button", { name: "收起侧栏" }));
  view.unmount();
  await openShell("/home");
  expect(main()).toBe("expanded");
  expect(setItem.mock.calls).toEqual([]);
  setItem.mockRestore();
});

it("图标条中二级项有无障碍名称与悬停提示，未开放项提示含“未开放”", async () => {
  stubIdentity();
  await openShell("/governance/glossary");
  await userEvent.click(screen.getByRole("button", { name: "收起治理导航" }));
  const rail = screen.getByRole("navigation", { name: "治理导航（已收起）" });
  const links = within(rail).getAllByRole("link");
  expect(links.map((a) => a.getAttribute("aria-label"))).toEqual([
    "术语库",
    "本体浏览器",
    "分类",
    "指标",
    "工作流",
  ]);
  await userEvent.hover(links[3]!);
  expect(await screen.findByRole("tooltip")).toHaveTextContent(
    "指标（未开放）",
  );
});
