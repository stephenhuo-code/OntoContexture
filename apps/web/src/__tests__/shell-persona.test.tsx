// 042 US2：首次选择、稍后、切换 Persona（FR-031–FR-036、SC-004）
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { DEFAULT_NAV, QE, SQE, shellSession } from "./shell-fixtures";
import { openShell, stubShellApi } from "./shell-test-utils";

afterEach(() => vi.unstubAllGlobals());

const two = { personas: [QE, SQE] };
const choose = (state: "unselected" | "selected", persona?: typeof QE) =>
  state === "selected"
    ? { state, persona: persona! }
    : { state, needsChoice: false };

async function openMenu() {
  await userEvent.click(screen.getByLabelText(/当前账号：/));
  return screen.getByRole("menu", { name: /真实工程师/ });
}

it("needsChoice 时弹出首次选择：列出全部持有 Persona，未选时确定不可用，Esc 与点击外部不关闭", async () => {
  stubShellApi({
    ...two,
    currentPersona: { state: "unselected", needsChoice: true },
  });
  await openShell();
  const dialog = await screen.findByRole("dialog", {
    name: "选择你的 Persona",
  });
  expect(dialog).toHaveTextContent("不影响你的权限");
  expect(
    within(dialog)
      .getAllByRole("radio")
      .map((r) => r.textContent),
  ).toEqual(["质量工程师", "供应商质量工程师"]);
  expect(within(dialog).getByRole("button", { name: "确定" })).toBeDisabled();
  await userEvent.keyboard("{Escape}");
  await userEvent.click(document.body);
  expect(
    screen.getByRole("dialog", { name: "选择你的 Persona" }),
  ).toBeVisible();
});

it.each([
  [{ savedAsDefault: true }, "已切换并保存为默认 Persona"],
  [{ savedAsDefault: false, notSavedReason: "not_persisted" }, "已切换"],
  [
    { savedAsDefault: false, notSavedReason: "write_failed" },
    "已切换，默认 Persona 保存失败",
  ],
] as const)("首次选择确定后按读回结果提示 %j", async (outcome, message) => {
  const calls = stubShellApi(
    { ...two, currentPersona: { state: "unselected", needsChoice: true } },
    {
      "PUT /bff/v1/shell/persona": () => ({
        body: {
          currentPersona: choose("selected", SQE),
          ...outcome,
          navigation: DEFAULT_NAV,
        },
      }),
    },
  );
  await openShell();
  const dialog = await screen.findByRole("dialog", {
    name: "选择你的 Persona",
  });
  await userEvent.click(
    within(dialog).getByRole("radio", { name: "供应商质量工程师" }),
  );
  await userEvent.click(within(dialog).getByRole("button", { name: "确定" }));
  expect(await screen.findByText(message, { exact: true })).toBeVisible();
  expect(
    screen.queryByRole("dialog", { name: "选择你的 Persona" }),
  ).not.toBeInTheDocument();
  expect(calls.find((c) => c.method === "PUT")?.body).toEqual({
    action: "select",
    personaId: SQE.id,
  });
});

it("稍后：关闭对话框，菜单显示“未选择（使用默认导航）”", async () => {
  const calls = stubShellApi(
    { ...two, currentPersona: { state: "unselected", needsChoice: true } },
    {
      "PUT /bff/v1/shell/persona": () => ({
        body: {
          currentPersona: choose("unselected"),
          savedAsDefault: false,
          navigation: DEFAULT_NAV,
        },
      }),
    },
  );
  await openShell();
  const dialog = await screen.findByRole("dialog", {
    name: "选择你的 Persona",
  });
  await userEvent.click(within(dialog).getByRole("button", { name: "稍后" }));
  await waitFor(() =>
    expect(
      screen.queryByRole("dialog", { name: "选择你的 Persona" }),
    ).not.toBeInTheDocument(),
  );
  expect(calls.find((c) => c.method === "PUT")?.body).toEqual({
    action: "defer",
  });
  const menu = await openMenu();
  expect(
    within(menu).getByRole("menuitem", { name: /当前 Persona/ }),
  ).toHaveTextContent("未选择（使用默认导航）");
});

