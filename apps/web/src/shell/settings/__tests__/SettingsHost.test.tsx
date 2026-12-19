import { screen, within, fireEvent, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { openShell, stubShellApi } from "../../../__tests__/shell-test-utils";
const access = {
  personal: "visible",
  navigation: "denied",
  personas: "denied",
  members: "denied",
  memberUsers: "denied",
  memberTeams: "denied",
  properties: "denied",
  assets: "visible",
};
afterEach(() => {
  vi.unstubAllGlobals();
  window.history.replaceState(null, "", "/");
  window.localStorage.clear();
});
it("普通用户打开偏好，切换后关闭并回到头像", async () => {
  stubShellApi({}, { "GET /bff/v1/settings/access": () => ({ body: access }) });
  await openShell();
  await userEvent.click(screen.getByLabelText(/当前账号：/));
  await userEvent.click(await screen.findByRole("menuitem", { name: "设置" }));
  const toggle = await screen.findByRole("switch", { name: "紧凑侧栏" });
  await userEvent.click(toggle);
  expect(screen.getByRole("switch")).toBeChecked();
  await userEvent.keyboard("{Escape}");
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  expect(screen.getByLabelText(/当前账号：/)).toHaveFocus();
});
it("资料到权限再返回，取消简介不穿透", async () => {
  stubShellApi(
    {},
    {
      "GET /bff/v1/settings/access": () => ({ body: access }),
      "GET /bff/v1/settings/profile": () => ({
        body: {
          core: {
            status: "ready",
            preferredName: "别名",
            contactEmail: null,
            description: "原文",
            canEditDescription: true,
          },
          affiliations: { status: "ready", teams: [], domains: [] },
          personalDefault: { status: "ready", persona: null },
        },
      }),
      "GET /bff/v1/settings/permissions": () => ({
        body: {
          membership: {
            status: "ready",
            teams: [],
            directRoles: [],
            inheritedRoles: [],
          },
          digest: { status: "denied" },
        },
      }),
    },
  );
  await openShell();
  await userEvent.click(screen.getByLabelText(/当前账号：/));
  await userEvent.click(
    await screen.findByRole("menuitem", { name: "个人资料" }),
  );
  expect(await screen.findByText("未提供联系邮箱")).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "编辑简介" }));
  const editor = screen.getByRole("dialog", { name: "编辑简介" });
  expect(within(editor).getByRole("button", { name: "保存" })).toBeDisabled();
  await userEvent.type(within(editor).getByRole("textbox"), "草稿");
  await userEvent.keyboard("{Escape}");
  expect(screen.getByText("原文")).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "查看权限" }));
  expect(await screen.findByText("无权查看权限摘要")).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "返回" }));
  expect(await screen.findByText("原文")).toBeVisible();
  await waitFor(() =>
    expect(screen.getByRole("button", { name: "查看权限" })).toHaveFocus(),
  );
});
it("失权直达不取资料", async () => {
  window.history.replaceState(null, "", "#profile");
  const calls = stubShellApi(
    {},
    {
      "GET /bff/v1/settings/access": () => ({
        body: { ...access, personal: "denied" },
      }),
    },
  );
  await openShell();
  expect(await screen.findByText(/无权访问/)).toBeVisible();
  expect(calls.some((c) => c.path.endsWith("/settings/profile"))).toBe(false);
});

it("切换浏览器登录实例后清除旧偏好页面及前页", async () => {
  history.replaceState(null, "", "#preferences");
  const session = { loginInstance: "a".repeat(64) };
  stubShellApi(session, {
    "GET /bff/v1/settings/access": () => ({ body: access }),
  });
  await openShell();
  await screen.findByRole("switch");
  session.loginInstance = "b".repeat(64);
  fireEvent.focus(window);
  await waitFor(() => expect(screen.queryByRole("switch")).toBeNull());
  expect(location.hash).toBe("");
});
it("未验证的 members 能力不因 personal 可见而开放", async () => {
  history.replaceState(null, "", "#members");
  stubShellApi(
    {},
    {
      "GET /bff/v1/settings/access": () => ({ body: { personal: "visible" } }),
    },
  );
  await openShell();
  expect(await screen.findByText(/无法核实权限/)).toBeVisible();
});
it.each([
  "profile",
  "preferences",
  "permissions",
  "members",
  "assets",
  "personas",
  "properties",
  "navigation",
  "settings/missing",
])("无本人资格时直达 %s 不挂载内容，保留背景", async (key) => {
  history.replaceState({ idx: 3 }, "", "/home?tab=1#" + key);
  const calls = stubShellApi(
    {},
    {
      "GET /bff/v1/settings/access": () => ({
        body: { ...access, personal: "denied" },
      }),
    },
  );
  await openShell();
  await screen.findByText(/无权访问/);
  await userEvent.keyboard("{Escape}");
  expect(location.pathname + location.search + location.hash).toBe(
    "/home?tab=1",
  );
  expect(history.state).toEqual({ idx: 3 });
  expect(
    calls
      .filter((c) => c.path.startsWith("/bff/v1/settings/"))
      .every((c) => c.path.endsWith("/access")),
  ).toBe(true);
});
it("无关锚点不拦截且菜单退出恢复锚点", async () => {
  history.replaceState(null, "", "/home?tab=2#work");
  stubShellApi({}, { "GET /bff/v1/settings/access": () => ({ body: access }) });
  await openShell();
  expect(screen.queryByRole("dialog")).toBeNull();
  await userEvent.click(screen.getByLabelText(/当前账号：/));
  await userEvent.click(await screen.findByRole("menuitem", { name: "设置" }));
  await screen.findByRole("switch");
  await userEvent.keyboard("{Escape}");
  expect(location.hash).toBe("#work");
});

