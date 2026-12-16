import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import {
  TABLE_FQN,
  hit,
  openAssets,
  page,
  stubAssets,
  summary,
} from "./assets-fixtures";

afterEach(() => vi.unstubAllGlobals());

type Call = { method: string; path: string; body?: unknown };

function setup() {
  return stubAssets([
    { method: "POST", path: "/bff/v1/assets/browse", body: { nodes: [] } },
    { method: "POST", path: "/bff/v1/assets/search", body: page([hit()]) },
    {
      method: "POST",
      path: "/bff/v1/assets/type-counts",
      body: {
        counts: [{ entityType: "table", count: 1 }],
        topHitType: "table",
        defaultType: "table",
      },
    },
    {
      method: "POST",
      path: "/bff/v1/assets/facets",
      body: { dimension: "tier", supportsNone: true, options: [] },
    },
    { path: /\/bff\/v1\/assets\/suggestions/, body: { groups: [] } },
    { path: /\/bff\/v1\/assets\/summary\//, body: summary },
    {
      path: /\/bff\/v1\/catalog\//,
      status: 404,
      body: {
        code: "catalog.not_found",
        message: "目录中不存在",
        trace_id: "",
      },
    },
    {
      path: "/bff/v1/governance/options",
      body: {
        users: [],
        teams: [],
        domains: [],
        dataProducts: [],
        classifications: [],
        glossaryTerms: [],
      },
    },
  ]);
}

it("页头「数据源管理」进入 /assets/sources，「添加数据源」打开接入向导（US3 场景 1）", async () => {
  setup();
  openAssets();
  await userEvent.click(
    await screen.findByRole("link", { name: "数据源管理" }),
  );
  expect(screen.getByLabelText("当前地址")).toHaveTextContent(
    /^\/assets\/sources$/,
  );
  expect(
    await screen.findByText("数据源管理", {
      selector: ".asset-breadcrumb strong",
    }),
  ).toBeVisible();
  await userEvent.click(screen.getByRole("link", { name: "数据资产" }));
  await userEvent.click(
    await screen.findByRole("link", { name: "添加数据源" }),
  );
  expect(
    await screen.findByRole("dialog", { name: "添加数据源" }),
  ).toBeVisible();
});

it("进入表详情后从面包屑返回，关键词、筛选与页码保持不变（US3 场景 2、FR-015）", async () => {
  const calls: Call[] = setup();
  openAssets();
  await userEvent.type(
    await screen.findByRole("searchbox", { name: "搜索数据资产" }),
    "工单{Enter}",
  );
  const list = await screen.findByRole("list", { name: "搜索结果" });
  await userEvent.click(within(list).getByRole("link", { name: "生产工单" }));
  expect(screen.getByLabelText("当前地址")).toHaveTextContent(
    `/assets/table/${TABLE_FQN}`,
  );
  const crumb = document.querySelector(".asset-breadcrumb")!;
  expect(crumb).toHaveTextContent("数据资产/devtest-mes/work_order");
  await userEvent.click(
    within(crumb as HTMLElement).getByRole("link", { name: "数据资产" }),
  );
  expect(screen.getByRole("searchbox", { name: "搜索数据资产" })).toHaveValue(
    "工单",
  );
  await waitFor(() => {
    const last = calls.filter((c) => c.path === "/bff/v1/assets/search").at(-1)
      ?.body as { keyword: string };
    expect(last.keyword).toBe("工单");
  });
});

// 042 FR-004：搜索框与面包屑在探索页自身页头；浏览树为探索页左侧栏，连接页不显示；窄屏“目录”抽屉不变
it("探索页自身页头承载面包屑与搜索框，浏览树在探索页左侧", async () => {
  setup();
  openAssets();
  // 先等外壳出现（身份核验期间的登录页也有 main）
  const search = await screen.findByRole("searchbox", {
    name: "搜索数据资产",
  });
  const main = screen.getByRole("main");
  expect(main).toContainElement(search);
  const header = search.closest("header")!;
  expect(header).toHaveClass("explore-header");
  expect(within(header).getByRole("heading", { level: 1 })).toHaveTextContent(
    "数据资产",
  );
  expect(document.getElementById("assets-rail")).not.toBeNull();
  expect(within(main).getByRole("button", { name: "目录" })).toBeVisible();
});

it.each(["/assets/sources", "/assets/sources/mock-mes"])(
  "%s 不显示浏览树与“目录”抽屉入口，页头仍有面包屑",
  async (path) => {
    setup();
    openAssets(path);
    expect(
      await screen.findByText("数据源管理", {
        selector: ".asset-breadcrumb strong",
      }),
    ).toBeVisible();
    expect(document.getElementById("assets-rail")).toBeNull();
    expect(
      screen.queryByRole("button", { name: "目录" }),
    ).not.toBeInTheDocument();
  },
);

it("资产详情保留探索页左侧栏与页头搜索框", async () => {
  setup();
  openAssets(`/assets/table/${TABLE_FQN}`);
  expect(
    await screen.findByRole("searchbox", { name: "搜索数据资产" }),
  ).toBeVisible();
  expect(document.getElementById("assets-rail")).not.toBeNull();
});
