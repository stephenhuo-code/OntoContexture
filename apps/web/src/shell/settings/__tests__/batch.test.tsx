import { shellSession } from "../../../__tests__/shell-fixtures";
import { rememberDomain } from "../domainResume";
import { StrictMode } from "react";
import { MemoryRouter } from "react-router";
import { App } from "../../../App";
import type { SettingsAccess } from "@contexture/ts-api";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { openShell, stubShellApi } from "../../../__tests__/shell-test-utils";
import { browser } from "../../browser";
import { settingsRegistry } from "../registry";
import * as batch from "../batch";
import type { AssetProps, Batch } from "../batch";

// 只替换指定模块的加载器，注册与撤回始终由 ProtectedShell 的同一次挂载管理。
function stubLoaders(loaders: Batch) {
  const register = batch.registerBatch;
  vi.spyOn(batch, "registerBatch").mockImplementation((entries) =>
    register({ ...entries, ...loaders }),
  );
}

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  history.replaceState(null, "", "/");
  sessionStorage.clear();
});
const loginInstance = "a".repeat(64);
const access = {
  personal: "visible",
  members: "visible",
  memberUsers: "visible",
  memberTeams: "denied",
  assets: "visible",
};
it("App 实际组合只注册八个分区和一个个人值插槽，卸载时全部撤回", async () => {
  const keys = [
    "profile",
    "permissions",
    "preferences",
    "navigation",
    "members",
    "personas",
    "assets",
    "properties",
  ] as const;
  const start = settingsRegistry.getSnapshot();
  stubShellApi({ loginInstance });
  const shell = await openShell();
  for (const key of keys) expect(settingsRegistry.section(key)).toBeDefined();
  expect(settingsRegistry.extension()).toBeDefined();
  expect(settingsRegistry.getSnapshot() - start).toBe(9);
  shell.unmount();
  for (const key of keys) expect(settingsRegistry.section(key)).toBeUndefined();
  expect(settingsRegistry.extension()).toBeUndefined();
  expect(settingsRegistry.getSnapshot() - start).toBe(18);
});
it("未授权不加载，撤回不留入口，有权成员传分项资格、领域与本人会话信号", async () => {
  let previous: AbortSignal | undefined;
  const members = vi.fn(async () => ({
    MembersAdapter: (p: {
      access?: SettingsAccess;
      signal: AbortSignal;
      domainFqn?: string | null;
    }) => {
      previous = p.signal;
      return (
        <p>
          {p.access?.memberUsers} / {p.access?.memberTeams} / {p.domainFqn}
        </p>
      );
    },
  }));
  stubLoaders({ members });
  history.replaceState(null, "", "#members");
  let visible = false;
  stubShellApi(
    { loginInstance, currentDomain: { name: "测试", fqn: "domain" } },
    {
      "GET /bff/v1/settings/access": () => ({
        body: visible ? access : { personal: "denied" },
      }),
    },
  );
  const shell = await openShell();
  await screen.findByText(/无权访问/);
  expect(members).not.toHaveBeenCalled();
  visible = true;
  await userEvent.keyboard("{Escape}");
  await userEvent.click(screen.getByLabelText(/当前账号：/));
  await userEvent.click(await screen.findByRole("menuitem", { name: "设置" }));
  await userEvent.click(
    await screen.findByRole("button", { name: "成员与团队" }),
  );
  await screen.findByText("visible / denied / domain");
  await userEvent.keyboard("{Escape}");
  expect(previous?.aborted).toBe(true);
  shell.unmount();
  expect(settingsRegistry.section("members")).toBeUndefined();
});
it("资产以现有选择器切域，取消不写，成功只保存标签与筛选并携带登录实例", async () => {
  const replace = vi.spyOn(browser, "replace").mockImplementation(() => {});
  function Panel({ pickDomain, applyDomain, scope }: AssetProps) {
    return (
      <button
        onClick={async () => {
          const value = await pickDomain();
          if (value !== undefined)
            await applyDomain(value, { tab: "following", type: "table" });
        }}
      >
        选择领域 {scope.user}
      </button>
    );
  }
  stubLoaders({
    assets: async () => ({
      assetsSection: { section: "assets", component: Panel },
    }),
  });
  history.replaceState(null, "", "/home?q=ok#assets");
  const calls = stubShellApi(
    { loginInstance },
    {
      "GET /bff/v1/settings/access": () => ({ body: access }),
      "GET /bff/v1/shell/domains": () => ({
        body: { domains: [{ name: "新域", fqn: "new" }] },
      }),
      "PUT /bff/v1/shell/domain": () => ({
        body: { currentDomain: { fqn: "new", name: "新域" } },
      }),
    },
  );
  await openShell();
  const trigger = await screen.findByText("选择领域 subject-1");
  await userEvent.click(trigger);
  await screen.findByText("新域");
  expect(trigger.closest("[inert]")).not.toBeNull();
  await userEvent.keyboard("{Escape}");
  expect(trigger.closest("[inert]")).toBeNull();
  await waitFor(() => expect(trigger).toHaveFocus());
  expect(calls.some((c) => c.method === "PUT")).toBe(false);
  await userEvent.click(trigger);
  await userEvent.click(await screen.findByText("新域"));
  await userEvent.click(screen.getByRole("button", { name: "应用" }));
  await waitFor(() => expect(replace).toHaveBeenCalledWith("/home?q=ok"));
  expect(calls.find((c) => c.method === "PUT")?.body).toEqual({
    domainFqn: "new",
    expectedLoginInstance: loginInstance,
  });
  expect(
    JSON.parse(sessionStorage.getItem("settings.assetResume")!).filters,
  ).toEqual({ tab: "following", keyword: "", type: "table" });
});

