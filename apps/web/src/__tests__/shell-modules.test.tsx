// 042 US5：治理与上下文中心骨架、区块与模块接入点（FR-017–FR-025）
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import {
  registerModuleBlocks,
  registerSubPage,
  type BlockLink,
} from "../shell";
import { openShell, setWidth, stubShellApi } from "./shell-test-utils";

const cleanups: (() => void)[] = [];
afterEach(() => {
  while (cleanups.length) cleanups.pop()!();
  vi.unstubAllGlobals();
  setWidth(1280);
});

const subNav = (label: string) =>
  screen.getByRole("navigation", { name: `${label}导航` });
const subLabels = (nav: HTMLElement) =>
  within(within(nav).getAllByRole("list")[0])
    .getAllByRole("link")
    .map((a) => a.querySelector(".ellipsis")?.textContent);

const links = (prefix: string, n: number): BlockLink[] =>
  Array.from({ length: n }, (_, i) => ({
    id: `${prefix}-${i + 1}`,
    label: `${prefix}${i + 1}`,
    to: `/context-center/articles?item=${prefix}-${i + 1}`,
  }));

it("治理二级面板依次为术语库、本体浏览器、分类、指标、工作流，没有动态区块", async () => {
  stubShellApi();
  await openShell("/governance/glossary");
  const nav = subNav("治理");
  expect(subLabels(nav)).toEqual([
    "术语库",
    "本体浏览器",
    "分类",
    "指标",
    "工作流",
  ]);
  expect(within(nav).queryByText("快捷操作")).not.toBeInTheDocument();
  expect(within(nav).queryByText("收藏")).not.toBeInTheDocument();
});

it("上下文中心二级项与快捷操作、最近查看、收藏区块；未接入不取数、不显示快速链接组", async () => {
  const calls = stubShellApi();
  await openShell("/context-center/overview");
  const nav = subNav("上下文中心");
  expect(subLabels(nav)).toEqual([
    "概览",
    "AI Context",
    "文章",
    "文件",
    "记忆",
    "归档",
  ]);
  const headings = within(nav)
    .getAllByRole("heading", { level: 3 })
    .map((h) => h.textContent);
  expect(headings).toEqual(["快捷操作", "最近查看", "收藏"]);
  const actions = within(
    within(nav).getByRole("group", { name: "快捷操作" }),
  ).getAllByRole("button");
  expect(actions.map((b) => b.textContent)).toEqual([
    "上传文件未开放",
    "新建文章未开放",
    "添加快速链接未开放",
  ]);
  await userEvent.click(actions[0]);
  expect(await screen.findByText("上传文件尚未开放")).toBeVisible();
  for (const name of ["最近查看", "收藏"])
    expect(within(nav).getByRole("group", { name })).toHaveTextContent(
      "尚未开放",
    );
  // 计数徽标位置预留但 042 不取数
  expect(within(nav).queryByTestId("sub-count")).toBeNull();
  expect(calls.map((c) => c.path)).toEqual([
    "/bff/v1/me",
    "/bff/v1/shell/session",
    "/bff/v1/shell/task-count",
  ]);
});

it("未开放项标“未开放”、次要色，可点击进入未开放页", async () => {
  stubShellApi();
  await openShell("/context-center/overview");
  const item = within(subNav("上下文中心")).getByRole("link", {
    name: /文章/,
  });
  expect(item).toHaveTextContent("未开放");
  expect(item).toHaveClass("is-not-open");
  await userEvent.click(item);
  expect(
    await screen.findByRole("heading", { level: 2, name: "文章尚未开放" }),
  ).toBeVisible();
  expect(item).toHaveAttribute("aria-current", "page");
});

it("二级图标条只显示顶部展开按钮、有图标的静态项与当前项指示", async () => {
  stubShellApi();
  setWidth(800);
  await openShell("/context-center/articles");
  const rail = screen.getByRole("navigation", {
    name: "上下文中心导航（已收起）",
  });
  expect(
    within(rail)
      .getAllByRole("button")
      .map((b) => b.getAttribute("aria-label")),
  ).toEqual(["展开上下文中心导航"]);
  expect(within(rail).getAllByRole("link")).toHaveLength(6);
  expect(within(rail).getByRole("link", { name: "文章" })).toHaveAttribute(
    "aria-current",
    "page",
  );
  expect(within(rail).queryByText("快捷操作")).not.toBeInTheDocument();
});