it("单 Persona 不弹出首次选择", async () => {
  stubShellApi({
    personas: [QE],
    currentPersona: choose("selected", QE),
  });
  await openShell();
  expect(
    screen.queryByRole("dialog", { name: "选择你的 Persona" }),
  ).not.toBeInTheDocument();
  const menu = await openMenu();
  expect(
    within(menu).getByRole("menuitem", { name: /当前 Persona/ }),
  ).toHaveTextContent("质量工程师");
});

it("无 Persona：菜单显示“未设置”且不可点", async () => {
  stubShellApi();
  await openShell();
  const menu = await openMenu();
  const row = within(menu).getByRole("menuitem", { name: /当前 Persona/ });
  expect(row).toHaveTextContent("未设置");
  expect(row).toBeDisabled();
});

it.each([
  [true, "已切换并保存为默认 Persona"],
  [false, "已切换"],
])(
  "子菜单切换（savedAsDefault=%s）：3 次点击内完成，侧栏先加载后刷新，页面不跳转",
  async (saved, message) => {
    let release: () => void = () => {};
    const gate = new Promise<void>((r) => (release = r));
    stubShellApi(
      { ...two, currentPersona: choose("selected", QE) },
      {
        "PUT /bff/v1/shell/persona": () => ({
          body: {
            currentPersona: choose("selected", SQE),
            savedAsDefault: saved,
            ...(saved ? {} : { notSavedReason: "not_persisted" }),
            navigation: {
              source: "persona",
              items: [
                { type: "module", id: "explore" },
                { type: "module", id: "home" },
              ],
            },
          },
        }),
      },
    );
    // 让 PUT 挂起，观察加载状态
    const original = vi.mocked(fetch).getMockImplementation()!;
    vi.mocked(fetch).mockImplementation(async (req) => {
      if ((req as Request).method === "PUT") await gate;
      return original(req as Request);
    });
    await openShell("/assets/sources");
    await userEvent.click(screen.getByLabelText(/当前账号：/)); // 1
    await userEvent.click(
      screen.getByRole("menuitem", { name: /当前 Persona/ }),
    ); // 2
    await userEvent.click(
      screen.getByRole("menuitemradio", { name: "供应商质量工程师" }),
    ); // 3
    expect(
      await screen.findByRole("status", { name: "正在加载导航" }),
    ).toBeVisible();
    release();
    expect(await screen.findByText(message)).toBeVisible();
    const list = within(
      screen.getByRole("navigation", { name: "一级导航" }),
    ).getByRole("list", { name: "导航" });
    expect(
      within(list)
        .getAllByRole("link")
        .map((a) => a.textContent),
    ).toEqual(["探索", "首页"]);
    expect(
      screen.getByRole("heading", { level: 1, name: /数据资产/ }),
    ).toBeVisible();
  },
);

it("切换目标已失效（409）：提示并更新可选列表", async () => {
  stubShellApi(
    { ...two, currentPersona: choose("selected", QE) },
    {
      "PUT /bff/v1/shell/persona": () => ({
        status: 409,
        body: {
          code: "shell.persona_not_held",
          message: "你已不再持有该 Persona",
          trace_id: "t",
          details: { personas: [QE] },
        },
      }),
    },
  );
  await openShell();
  await openMenu();
  await userEvent.click(screen.getByRole("menuitem", { name: /当前 Persona/ }));
  await userEvent.click(
    screen.getByRole("menuitemradio", { name: "供应商质量工程师" }),
  );
  expect(
    await screen.findByText(/所选 Persona 已不可用，可选列表已更新/),
  ).toBeVisible();
  await openMenu();
  await userEvent.click(screen.getByRole("menuitem", { name: /当前 Persona/ }));
  expect(
    screen.getAllByRole("menuitemradio").map((r) => r.textContent),
  ).toEqual(["质量工程师"]);
});

