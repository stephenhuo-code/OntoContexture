import { test, expect } from "@playwright/test";
import { login } from "./helpers/login";
import { account, fixture, scheduled } from "./helpers/settings";
test.skip(!scheduled, "045 隔离夹具待预约，未运行不计验收");
for (const role of ["ADMIN", "MEMBER"]) {
  test(role + " 从头像进入资料、权限及偏好，保留工作页面", async ({ page }) => {
    await login(page, fixture(role), "/assets");
    const snapshot = () =>
      page.evaluate(() => ({
        path: location.pathname + location.search,
        filters: Array.from(
          document.querySelectorAll<HTMLInputElement>(".shell-main input"),
        ).map((i) => [i.name, i.value, i.checked]),
        selected: Array.from(
          document.querySelectorAll(".shell-main [aria-selected=true]"),
        ).map((node) => node.textContent),
        scroll: Array.from(
          document.querySelectorAll(".shell-main,.shell-main *"),
        )
          .filter((node) => node.scrollHeight > node.clientHeight)
          .map((node) => node.scrollTop),
      }));
    for (const entry of ["个人资料", "设置"] as const) {
      const before = await snapshot();
      const panel = await account(page, entry);
      if (entry === "个人资料") {
        await panel.getByRole("button", { name: "查看权限" }).click();
        await expect(
          panel.getByRole("heading", { name: "权限", exact: true }),
        ).toBeVisible();
        await page.keyboard.press("Escape");
        await expect(
          panel.getByRole("heading", { name: "个人资料", exact: true }),
        ).toBeVisible();
      } else
        await expect(
          panel.getByRole("switch", { name: "紧凑侧栏" }),
        ).toBeVisible();
      await page.keyboard.press("Escape");
      await expect(page.getByLabel(/当前账号：/)).toBeFocused();
      expect(await snapshot()).toEqual(before);
    }
  });
}
test("仅织境管理员无本人 ViewAll，独立导航不携带其他入口", async ({ page }) => {
  await login(page, fixture("NAV_ONLY"));
  const panel = await account(page, "设置");
  await expect(
    panel.getByRole("heading", { name: "Persona 导航" }),
  ).toBeVisible();
  for (const key of [
    "profile",
    "permissions",
    "preferences",
    "members",
    "personas",
    "properties",
    "assets",
  ]) {
    await page.evaluate((section) => {
      location.hash = section;
    }, key);
    await expect(page.getByText("无权访问此分区")).toBeVisible();
    await expect(panel.getByRole("combobox")).toHaveCount(0);
    await expect(panel.getByRole("switch")).toHaveCount(0);
    await page.keyboard.press("Escape");
    await expect(panel).toHaveCount(0);
  }
});
