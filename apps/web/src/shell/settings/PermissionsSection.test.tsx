import { fireEvent, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { it, afterEach, expect, vi } from "vitest";
import { openShell, stubShellApi } from "../../__tests__/shell-test-utils";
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
      source: "团队",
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
  expect(screen.getByText(/^拒绝 View/)).toBeVisible();
  expect(screen.getByText(/^允许 View/)).toBeVisible();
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
});
