// 042 US1：FR-011 路由与侧栏选中、FR-012 历史、FR-013 不重复初始化、FR-014 404、FR-021 未开放项
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useLocation, useNavigate } from "react-router";
import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "../App";
import { openShell, setWidth, stubIdentity } from "./shell-test-utils";

afterEach(() => {
  vi.unstubAllGlobals();
  setWidth(1280);
});

const MODULE_LABELS = ["首页", "探索", "连接", "治理", "上下文中心"];

/** 当前选中的一级项（展开或图标条两种形态都查） */
function selectedModule() {
  const nav =
    screen.queryByRole("navigation", { name: "一级导航" }) ??
    screen.getByRole("navigation", { name: "一级导航（已收起）" });
  const current = within(nav)
    .queryAllByRole("link")
    .filter((a) => a.getAttribute("aria-current") === "page");
  expect(current.length).toBeLessThanOrEqual(1);
  return current[0]?.getAttribute("data-module") ?? null;
}
function selectedSub(moduleLabel: string) {
  const nav =
    screen.queryByRole("navigation", { name: `${moduleLabel}导航` }) ??
    screen.queryByRole("navigation", { name: `${moduleLabel}导航（已收起）` });
  if (!nav) return null;
  return (
    within(nav)
      .queryAllByRole("link")
      .find((a) => a.getAttribute("aria-current") === "page")
      ?.getAttribute("data-sub") ?? null
  );
}

function Back() {
  const navigate = useNavigate();
  return <button onClick={() => navigate(-1)}>测试后退</button>;
}
function Where() {
  const loc = useLocation();
  return (
    <output aria-label="当前地址">{`${loc.pathname}${loc.search}`}</output>
  );
}
async function openAt(path: string, entries: string[] = [path]) {
  render(
    <MemoryRouter initialEntries={entries} initialIndex={entries.length - 1}>
      <App />
      <Where />
      <Back />
    </MemoryRouter>,
  );
  await screen.findByLabelText(/当前账号：/);
}

it("一级模块依次为首页、探索、连接、治理、上下文中心，无数据资产与 Agent 工作台", async () => {
  stubIdentity();
  await openShell("/home");
  const nav = screen.getByRole("navigation", { name: "一级导航" });
  const list = within(nav).getByRole("list", { name: "导航" });
  expect(
    within(list)
      .getAllByRole("link")
      .map((a) => a.textContent),
  ).toEqual(MODULE_LABELS);
  expect(
    within(nav).queryByRole("link", { name: /数据资产|Agent 工作台|审批/ }),
  ).not.toBeInTheDocument();
});

it.each([
  ["/home", "home", null],
  ["/assets", "explore", null],
  ["/assets/", "explore", null],
  ["/assets?q=设备", "explore", null],
  ["/assets/table/svc.db.sch.t", "explore", null],
  ["/assets/glossaryTerm/g.t", "explore", null],
  ["/assets/sources", "connections", null],
  ["/assets/sources/mock-mes", "connections", null],
  ["/assets/sources/mock-mes?tab=tasks", "connections", null],
  ["/governance/glossary", "govern", "glossary"],
  ["/governance/ontology", "govern", "ontology-explorer"],
  ["/governance/classifications", "govern", "tags"],
  ["/governance/metrics", "govern", "metrics"],
  ["/governance/workflows", "govern", "workflows"],
  ["/governance/glossary/some/detail", "govern", "glossary"],
  ["/context-center/overview", "context-center", "dashboard"],
  ["/context-center/ai-context", "context-center", "ai-context"],
  ["/context-center/articles", "context-center", "articles"],
  ["/context-center/files?x=1", "context-center", "documents"],
  ["/context-center/memories", "context-center", "memories"],
  ["/context-center/archive", "context-center", "archive"],
  ["/inbox", null, null],
  ["/inbox/tasks?taskId=t1", null, null],
  ["/agents", null, null],
  ["/agents/new", null, null],
])("深链 %s 选中 %s / %s", async (path, module, sub) => {
  stubIdentity();
  await openAt(path);
  expect(screen.getByLabelText("当前地址")).toHaveTextContent(path);
  expect(selectedModule()).toBe(module);
  if (module === "govern") expect(selectedSub("治理")).toBe(sub);
  if (module === "context-center") expect(selectedSub("上下文中心")).toBe(sub);
});