it("侧栏定制读取失败：内容区顶部显示可关闭提示与重试", async () => {
  const calls = stubShellApi({
    personas: [QE],
    currentPersona: choose("selected", QE),
    navigation: {
      ...DEFAULT_NAV,
      source: "fallback_error",
      error: { code: "upstream.unavailable", message: "x", trace_id: "t" },
    },
  });
  await openShell();
  const notice = screen.getByRole("alert", {
    name: "未能读取当前 Persona 的导航设置",
  });
  expect(notice).toHaveTextContent("已按默认导航显示");
  expect(notice).toHaveTextContent("upstream.unavailable");
  await userEvent.click(within(notice).getByRole("button", { name: "重试" }));
  expect(
    calls.filter((c) => c.path === `/bff/v1/shell/navigation/${QE.id}`),
  ).toHaveLength(1);
  await userEvent.click(screen.getByRole("button", { name: "关闭提示" }));
  expect(
    screen.queryByRole("alert", { name: "未能读取当前 Persona 的导航设置" }),
  ).not.toBeInTheDocument();
});

it("“更多”弹出层：展开与图标条都可打开，子模块为当前页时激活，Esc 与外部关闭，选中后导航", async () => {
  stubShellApi({
    navigation: {
      source: "persona",
      items: [
        { type: "module", id: "home" },
        { type: "more", children: ["govern", "context-center"] },
        { type: "module", id: "explore" },
      ],
    },
  });
  await openShell("/home");
  const more = screen.getByRole("button", { name: "更多" });
  expect(more).toHaveAttribute("aria-haspopup", "menu");
  await userEvent.click(more);
  const pop = screen.getByRole("menu", { name: "更多" });
  expect(
    within(pop)
      .getAllByRole("menuitem")
      .map((a) => a.textContent),
  ).toEqual(["治理", "上下文中心"]);
  await userEvent.keyboard("{Escape}");
  expect(screen.queryByRole("menu", { name: "更多" })).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "更多" }));
  await userEvent.click(document.body);
  expect(screen.queryByRole("menu", { name: "更多" })).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "更多" }));
  await userEvent.click(screen.getByRole("menuitem", { name: "治理" }));
  expect(screen.queryByRole("menu", { name: "更多" })).not.toBeInTheDocument();
  // 进入治理：主栏为图标条，“更多”仍可打开且为激活态
  const rail = screen.getByRole("navigation", { name: "一级导航（已收起）" });
  const railMore = within(rail).getByRole("button", { name: "更多" });
  expect(railMore).toHaveAttribute("aria-current", "page");
  await userEvent.click(railMore);
  expect(screen.getByRole("menu", { name: "更多" })).toBeVisible();
});

it("选择已生效但默认写失败时须明确提示", async () => {
  stubShellApi(
    { ...two, currentPersona: choose("selected", QE) },
    {
      "PUT /bff/v1/shell/persona": () => ({
        body: {
          currentPersona: choose("selected", SQE),
          savedAsDefault: false,
          notSavedReason: "write_failed",
          navigation: DEFAULT_NAV,
        },
      }),
    },
  );
  await openShell();
  await openMenu();
  await userEvent.click(screen.getByRole("menuitem", { name: /当前 Persona/ }));
  await userEvent.click(
    screen.getByRole("menuitemradio", { name: "供应商质量工程师" }),
  );
  expect(
    await screen.findByText("已切换，默认 Persona 保存失败", { exact: true }),
  ).toBeVisible();
});

it("原当前项和切换目标同时失效时重新计算当前项", async () => {
  let expired = false;
  stubShellApi(
    {},
    {
      "GET /bff/v1/shell/session": () => ({
        body: shellSession(
          expired ? {} : { ...two, currentPersona: choose("selected", QE) },
        ),
      }),
      "PUT /bff/v1/shell/persona": () => {
        expired = true;
        return {
          status: 409,
          body: {
            code: "shell.persona_not_held",
            message: "已失效",
            trace_id: "t",
            details: { personas: [] },
          },
        };
      },
    },
  );
  await openShell();
  await openMenu();
  await userEvent.click(screen.getByRole("menuitem", { name: /当前 Persona/ }));
  await userEvent.click(
    screen.getByRole("menuitemradio", { name: "供应商质量工程师" }),
  );
  await screen.findByText(/所选 Persona 已不可用/);
  await openMenu();
  expect(
    screen.getByRole("menuitem", { name: /当前 Persona/ }),
  ).not.toHaveTextContent("质量工程师");
});
