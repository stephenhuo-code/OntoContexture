// 042 US3：设置 → Persona 导航编辑器（FR-043–FR-045，D7 乙）
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import type { NavigationItem, ShellNavigation } from "@contexture/ts-api";
import { DEFAULT_NAV, MODULE_IDS, QE, SQE } from "./shell-fixtures";
import { openShell, stubShellApi } from "./shell-test-utils";

afterEach(() => {
  vi.unstubAllGlobals();
  window.history.replaceState(null, "", "/");
});

const admin = {
  isAdmin: true,
  personas: [QE, SQE],
  currentPersona: { state: "selected" as const, persona: QE },
};

type Handlers = Parameters<typeof stubShellApi>[1];
/** 管理员：编辑器的 Persona 列表来自 OM 中的全部 Persona（与本人是否持有无关） */
function stubAdmin(
  session: Parameters<typeof stubShellApi>[0],
  handlers: Handlers = {},
  all = [QE, SQE],
) {
  return stubShellApi(session, {
    "GET /bff/v1/shell/personas": () => ({ body: { personas: all } }),
    ...handlers,
  });
}

const raw = (
  id: string,
  isHidden = false,
  children?: NavigationItem[],
): NavigationItem => ({
  id,
  pageId: id,
  title: id,
  isHidden,
  ...(children ? { children } : {}),
});

const customized: ShellNavigation = {
  source: "persona",
  items: [
    { type: "module", id: "explore" },
    { type: "module", id: "home" },
    { type: "more", children: ["govern"] },
    { type: "module", id: "connections" },
    { type: "module", id: "context-center" },
  ],
  raw: [
    raw("explore"),
    raw("home"),
    raw("om-only"),
    raw("more", false, [raw("govern")]),
    raw("connections"),
    raw("context-center"),
  ],
};

async function openEditor() {
  await userEvent.click(screen.getByLabelText(/当前账号：/));
  await userEvent.click(screen.getByRole("menuitem", { name: "设置" }));
  return screen.findByRole("dialog", { name: "设置" });
}

const list = (dialog: HTMLElement, name: string) =>
  within(dialog).getByRole("list", { name });

const rows = (dialog: HTMLElement, name: string) =>
  within(list(dialog, name))
    .queryAllByRole("listitem")
    .map((li) => li.getAttribute("data-item"));

it("“设置”只对管理员显示", async () => {
  stubShellApi({ ...admin, isAdmin: false });
  await openShell();
  await userEvent.click(screen.getByLabelText(/当前账号：/));
  expect(
    screen.queryByRole("menuitem", { name: "设置" }),
  ).not.toBeInTheDocument();
});

it("未定制的 Persona 显示“使用默认导航”，草稿在一级列表末尾补上“更多”", async () => {
  stubAdmin(admin, {
    [`GET /bff/v1/shell/navigation/${QE.id}`]: () => ({
      body: { ...DEFAULT_NAV, raw: [] },
    }),
  });
  await openShell();
  const dialog = await openEditor();
  expect(
    within(dialog).getByRole("navigation", { name: "设置分区" }),
  ).toHaveTextContent("Persona 导航");
  expect(within(dialog).getByRole("combobox", { name: "Persona" })).toHaveValue(
    QE.id,
  );
  expect(await within(dialog).findByText("使用默认导航")).toBeVisible();
  expect(rows(dialog, "一级导航")).toEqual([...MODULE_IDS, "more"]);
  expect(rows(dialog, "更多")).toEqual([]);
});

it("已定制的 Persona 按已存顺序显示，未知项不出现在编辑器", async () => {
  stubAdmin(admin, {
    [`GET /bff/v1/shell/navigation/${QE.id}`]: () => ({ body: customized }),
  });
  await openShell();
  const dialog = await openEditor();
  expect(await within(dialog).findByText("已定制")).toBeVisible();
  expect(rows(dialog, "一级导航")).toEqual([
    "explore",
    "home",
    "more",
    "connections",
    "context-center",
  ]);
  expect(rows(dialog, "更多")).toEqual(["govern"]);
});

