import { shellSession } from "../../../__tests__/shell-fixtures";
import {
  act,
  fireEvent,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { it, afterEach, expect, vi } from "vitest";
import { openShell, stubShellApi } from "../../../__tests__/shell-test-utils";
afterEach(() => {
  vi.unstubAllGlobals();
  history.replaceState(null, "", "/");
});
const digest = {
  status: "ready",
  totalRoles: 1,
  totalPolicies: 1,
  teamCount: 1,
  totalRules: 2,
  effectiveOperations: ["View"],
  deniedOperations: ["Delete"],
  grants: [
    {
      source: "teamPolicy",
      teamPath: [],
      role: null,
      policies: [
        {
          policy: { id: "p", name: "质量策略" },
          ruleCount: 2,
          allowedOperations: ["View"],
          deniedOperations: ["View"],
        },
      ],
    },
  ],
};
const membership = {
  status: "ready",
  teams: [{ name: "质量团队", id: "1" }],
  directRoles: [],
  inheritedRoles: [],
};
it("重新聚焦重核权限，摘要撤权和外层撤权分别清理", async () => {
  history.replaceState(null, "", "#permissions");
  let denied = false;
  let personal = "visible";
  stubShellApi(
    {},
    {
      "GET /bff/v1/settings/access": () => ({ body: { personal } }),
      "GET /bff/v1/settings/permissions": () => ({
        body: { membership, digest: denied ? { status: "denied" } : digest },
      }),
    },
  );
  await openShell();
  await screen.findByText(/质量策略/);
  const policy = screen.getByText(/质量策略/).closest("details")!;
  expect(within(policy).getByLabelText("拒绝的操作")).toHaveTextContent("View");
  expect(within(policy).getByLabelText("允许的操作")).toHaveTextContent("View");
  denied = true;
  fireEvent.focus(window);
  await screen.findByText("无权查看权限摘要");
  expect(screen.queryByText(/质量策略/)).toBeNull();
  expect(screen.getByText("质量团队")).toBeVisible();
  personal = "denied";
  fireEvent.focus(window);
  await screen.findByText(/无权访问/);
  expect(screen.queryByText("质量团队")).toBeNull();
});
it("成员待配置不影响独立摘要，摘要失败可重试", async () => {
  history.replaceState(null, "", "#permissions");
  let failed = true;
  stubShellApi(
    {},
    {
      "GET /bff/v1/settings/access": () => ({ body: { personal: "visible" } }),
      "GET /bff/v1/settings/permissions": () => ({
        body: {
          membership: { status: "unconfigured" },
          digest: failed ? { status: "failed" } : digest,
        },
      }),
    },
  );
  await openShell();
  await screen.findByText(/成员关系待配置/);
  failed = false;
  await userEvent.click(screen.getByRole("button", { name: "重试" }));
  await screen.findByText(/质量策略/);
  expect(screen.getByText("按角色去重")).toBeVisible();
  expect(screen.getByText("涉及的团队")).toBeVisible();
});

it("逐条区分直接、团队角色和团队策略，移除后不留旧来源", async () => {
  history.replaceState(null, "", "#permissions");
  let removed = false;
  const role = { name: "审核", id: "2" };
  const grants = ["direct", "teamRole", "teamPolicy"].map((source) => ({
    ...digest.grants[0],
    source,
    teamPath: source === "direct" ? [] : membership.teams,
    role: source === "teamPolicy" ? null : role,
  }));
  stubShellApi(
    {},
    {
      "GET /bff/v1/settings/access": () => ({ body: { personal: "visible" } }),
      "GET /bff/v1/settings/permissions": () => ({
        body: removed
          ? {
              membership: { ...membership, teams: [] },
              digest: {
                status: "ready",
                grants: [],
                totalRoles: 0,
                totalRules: 0,
                totalPolicies: 0,
                teamCount: 0,
                effectiveOperations: [],
                deniedOperations: [],
              },
            }
          : { membership, digest: { ...digest, grants } },
      }),
    },
  );
  await openShell();
  await screen.findByText("直接角色 / 审核");
  expect(screen.getByText("团队继承角色 / 质量团队 / 审核")).toBeVisible();
  expect(screen.getByText("团队策略 / 质量团队")).toBeVisible();
  removed = true;
  fireEvent.focus(window);
  await screen.findByText("暂无授权路径");
  expect(screen.queryByText(/审核|质量策略|质量团队/)).toBeNull();
});

it("完整失败后重试，两块分别报错且无旧统计", async () => {
  history.replaceState(null, "", "#permissions");
  let failed = true;
  stubShellApi(
    {},
    {
      "GET /bff/v1/settings/access": () => ({ body: { personal: "visible" } }),
      "GET /bff/v1/settings/permissions": () =>
        failed
          ? { status: 503, body: {} }
          : {
              body: {
                membership: { status: "failed" },
                digest: { status: "failed" },
              },
            },
    },
  );
  await openShell();
  await screen.findByText(/加载失败/);
  failed = false;
  await userEvent.click(screen.getByText("重试"));
  await screen.findByText(/成员关系读取失败/);
  expect(screen.getByText(/权限摘要读取失败/)).toBeVisible();
  expect(
    screen.queryByText(/角色总数|条规则|未分配直接角色|暂无团队授权路径/),
  ).toBeNull();
});

it("切换登录实例时取消在途权限摘要，迟到内容不能重新显示", async () => {
  history.replaceState(null, "", "#permissions");
  const identity = { loginInstance: "a".repeat(64) };
  stubShellApi(identity, {
    "GET /bff/v1/settings/access": () => ({ body: { personal: "visible" } }),
  });
  const original = fetch;
  let release!: (value: Response) => void;
  let active: AbortSignal | undefined;
  const pending = new Promise<Response>((resolve) => {
    release = resolve;
  });
  vi.stubGlobal("fetch", (req: Request) => {
    if (!req.url.endsWith("/settings/permissions")) return original(req);
    active = req.signal;
    return pending;
  });
  await openShell();
  await waitFor(() => expect(active).toBeDefined());
  identity.loginInstance = "b".repeat(64);
  fireEvent.focus(window);
  await waitFor(() => expect(active?.aborted).toBe(true));
  await act(async () => {
    release(Response.json({ membership, digest }));
    await pending;
  });
  expect(location.hash).toBe("");
  expect(screen.queryByText(/质量策略|质量团队/)).toBeNull();
});

it("浏览器改用另一账号时不将原权限返回栈或摘要带给新主体", async () => {
  history.replaceState(null, "", "#permissions");
  const identity = shellSession({ loginInstance: "a".repeat(64) });
  const calls = stubShellApi(identity, {
    "GET /bff/v1/settings/access": () => ({ body: { personal: "visible" } }),
    "GET /bff/v1/settings/permissions": () => ({
      body: { membership, digest },
    }),
  });
  await openShell();
  await screen.findByText(/质量策略/);
  identity.user = { ...identity.user, user_id: "different-subject" };
  identity.loginInstance = "b".repeat(64);
  fireEvent.focus(window);
  await waitFor(() => expect(location.hash).toBe(""));
  expect(screen.queryByText(/质量策略|质量团队/)).toBeNull();
  expect(
    calls.filter((c) => c.path.endsWith("/settings/permissions")),
  ).toHaveLength(1);
});

it("设置图标位于正文和导航，四区分别展示成员、统计和可折叠的授权路径", async () => {
  history.replaceState(null, "", "#permissions");
  stubShellApi(
    {},
    {
      "GET /bff/v1/settings/access": () => ({ body: { personal: "visible" } }),
      "GET /bff/v1/settings/permissions": () => ({
        body: { membership, digest },
      }),
    },
  );
  await openShell();
  await screen.findByText(/质量策略/);
  const nav = screen.getByRole("navigation", { name: "设置分区" });
  expect(
    nav.querySelector('strong svg[data-icon="menu-gear"] path'),
  ).toBeTruthy();
  for (const button of nav.querySelectorAll("button:not(.account-mobile)"))
    expect(button.querySelector('svg[aria-hidden="true"] path')).toBeTruthy();
  expect(
    screen
      .getByRole("heading", { name: "权限", level: 2 })
      .querySelector('svg[data-icon="govern"] path'),
  ).toBeTruthy();
  for (const name of ["成员资格", "权限摘要", "直接角色", "团队权限"])
    expect(screen.getByRole("heading", { name, level: 3 })).toBeVisible();
  expect(screen.getByText("未分配直接角色")).toBeVisible();
  expect(screen.getByText("角色总数")).toBeVisible();
  expect(screen.getByText("Delete")).toBeVisible();
  const policy = screen.getByText(/质量策略/).closest("summary")!;
  expect(policy).toHaveTextContent("2 条规则");
  const allowed = within(policy.parentElement!).getByLabelText("允许的操作");
  expect(allowed).toBeVisible();
  await userEvent.click(policy);
  expect(allowed).not.toBeVisible();
  await userEvent.click(policy);
  expect(allowed).toBeVisible();
  await userEvent.click(within(nav).getByRole("button", { name: "个人资料" }));
  expect(
    (
      await screen.findByRole("heading", { name: "个人资料", level: 2 })
    ).querySelector('svg[data-icon="user"] path'),
  ).toBeTruthy();
});