it("同一实例切域后严格模式只恢复一次筛选，不丢失也不重复加载", async () => {
  const session = shellSession({ loginInstance });
  expect(
    rememberDomain(session, null, {
      tab: "following",
      keyword: "质量",
      type: "table",
    }),
  ).toBe(true);
  const renderPanel = vi.fn(({ restored }: AssetProps) => (
    <p>{restored?.keyword ?? "无筛选"}</p>
  ));
  stubLoaders({
    assets: async () => ({
      assetsSection: { section: "assets", component: renderPanel },
    }),
  });
  stubShellApi(
    { loginInstance },
    { "GET /bff/v1/settings/access": () => ({ body: access }) },
  );
  render(
    <StrictMode>
      <MemoryRouter initialEntries={["/home"]}>
        <App />
      </MemoryRouter>
    </StrictMode>,
  );
  expect(await screen.findByText("质量")).toBeVisible();
  expect(sessionStorage.getItem("settings.assetResume")).toBeNull();
  expect(
    renderPanel.mock.calls.every(([p]) => p.restored?.tab === "following"),
  ).toBe(true);
});
it("扩展保存通知到达时保留编辑中的简介，取消后才重取最新资料", async () => {
  let invalidate: (() => void) | undefined;
  stubLoaders({
    properties: async () => ({
      CustomPropertiesSection: () => null,
      MyCustomPropertyValuesSection: ({ invalidateSelf }) => {
        invalidate ??= invalidateSelf;
        return <p>扩展已就绪</p>;
      },
    }),
  });
  history.replaceState(null, "", "#profile");
  let version = "原文";
  const calls = stubShellApi(
    {},
    {
      "GET /bff/v1/settings/access": () => ({ body: access }),
      "GET /bff/v1/settings/profile": () => ({
        body: {
          core: {
            status: "ready",
            description: version,
            canEditDescription: true,
          },
          affiliations: { status: "ready", teams: [], domains: [] },
          personalDefault: { status: "failed" },
        },
      }),
    },
  );
  await openShell();
  await screen.findByText("扩展已就绪");
  await userEvent.click(screen.getByText("编辑简介"));
  await userEvent.type(screen.getByRole("textbox"), "草稿");
  version = "新资料";
  expect(invalidate).toBeDefined();
  invalidate!();
  await userEvent.tab();
  expect(screen.getByRole("textbox")).toHaveValue("原文草稿");
  expect(
    calls.filter((c) => c.path.endsWith("/settings/profile")),
  ).toHaveLength(1);
  await userEvent.keyboard("{Escape}");
  expect(await screen.findByText("新资料")).toBeVisible();
  expect(
    calls.filter((c) => c.path.endsWith("/settings/profile")),
  ).toHaveLength(2);
});
for (const tab of ["owned", "following"] as const) {
  it.each(["允许", "拒绝", "核权失败", "更换实例"])(
    "切域恢复 " + tab + " 核权%s",
    async (mode) => {
      const identity = { loginInstance };
      const filters = { tab, keyword: "保留关键字", type: "table" };
      expect(rememberDomain(shellSession(identity), null, filters)).toBe(true);
      const panel = vi.fn(({ restored }: AssetProps) => (
        <p>{restored?.keyword}</p>
      ));
      stubLoaders({
        assets: async () => ({
          assetsSection: { section: "assets", component: panel },
        }),
      });
      const calls = stubShellApi(identity, {
        "GET /bff/v1/settings/access": () => {
          if (mode === "更换实例") identity.loginInstance = "b".repeat(64);
          if (mode === "核权失败")
            return { status: 503, body: { code: "settings.access_unknown" } };
          return {
            body: { ...access, assets: mode === "拒绝" ? "denied" : "visible" },
          };
        },
      });
      await openShell();
      await waitFor(() =>
        expect(calls.some((c) => c.path.endsWith("/settings/access"))).toBe(
          true,
        ),
      );
      if (mode === "允许") {
        await screen.findByText("保留关键字");
        expect(panel.mock.calls[0][0].restored).toEqual(filters);
      } else {
        await waitFor(() => expect(location.hash).toBe(""));
        expect(panel).not.toHaveBeenCalled();
      }
      expect(sessionStorage.getItem("settings.assetResume")).toBeNull();
    },
  );
}