it("上移、下移、移入“更多”、移回一级、隐藏与显示；“更多”只能整体移动与隐藏", async () => {
  stubAdmin(admin, {
    [`GET /bff/v1/shell/navigation/${QE.id}`]: () => ({
      body: { ...DEFAULT_NAV, raw: [] },
    }),
  });
  await openShell();
  const dialog = await openEditor();
  await within(dialog).findByText("使用默认导航");
  const top = () => list(dialog, "一级导航");
  expect(
    within(top()).getByRole("button", { name: "上移 首页" }),
  ).toBeDisabled();
  await userEvent.click(
    within(top()).getByRole("button", { name: "下移 首页" }),
  );
  expect(rows(dialog, "一级导航").slice(0, 2)).toEqual(["explore", "home"]);
  await userEvent.click(
    within(top()).getByRole("button", { name: "上移 更多" }),
  );
  expect(rows(dialog, "一级导航").at(-2)).toBe("more");
  // “更多”节点不能移入自身，也不能单独隐藏一行（整组隐藏在其分组标题上）
  const moreRow = within(top())
    .getAllByRole("listitem")
    .find((li) => li.getAttribute("data-item") === "more")!;
  expect(
    within(moreRow).queryByRole("button", { name: /移入/ }),
  ).not.toBeInTheDocument();
  await userEvent.click(
    within(top()).getByRole("button", { name: "移入“更多” 治理" }),
  );
  expect(rows(dialog, "更多")).toEqual(["govern"]);
  await userEvent.click(
    within(list(dialog, "更多")).getByRole("button", { name: "移回一级 治理" }),
  );
  expect(rows(dialog, "更多")).toEqual([]);
  expect(rows(dialog, "一级导航").at(-1)).toBe("govern");
  await userEvent.click(
    within(top()).getByRole("button", { name: "隐藏 连接" }),
  );
  expect(
    within(top()).getByRole("button", { name: "显示 连接" }),
  ).toBeVisible();
  await userEvent.click(
    within(dialog).getByRole("button", { name: "隐藏“更多”" }),
  );
  expect(
    within(dialog).getByRole("button", { name: "显示“更多”" }),
  ).toBeVisible();
});

it("全部不可见时禁用保存并提示", async () => {
  stubAdmin(admin, {
    [`GET /bff/v1/shell/navigation/${QE.id}`]: () => ({
      body: { ...DEFAULT_NAV, raw: [] },
    }),
  });
  await openShell();
  const dialog = await openEditor();
  await within(dialog).findByText("使用默认导航");
  for (const label of ["首页", "探索", "连接", "治理", "上下文中心"])
    await userEvent.click(
      within(list(dialog, "一级导航")).getByRole("button", {
        name: `隐藏 ${label}`,
      }),
    );
  expect(within(dialog).getByText("至少保留一个可见的导航项")).toBeVisible();
  expect(within(dialog).getByRole("button", { name: "保存" })).toBeDisabled();
});

it("恢复默认只改编辑器；取消不写入", async () => {
  const calls = stubAdmin(admin, {
    [`GET /bff/v1/shell/navigation/${QE.id}`]: () => ({ body: customized }),
  });
  await openShell();
  const dialog = await openEditor();
  await within(dialog).findByText("已定制");
  await userEvent.click(
    within(dialog).getByRole("button", { name: "恢复默认" }),
  );
  expect(rows(dialog, "一级导航")).toEqual([...MODULE_IDS, "more"]);
  expect(rows(dialog, "更多")).toEqual([]);
  await userEvent.click(within(dialog).getByRole("button", { name: "取消" }));
  expect(
    screen.queryByRole("dialog", { name: "设置" }),
  ).not.toBeInTheDocument();
  expect(calls.filter((c) => c.method === "PUT")).toEqual([]);
});