it("移动导航展开后 Esc 仅收起导航，再按才退出", async () => {
  history.replaceState(null, "", "#preferences");
  stubShellApi({}, { "GET /bff/v1/settings/access": () => ({ body: access }) });
  await openShell();
  await screen.findByRole("switch");
  const nav = screen.getByRole("navigation", { name: "设置分区" });
  await userEvent.click(screen.getByText("打开导航"));
  expect(nav).toHaveClass("is-open");
  await userEvent.keyboard("{Escape}");
  expect(nav).not.toHaveClass("is-open");
  expect(location.hash).toBe("#preferences");
  await userEvent.keyboard("{Escape}");
  await waitFor(() =>
    expect(screen.getByLabelText(/当前账号：/)).toHaveFocus(),
  );
  expect(location.hash).toBe("");
});

it("资料返回时编辑权变化仍聚焦查看权限，不能误聚焦另一操作", async () => {
  history.replaceState(null, "", "#profile");
  let editable = true;
  stubShellApi(
    {},
    {
      "GET /bff/v1/settings/access": () => ({ body: access }),
      "GET /bff/v1/settings/profile": () => ({
        body: {
          core: {
            status: "ready",
            canEditDescription: editable,
            description: "简介",
            preferredName: null,
            contactEmail: null,
          },
          affiliations: { status: "ready", teams: [], domains: [] },
          personalDefault: { status: "ready", persona: null },
        },
      }),
      "GET /bff/v1/settings/permissions": () => ({
        body: {
          membership: { status: "denied" },
          digest: { status: "denied" },
        },
      }),
    },
  );
  await openShell();
  await userEvent.click(await screen.findByText("查看权限"));
  await screen.findByText("无权查看权限摘要");
  editable = false;
  await userEvent.keyboard("{Escape}");
  await waitFor(() => expect(screen.getByText("查看权限")).toHaveFocus());
});
it("分区导航返回保留来源按钮焦点", async () => {
  history.replaceState(null, "", "#preferences");
  stubShellApi({}, { "GET /bff/v1/settings/access": () => ({ body: access }) });
  await openShell();
  await screen.findByRole("switch");
  const trigger = screen.getByRole("button", { name: "权限" });
  await userEvent.click(trigger);
  await screen.findByText(/加载失败/);
  await userEvent.keyboard("{Escape}");
  await screen.findByRole("switch");
  expect(screen.getByRole("button", { name: "权限" })).toHaveFocus();
});
it("简介编辑时外层导航、关闭按钮和遮罩不可穿透，Esc 归还焦点", async () => {
  history.replaceState(null, "", "#profile");
  stubShellApi(
    {},
    {
      "GET /bff/v1/settings/access": () => ({ body: access }),
      "GET /bff/v1/settings/profile": () => ({
        body: {
          core: {
            status: "ready",
            canEditDescription: true,
            description: "简介",
            preferredName: null,
            contactEmail: null,
          },
          affiliations: { status: "ready", teams: [], domains: [] },
          personalDefault: { status: "failed" },
        },
      }),
    },
  );
  await openShell();
  const trigger = await screen.findByText("编辑简介");
  const close = screen.getByRole("button", { name: "关闭" });
  const nav = screen.getByRole("navigation", { name: "设置分区" });
  const panel = screen.getByRole("dialog", { name: "设置" });
  await userEvent.click(trigger);
  const text = screen.getByRole("textbox");
  expect(nav).toHaveAttribute("inert");
  expect(close.closest("[inert]")).not.toBeNull();
  fireEvent.click(close);
  fireEvent.click(panel.parentElement!);
  fireEvent.click(screen.getByText("打开导航"));
  expect(text).toHaveFocus();
  expect(nav).not.toHaveClass("is-open");
  await userEvent.keyboard("{Escape}");
  await waitFor(() => expect(trigger).toHaveFocus());
  expect(nav).not.toHaveAttribute("inert");
});
it("读取分区权限期间同账号重新登录，关闭旧视图并阻止资料请求", async () => {
  history.replaceState(null, "", "#profile");
  const session = { loginInstance: "a".repeat(64) };
  const calls = stubShellApi(session, {
    "GET /bff/v1/settings/access": () => {
      session.loginInstance = "b".repeat(64);
      return { body: access };
    },
  });
  await openShell();
  await waitFor(() => expect(location.hash).toBe(""));
  expect(session.loginInstance).toBe("b".repeat(64));
  expect(calls.some((c) => c.path.endsWith("/settings/profile"))).toBe(false);
});

