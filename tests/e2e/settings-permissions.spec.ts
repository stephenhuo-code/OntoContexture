import { test, expect } from "@playwright/test";
import { login } from "./helpers/login";
import { account, fixture, scheduled } from "./helpers/settings";
import type { SettingsPermissions } from "../../packages/ts-api/src/index";
test.skip(!scheduled, "045 权限来源专用夹具待预约");
test("直接与继承来源、返回和直接链接对应同一份本人授权", async ({ page }) => {
  await login(page, fixture("GRANTS"));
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
    await expect(panel).toContainText("策略 " + digest.totalPolicies);
    await page.keyboard.press("Escape");
    if (route === "返回栈")
      await expect(
        panel.getByRole("button", { name: "查看权限" }),
      ).toBeVisible();
    else await expect(panel).toHaveCount(0);
  }
});