it("保存当前正在使用的 Persona：写入编辑器输出并立即刷新侧栏", async () => {
  const saved: ShellNavigation = {
    source: "persona",
    items: [
      { type: "module", id: "explore" },
      { type: "module", id: "home" },
      { type: "module", id: "connections" },
      { type: "module", id: "govern" },
      { type: "module", id: "context-center" },
    ],
  };
  let persisted: NavigationItem[] | undefined;
  const calls = stubAdmin(admin, {
    [`GET /bff/v1/shell/navigation/${QE.id}`]: () => ({
      body: persisted
        ? { ...saved, source: "persona", raw: persisted }
        : { ...DEFAULT_NAV, raw: [] },
    }),
    [`PUT /bff/v1/shell/navigation/${QE.id}`]: (payload) => {
      persisted = (payload as { items: NavigationItem[] }).items;
      return {
        body: { outcome: { status: "completed" }, navigation: saved },
      };
    },
  });
  await openShell();
  const dialog = await openEditor();
  await within(dialog).findByText("使用默认导航");
  await userEvent.click(
    within(list(dialog, "一级导航")).getByRole("button", { name: "下移 首页" }),
  );
  await userEvent.click(within(dialog).getByRole("button", { name: "保存" }));
  expect(
    await screen.findByText("已保存。你正在使用该 Persona，侧栏已更新"),
  ).toBeVisible();
  const put = calls.find((c) => c.method === "PUT")!;
  const items = (put.body as { items: { id: string; isHidden: boolean }[] })
    .items;
  expect(items.map((i) => i.id)).toEqual([
    "explore",
    "home",
    "connections",
    "govern",
    "context-center",
    "more",
  ]);
  expect(items.every((i) => i.isHidden === false)).toBe(true);
  await waitFor(() =>
    expect(
      screen.queryByRole("dialog", { name: "设置" }),
    ).not.toBeInTheDocument(),
  );
  const nav = screen.getByRole("list", { name: "导航" });
  expect(
    within(nav)
      .getAllByRole("link")
      .map((a) => a.getAttribute("data-module")),
  ).toEqual(["explore", "home", "connections", "govern", "context-center"]);
});

it("保存其他 Persona：提示成员下次加载时生效，侧栏不变", async () => {
  let persisted: NavigationItem[] | undefined;
  stubAdmin(admin, {
    [`GET /bff/v1/shell/navigation/${QE.id}`]: () => ({
      body: { ...DEFAULT_NAV, raw: [] },
    }),
    [`GET /bff/v1/shell/navigation/${SQE.id}`]: () => ({
      body: persisted
        ? { ...DEFAULT_NAV, source: "persona", raw: persisted }
        : { ...DEFAULT_NAV, raw: [] },
    }),
    [`PUT /bff/v1/shell/navigation/${SQE.id}`]: (payload) => {
      persisted = (payload as { items: NavigationItem[] }).items;
      return {
        body: {
          outcome: { status: "completed" },
          navigation: {
            source: "persona",
            items: [{ type: "module", id: "home" }],
          },
        },
      };
    },
  });
  await openShell();
  const dialog = await openEditor();
  await within(dialog).findByText("使用默认导航");
  await userEvent.selectOptions(
    within(dialog).getByRole("combobox", { name: "Persona" }),
    SQE.id,
  );
  await within(dialog).findByText("使用默认导航");
  await userEvent.click(within(dialog).getByRole("button", { name: "保存" }));
  expect(
    await screen.findByText("已保存。该 Persona 的成员下次加载时生效"),
  ).toBeVisible();
  const nav = screen.getByRole("list", { name: "导航" });
  expect(within(nav).getAllByRole("link")).toHaveLength(MODULE_IDS.length);
});

it("已提交待审批时不显示为已保存", async () => {
  stubAdmin(admin, {
    [`GET /bff/v1/shell/navigation/${QE.id}`]: () => ({
      body: { ...DEFAULT_NAV, raw: [] },
    }),
    [`PUT /bff/v1/shell/navigation/${QE.id}`]: () => ({
      body: {
        outcome: {
          status: "pending_approval",
          changeRequestId: "33333333-3333-4333-8333-333333333333",
        },
        navigation: DEFAULT_NAV,
      },
    }),
  });
  await openShell();
  const dialog = await openEditor();
  await within(dialog).findByText("使用默认导航");
  await userEvent.click(within(dialog).getByRole("button", { name: "保存" }));
  expect(await screen.findByText(/修改已提交，等待审批/)).toBeVisible();
  expect(screen.queryByText(/^已保存/)).not.toBeInTheDocument();
});

