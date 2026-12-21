import { test, expect } from "@playwright/test";
import { login } from "./helpers/settings-login";
import { account, scheduled, waitForAccess } from "./helpers/settings";
import type { SettingsPermissions } from "../../packages/ts-api/src/index";
test.use({
  trace: "off",
  screenshot: "off",
  video: "off",
  ignoreHTTPSErrors: false,
});
test.skip(!scheduled, "045 权限来源专用夹具待预约");
test("直接与继承来源、返回和直接链接对应同一份本人授权", async ({ page }) => {
  await login(page, "GRANTS");
  const panel = await account(page, "个人资料");
  for (const route of ["返回栈", "直达"]) {
    const read = page.waitForResponse((r) =>
      r.url().endsWith("/bff/v1/settings/permissions"),
    );
    if (route === "直达")
      await page.evaluate(() => {
        location.hash = "permissions";
      });
    else await panel.getByRole("button", { name: "查看权限" }).click();
    const response = await read;
    expect(response.status()).toBe(200);
    const { digest, membership } =
      (await response.json()) as SettingsPermissions;
    if (digest.status !== "ready" || membership.status !== "ready")
      throw Error("需要直接与继承授权均可读的夹具");
    expect(membership.directRoles.length).toBeGreaterThan(0);
    expect(membership.inheritedRoles.length).toBeGreaterThan(0);
    for (const role of [
      ...membership.directRoles,
      ...membership.inheritedRoles,
    ]) {
      await expect(panel).toContainText(
        role.displayName || role.name || role.id,
      );
    }
    for (const grant of digest.grants) {
      for (const { policy } of grant.policies)
        await expect(panel).toContainText(
          policy.displayName || policy.name || policy.id,
        );
    }
    await expect(
      panel
        .locator(".account-stats > div")
        .filter({ hasText: "策略" })
        .locator("strong"),
    ).toHaveText(String(digest.totalPolicies));
    await page.keyboard.press("Escape");
    if (route === "返回栈")
      await expect(
        panel.getByRole("button", { name: "查看权限" }),
      ).toBeVisible();
    else await expect(panel).toHaveCount(0);
  }
});

test("撤销本人权限后清空摘要与来源，返回不复用旧授权，恢复后重取", async ({
  page,
}) => {
  test.setTimeout(180000);
  await login(page, "GRANTS_REVOKE");
  const panel = await account(page, "个人资料");
  const previous = page.waitForResponse((r) =>
    r.url().endsWith("/settings/permissions"),
  );
  await panel.getByRole("button", { name: "查看权限" }).click();
  const old = (await (await previous).json()) as SettingsPermissions;
  if (old.membership.status !== "ready" || old.digest.status !== "ready")
    throw Error("缺少撤销前的完整授权");
  const roles = [
    ...old.membership.directRoles,
    ...old.membership.inheritedRoles,
  ].map((r) => r.displayName || r.name || r.id);
  expect(roles.length).toBeGreaterThan(0);
  await expect(
    panel
      .locator(".account-stats > div")
      .filter({ hasText: "策略" })
      .locator("strong"),
  ).toHaveText(String(old.digest.totalPolicies));
  for (const role of roles) await expect(panel).toContainText(role);
  await waitForAccess(page, "撤销 GRANTS_REVOKE 本人 ViewAll", "denied");
  await expect(panel).toContainText("无权访问此分区");
  await expect(panel).not.toContainText(/角色总数|条规则|策略 \d|团队 \d/);
  for (const role of roles) await expect(panel).not.toContainText(role);
  await page.keyboard.press("Escape");
  await expect(panel).toHaveCount(0);
  await page.goBack();
  await expect(page.getByText(/角色总数|条规则/)).toHaveCount(0);
  await page.goto("/home#permissions");
  await expect(panel).toContainText("无权访问此分区");
  const again = page.waitForResponse(
    (r) => r.url().endsWith("/settings/permissions") && r.status() === 200,
    { timeout: 70000 },
  );
  await waitForAccess(
    page,
    "恢复 GRANTS_REVOKE 本人 ViewAll 并替换旧角色",
    "visible",
  );
  const next = (await (await again).json()) as SettingsPermissions;
  if (next.digest.status !== "ready" || next.membership.status !== "ready")
    throw Error("未恢复权限读取");
  expect(next.membership).not.toEqual(old.membership);
  await expect(
    panel
      .locator(".account-stats > div")
      .filter({ hasText: "策略" })
      .locator("strong"),
  ).toHaveText(String(next.digest.totalPolicies));
  for (const role of roles) await expect(panel).not.toContainText(role);
});