it.each([
  ["/", "/home"],
  ["/governance", "/governance/glossary"],
  ["/context-center", "/context-center/overview"],
  ["/approvals", "/inbox/tasks"],
  ["/sources/mock-mes", "/assets/sources/mock-mes"],
])("%s 替换式重定向到 %s，不增加历史记录", async (from, to) => {
  stubIdentity();
  await openAt(from, ["/home", from]);
  await waitFor(() =>
    expect(screen.getByLabelText("当前地址")).toHaveTextContent(to),
  );
  // 重定向替换了原地址：后退直接回到 /home，而不是再次经过重定向
  await userEvent.click(screen.getByRole("button", { name: "测试后退" }));
  expect(screen.getByLabelText("当前地址")).toHaveTextContent(/^\/home$/);
});

it("点击一级项进入默认入口，前进后退恢复页面与选中态", async () => {
  stubIdentity();
  await openShell("/home", true);
  const go = async (label: string) =>
    userEvent.click(
      within(
        screen.queryByRole("navigation", { name: "一级导航" }) ??
          screen.getByRole("navigation", { name: "一级导航（已收起）" }),
      ).getByRole("link", { name: label }),
    );
  await go("连接");
  expect(selectedModule()).toBe("connections");
  await go("治理");
  expect(selectedModule()).toBe("govern");
  expect(selectedSub("治理")).toBe("glossary");
  await userEvent.click(
    within(screen.getByRole("navigation", { name: "治理导航" })).getByRole(
      "link",
      { name: /指标/ },
    ),
  );
  expect(selectedSub("治理")).toBe("metrics");
  await userEvent.click(screen.getByRole("button", { name: "测试后退" }));
  expect(selectedSub("治理")).toBe("glossary");
  await userEvent.click(screen.getByRole("button", { name: "测试后退" }));
  expect(selectedModule()).toBe("connections");
  await userEvent.click(screen.getByRole("button", { name: "测试前进" }));
  expect(selectedModule()).toBe("govern");
});

it("模块与二级项切换不重新请求会话初始化，进入工作空间只请求 1 次", async () => {
  const paths = stubIdentity();
  await openShell("/home");
  for (const label of ["探索", "连接", "治理", "上下文中心", "首页"])
    await userEvent.click(
      within(
        screen.queryByRole("navigation", { name: "一级导航" }) ??
          screen.getByRole("navigation", { name: "一级导航（已收起）" }),
      ).getByRole("link", { name: label }),
    );
  expect(paths.filter((p) => p === "/bff/v1/shell/session")).toHaveLength(1);
});

it.each(["/unknown/path", "/governance/unknown", "/objects/a/b"])(
  "不存在地址 %s 在外壳内显示页面不存在，可返回首页或去探索",
  async (path) => {
    stubIdentity();
    await openAt(path);
    expect(
      screen.getByRole("heading", { name: "页面不存在", level: 1 }),
    ).toBeVisible();
    expect(screen.getByLabelText(/当前账号：/)).toBeVisible();
    await userEvent.click(screen.getByRole("button", { name: "去探索" }));
    expect(screen.getByLabelText("当前地址")).toHaveTextContent("/assets");
  },
);

it("404 的“返回首页”回到首页", async () => {
  stubIdentity();
  await openAt("/nope");
  await userEvent.click(screen.getByRole("button", { name: "返回首页" }));
  expect(screen.getByLabelText("当前地址")).toHaveTextContent("/home");
});

it("被定制隐藏的模块深链仍可打开，侧栏无一级项选中", async () => {
  stubIdentity("真实工程师", {
    navigation: {
      source: "persona",
      items: [
        { type: "module", id: "home" },
        { type: "module", id: "explore" },
      ],
    },
  });
  await openAt("/assets/sources");
  expect(screen.queryByRole("link", { name: "连接" })).not.toBeInTheDocument();
  expect(selectedModule()).toBeNull();
});

it("未开放的二级项标“未开放”、为次要样式且可点击进入未开放页", async () => {
  stubIdentity();
  await openAt("/governance/glossary");
  const nav = screen.getByRole("navigation", { name: "治理导航" });
  const metrics = within(nav).getByRole("link", { name: /指标/ });
  expect(metrics).toHaveTextContent("未开放");
  expect(metrics).toHaveClass("is-not-open");
  await userEvent.click(metrics);
  expect(screen.getByRole("heading", { name: "指标尚未开放" })).toBeVisible();
});