it("OM 拒绝时显示权限错误并保留编辑内容", async () => {
  stubAdmin(admin, {
    [`GET /bff/v1/shell/navigation/${QE.id}`]: () => ({
      body: { ...DEFAULT_NAV, raw: [] },
    }),
    [`PUT /bff/v1/shell/navigation/${QE.id}`]: () => ({
      status: 403,
      body: {
        code: "auth.om_forbidden",
        message:
          "Principal: CatalogPrincipal{name='u'} operations [EditAll] not allowed",
        trace_id: "t-1",
      },
    }),
  });
  await openShell();
  const dialog = await openEditor();
  await within(dialog).findByText("使用默认导航");
  await userEvent.click(
    within(list(dialog, "一级导航")).getByRole("button", { name: "下移 首页" }),
  );
  await userEvent.click(within(dialog).getByRole("button", { name: "保存" }));
  const alert = await within(dialog).findByRole("alert");
  expect(alert).toHaveTextContent("没有执行此操作的权限");
  expect(alert).toHaveTextContent("not allowed");
  expect(rows(dialog, "一级导航").slice(0, 2)).toEqual(["explore", "home"]);
});

it("本人不持有 Persona 的管理员也能编辑 OM 中的全部 Persona", async () => {
  const calls = stubAdmin(
    { isAdmin: true },
    {
      [`GET /bff/v1/shell/navigation/${QE.id}`]: () => ({
        body: { ...DEFAULT_NAV, raw: [] },
      }),
    },
  );
  await openShell();
  const dialog = await openEditor();
  const select = await within(dialog).findByRole("combobox", {
    name: "Persona",
  });
  expect(
    within(select)
      .getAllByRole("option")
      .map((o) => o.textContent),
  ).toEqual(["质量工程师", "供应商质量工程师"]);
  expect(select).toHaveValue(QE.id);
  expect(await within(dialog).findByText("使用默认导航")).toBeVisible();
  expect(calls.filter((c) => c.path === "/bff/v1/shell/personas")).toHaveLength(
    1,
  );
});

it("读取 Persona 列表失败时显示错误，不显示保存", async () => {
  stubAdmin(
    { isAdmin: true },
    {
      "GET /bff/v1/shell/personas": () => ({
        status: 502,
        body: {
          code: "upstream.unavailable",
          message: "OpenMetadata 暂时不可用",
          trace_id: "t-2",
        },
      }),
    },
  );
  await openShell();
  const dialog = await openEditor();
  expect(await within(dialog).findByRole("alert")).toHaveTextContent(
    "upstream.unavailable",
  );
  expect(
    within(dialog).queryByRole("button", { name: "保存" }),
  ).not.toBeInTheDocument();
});

it("没有 Persona 时显示空状态，不显示保存", async () => {
  stubAdmin({ isAdmin: true }, {}, []);
  await openShell();
  const dialog = await openEditor();
  expect(await within(dialog).findByText("还没有 Persona")).toBeVisible();
  expect(
    within(dialog).queryByRole("button", { name: "保存" }),
  ).not.toBeInTheDocument();
});

it("导航 PUT 回显不能替代独立读取配置", async () => {
  stubAdmin(admin, {
    [`GET /bff/v1/shell/navigation/${QE.id}`]: () => ({
      body: { ...DEFAULT_NAV, raw: [] },
    }),
    [`PUT /bff/v1/shell/navigation/${QE.id}`]: () => ({
      body: { outcome: { status: "completed" }, navigation: customized },
    }),
  });
  await openShell();
  const dialog = await openEditor();
  await within(dialog).findByText("使用默认导航");
  await userEvent.click(within(dialog).getByRole("button", { name: "保存" }));
  expect(await within(dialog).findByText(/未确认/)).toBeVisible();
});