it("接入后：同一路径显示真实页面、计数徽标、区块默认 4 项且展开互不影响；撤回后恢复未开放且不再取数", async () => {
  stubShellApi();
  const count = vi.fn(async () => 12);
  const failing = vi.fn(async () => {
    throw new Error("count failed");
  });
  cleanups.push(
    registerSubPage("context-center", "articles", {
      element: <h1>文章列表</h1>,
      count,
    }),
    registerSubPage("context-center", "documents", {
      element: <h1>文件列表</h1>,
      count: failing,
    }),
  );
  const undoBlocks = registerModuleBlocks("context-center", {
    recent: async () => links("最近", 5),
    favorites: async () => links("收藏", 2),
    linkGroups: async () => [
      { tag: "生产", links: links("生产", 6) },
      { tag: "空组", links: [] },
    ],
  });
  const view = await openShell("/context-center/articles");
  expect(
    await screen.findByRole("heading", { level: 1, name: "文章列表" }),
  ).toBeVisible();
  const nav = subNav("上下文中心");
  const articles = within(nav).getByRole("link", { name: /文章/ });
  expect(articles).not.toHaveTextContent("未开放");
  expect(articles).not.toHaveClass("is-not-open");
  await waitFor(() =>
    expect(within(articles).getByTestId("sub-count")).toHaveTextContent("12"),
  );
  await waitFor(() => expect(failing).toHaveBeenCalled());
  const documents = within(nav).getByRole("link", { name: /文件/ });
  expect(within(documents).queryByTestId("sub-count")).toBeNull();

  const recent = within(nav).getByRole("group", { name: "最近查看" });
  await waitFor(() =>
    expect(within(recent).getAllByRole("link")).toHaveLength(4),
  );
  const group = within(nav).getByRole("group", { name: "生产" });
  expect(within(group).getAllByRole("link")).toHaveLength(4);
  expect(
    within(nav).queryByRole("group", { name: "空组" }),
  ).not.toBeInTheDocument();
  const favorites = within(nav).getByRole("group", { name: "收藏" });
  expect(within(favorites).getAllByRole("link")).toHaveLength(2);
  expect(
    within(favorites).queryByRole("button", { name: "查看更多" }),
  ).not.toBeInTheDocument();
  await userEvent.click(
    within(recent).getByRole("button", { name: "查看更多" }),
  );
  expect(within(recent).getAllByRole("link")).toHaveLength(5);
  expect(within(recent).getByRole("button", { name: "收起" })).toBeVisible();
  expect(within(group).getAllByRole("link")).toHaveLength(4);

  // 撤回开放
  view.unmount();
  undoBlocks();
  while (cleanups.length) cleanups.pop()!();
  count.mockClear();
  await openShell("/context-center/articles");
  expect(
    await screen.findByRole("heading", { level: 2, name: "文章尚未开放" }),
  ).toBeVisible();
  const again = subNav("上下文中心");
  expect(within(again).getByRole("link", { name: /文章/ })).toHaveTextContent(
    "未开放",
  );
  expect(
    within(again).queryByRole("group", { name: "生产" }),
  ).not.toBeInTheDocument();
  expect(count).not.toHaveBeenCalled();
});

it("切出模块后不显示上下文中心的区块", async () => {
  stubShellApi();
  cleanups.push(
    registerModuleBlocks("context-center", {
      recent: async () => links("最近", 2),
    }),
  );
  await openShell("/context-center/overview");
  await waitFor(() =>
    expect(
      within(
        within(subNav("上下文中心")).getByRole("group", { name: "最近查看" }),
      ).getAllByRole("link"),
    ).toHaveLength(2),
  );
  await userEvent.click(screen.getByRole("link", { name: "治理" }));
  expect(screen.queryByText("最近1")).not.toBeInTheDocument();
});