it.each(["取消", "关闭", "子遮罩", "Esc"])(
  "领域选择%s 后丢弃修改并返回触发按钮",
  async (how) => {
    function Panel({ pickDomain }: AssetProps) {
      return <button onClick={() => void pickDomain()}>选域</button>;
    }
    stubLoaders({
      assets: async () => ({
        assetsSection: { section: "assets", component: Panel },
      }),
    });
    history.replaceState(null, "", "#assets");
    const calls = stubShellApi(
      { loginInstance },
      {
        "GET /bff/v1/settings/access": () => ({ body: access }),
        "GET /bff/v1/shell/domains": () => ({
          body: { domains: [{ name: "新域", fqn: "new", children: [] }] },
        }),
      },
    );
    await openShell();
    const trigger = await screen.findByText("选域");
    await userEvent.click(trigger);
    const modal = await screen.findByRole("dialog", { name: "选择当前领域" });
    await userEvent.click(await within(modal).findByText("新域"));
    expect(within(modal).getByRole("button", { name: "应用" })).toBeEnabled();
    if (how === "Esc") await userEvent.keyboard("{Escape}");
    else if (how === "子遮罩") await userEvent.click(modal.parentElement!);
    else
      await userEvent.click(within(modal).getByRole("button", { name: how }));
    await waitFor(() => expect(trigger).toHaveFocus());
    expect(location.hash).toBe("#assets");
    await userEvent.click(trigger);
    await screen.findByText("新域");
    expect(screen.getByRole("button", { name: "应用" })).toBeDisabled();
    expect(calls.some((c) => c.method === "PUT")).toBe(false);
  },
);

it("普通头像菜单切域不创建资产恢复意图", async () => {
  const replace = vi.spyOn(browser, "replace").mockImplementation(() => {});
  const domain = { name: "目标域", fqn: "destination", children: [] };
  stubShellApi(
    { loginInstance },
    {
      "GET /bff/v1/settings/access": () => ({ body: access }),
      "GET /bff/v1/shell/domains": () => ({ body: { domains: [domain] } }),
      "PUT /bff/v1/shell/domain": () => ({ body: { currentDomain: domain } }),
    },
  );
  await openShell();
  await userEvent.click(screen.getByLabelText(/当前账号：/));
  await userEvent.click(
    await screen.findByRole("menuitem", { name: /当前领域/ }),
  );
  await userEvent.click(await screen.findByText("目标域"));
  await userEvent.click(screen.getByRole("button", { name: "应用" }));
  await waitFor(() => expect(replace).toHaveBeenCalledTimes(1));
  expect(sessionStorage.getItem("settings.assetResume")).toBeNull();
});

it.each(["owned", "following"] as const)(
  "切域恢复 %s 时另一标签注销且未收到通知，强制复核拒绝伪造权限和旧选择",
  async (tab) => {
    const identity = { loginInstance: "a".repeat(64) };
    const current = shellSession(identity);
    expect(rememberDomain(current, null, { tab, keyword: "旧检索" })).toBe(
      true,
    );
    const key = "settings.assetResume";
    const saved = JSON.parse(sessionStorage.getItem(key)!);
    saved.access = { personal: "visible", assets: "visible" };
    saved.filters.page = 5;
    saved.filters.selected = "旧值";
    sessionStorage.setItem(key, JSON.stringify(saved));
    let expired = false;
    const calls = stubShellApi(identity, {
      "GET /bff/v1/shell/session": () =>
        expired
          ? { status: 401, body: { code: "auth.invalid_token" } }
          : { body: current },
      "GET /bff/v1/settings/access": () => {
        expired = true;
        return { body: { personal: "visible", assets: "visible" } };
      },
    });
    await openShell();
    await waitFor(() =>
      expect(
        calls.filter((c) => c.path === "/bff/v1/me").length,
      ).toBeGreaterThan(1),
    );
    expect(expired).toBe(true);
    expect(sessionStorage.getItem(key)).toBeNull();
    expect(calls.some((c) => c.path.includes("/my-data/"))).toBe(false);
    expect(screen.queryByDisplayValue("旧检索")).toBeNull();
    expect(location.hash).toBe("");
  },
);