it.each([false, true])(
  "核对头像菜单顺序、两次点击到偏好和分区顺序，双管理员 %s",
  async (admin) => {
    const allowed = admin
      ? Object.fromEntries(Object.keys(access).map((k) => [k, "visible"]))
      : access;
    stubShellApi(
      { isAdmin: admin },
      { "GET /bff/v1/settings/access": () => ({ body: allowed }) },
    );
    await openShell();
    await userEvent.click(screen.getByLabelText(/当前账号：/));
    const entry = await screen.findByRole("menuitem", { name: "个人资料" });
    const items = within(screen.getByRole("menu")).getAllByRole("menuitem");
    expect(items).toHaveLength(6);
    expect(items[0]).toBe(entry);
    ["当前领域", "当前 Persona", "我的数据与关注", "设置", "退出"].forEach(
      (text, index) => expect(items[index + 1]).toHaveTextContent(text),
    );
    await userEvent.click(items[4]);
    await screen.findByRole("switch");
    const nav = within(screen.getByRole("navigation", { name: "设置分区" }));
    const workspace = [
      "Persona 管理",
      "Persona 导航",
      "成员与团队",
      "自定义属性",
      "治理设置 · 第二批",
    ];
    expect(
      nav.getAllByRole("button").map((el) => el.textContent?.trim()),
    ).toEqual([
      "收起导航",
      "个人资料",
      "权限",
      "偏好设置",
      ...(admin ? workspace : []),
      "我的数据与关注",
    ]);
    if (admin) expect(nav.getByText("治理设置 · 第二批")).toBeDisabled();
    else expect(nav.queryByText("工作空间")).toBeNull();
  },
);

it("未知设置深链重核个人入口，无法准入时无私有读取", async () => {
  history.replaceState(null, "", "#settings/unregistered");
  const calls = stubShellApi(
    {},
    {
      "GET /bff/v1/settings/access": () => ({
        body: { ...access, personal: "denied" },
      }),
    },
  );
  await openShell();
  await screen.findByText("无权访问此分区");
  expect(location.hash).toBe("#profile");
  expect(calls.some((c) => c.path.endsWith("/settings/profile"))).toBe(false);
});

it("旧分区的简介写入迟到不能切回、通知或刷新新分区", async () => {
  history.replaceState(null, "", "#profile");
  const calls = stubShellApi(
    {},
    {
      "GET /bff/v1/settings/access": () => ({ body: access }),
      "GET /bff/v1/settings/profile": () => ({
        body: {
          core: {
            status: "ready",
            description: "原文",
            canEditDescription: true,
          },
          affiliations: { status: "ready", teams: [], domains: [] },
          personalDefault: { status: "failed" },
        },
      }),
    },
  );
  await openShell();
  await userEvent.click(await screen.findByText("编辑简介"));
  fireEvent.change(screen.getByRole("textbox"), { target: { value: "新稿" } });
  let reply!: (response: Response) => void;
  const pending = new Promise<Response>((resolve) => {
    reply = resolve;
  });
  const fetch = window.fetch;
  vi.stubGlobal("fetch", (r: Request) =>
    r.method === "PATCH" ? pending : fetch(r),
  );
  await userEvent.click(screen.getByRole("button", { name: "保存" }));
  expect(screen.getByRole("textbox")).toBeDisabled();
  history.replaceState(null, "", "#preferences");
  fireEvent(window, new HashChangeEvent("hashchange"));
  await screen.findByRole("switch");
  reply(
    Response.json({ description: "新稿", outcome: { status: "completed" } }),
  );
  await userEvent.tab();
  expect(screen.queryByText("简介已更新")).toBeNull();
  expect(screen.queryByRole("textbox")).toBeNull();
  expect(
    calls.filter((c) => c.path.endsWith("/settings/profile")),
  ).toHaveLength(1);
  expect(location.hash).toBe("#preferences");
});

it("管理员菜单待核权时不提前选定独立导航，确认个人资格后直达偏好", async () => {
  stubShellApi(
    { isAdmin: true },
    {
      "GET /bff/v1/settings/access": () => ({
        body: { ...access, navigation: "visible" },
      }),
    },
  );
  const fetchShell = window.fetch;
  let release!: () => void;
  const pending = new Promise<void>((resolve) => {
    release = resolve;
  });
  vi.stubGlobal("fetch", async (request: Request) => {
    if (request.url.endsWith("/settings/access")) await pending;
    return fetchShell(request);
  });
  await openShell();
  await userEvent.click(screen.getByLabelText(/当前账号：/));
  expect(screen.getByRole("menuitem", { name: "退出" })).toBeEnabled();
  expect(screen.queryByRole("menuitem", { name: "设置" })).toBeNull();
  release();
  await userEvent.click(await screen.findByRole("menuitem", { name: "设置" }));
  await screen.findByRole("switch", { name: "紧凑侧栏" });
});
