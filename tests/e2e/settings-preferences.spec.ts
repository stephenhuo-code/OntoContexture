import { test, expect } from "@playwright/test";
import { login, logout } from "./helpers/settings-login";
import { account, scheduled, changeDomain } from "./helpers/settings";
test.use({
  trace: "off",
  screenshot: "off",
  video: "off",
  ignoreHTTPSErrors: false,
});
test.skip(!scheduled, "045 偏好跨账号复验待预约");
test("同一浏览器两个主体刷新与断点隔离", async ({ page }) => {
  test.setTimeout(180000);
  const toggle = page.getByRole("switch", { name: "紧凑侧栏" });
  for (const [index, key] of ["MEMBER", "SECOND", "MEMBER"].entries()) {
    await login(page, key);
    await account(page, "设置");
    if (index === 0 && !(await toggle.isChecked())) await toggle.click();
    if (key === "SECOND") await expect(toggle).not.toBeChecked();
    await page.reload();
    await expect(toggle).toBeChecked({ checked: key === "MEMBER" });
    for (const width of [850, 851]) {
      await page.setViewportSize({ width, height: 800 });
      await expect(
        page.locator(".shell-sidebar .main-panel,.shell-sidebar .sub-panel"),
      ).toHaveCount(width === 851 && key === "SECOND" ? 1 : 0);
    }
    await page.keyboard.press("Escape");
    await logout(page);
  }
});
test("存储拒绝时开关仍即时生效并明确告知", async ({ page }) => {
  await login(page, "MEMBER");
  await account(page, "设置");
  await page.evaluate(() => {
    const write = Storage.prototype.setItem;
    Storage.prototype.setItem = function (key, value) {
      if (key.startsWith("settings.compact."))
        throw new DOMException("不可写", "SecurityError");
      write.call(this, key, value);
    };
  });
  const toggle = page.getByRole("switch");
  for (let i = 0; i < 2; i++) {
    const initial = await toggle.isChecked();
    await toggle.click();
    await expect(toggle).toBeChecked({ checked: !initial });
    await expect(page.getByText(/本次设置仅在当前页面生效/)).toBeVisible();
  }
});

test("紧凑偏好跨领域重载，主栏与二级栏不同时展开", async ({ page }) => {
  await login(page, "PREF_DOMAIN", "/assets");
  const toggle = page.getByRole("switch", { name: "紧凑侧栏" });
  await account(page, "设置");
  if (!(await toggle.isChecked())) await toggle.click();
  await expect(toggle).toBeChecked();
  await page.keyboard.press("Escape");
  await changeDomain(page);
  await account(page, "设置");
  await expect(toggle).toBeChecked();
  await page.keyboard.press("Escape");
  const panels = page.locator(
    ".shell-sidebar .main-panel,.shell-sidebar .sub-panel",
  );
  for (const width of [850, 851, 1280, 800]) {
    await page.setViewportSize({ width, height: 800 });
    await expect.poll(() => panels.count()).toBeLessThanOrEqual(1);
  }
});
