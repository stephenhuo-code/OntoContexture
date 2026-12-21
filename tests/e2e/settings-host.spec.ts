import { test, expect } from "@playwright/test";
import { login } from "./helpers/settings-login";
import { account, scheduled } from "./helpers/settings";
test.use({
  trace: "off",
  screenshot: "off",
  video: "off",
  ignoreHTTPSErrors: false,
});
test.skip(!scheduled, "045 隔离夹具待预约，未运行不计验收");
for (const role of ["ADMIN", "MEMBER"]) {
  test(role + " 从头像进入资料、权限及偏好，保留工作页面", async ({ page }) => {
    await login(page, role, "/assets");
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
  await login(page, "NAV_ONLY");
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

test("头像菜单键盘逐层退出，首次服务端退出失败重试后才结束会话", async ({
  page,
}) => {
  await login(page, "LOGOUT_RETRY");
  const avatar = page.getByLabel(/当前账号：/);
  await avatar.focus();
  await page.keyboard.press("Enter");
  const row = page.getByRole("menuitem", { name: /当前 Persona/ });
  await row.focus();
  await row.press("Enter");
  await expect(page.getByRole("menuitemradio").first()).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(row).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(avatar).toBeFocused();
  await avatar.press("Enter");
  const quit = page.getByRole("menuitem", { name: "退出", exact: true });
  for (const first of [true, false]) {
    const reply = page.waitForResponse((r) =>
      r.url().endsWith("/bff/v1/auth/logout"),
    );
    await quit.press("Enter");
    const response = await reply;
    if (first) {
      expect(response.status()).toBeGreaterThanOrEqual(500);
      await expect(page.getByText("退出未完成，请重试。")).toBeVisible();
      await expect(quit).toBeEnabled();
    } else {
      expect(response.ok()).toBe(true);
      await expect(
        page.getByRole("button", { name: "使用企业账号登录" }),
      ).toBeVisible();
    }
  }
});

test("独立导航读取获准但本人 OM 写入被拒时不误报，保留原稿", async ({
  page,
}) => {
  test.skip(
    process.env.CTX_E2E_045_NAV_DENY !== "1",
    "需隔离只读目标与写拒绝验证授权",
  );
  await login(page, "NAV_READ");
  const list = page.waitForResponse((r) => r.url().endsWith("/shell/personas"));
  const panel = await account(page, "设置");
  const catalog = await (await list).json();
  const matches = catalog.personas.filter(
    (p: { fqn: string }) => p.fqn === "t045-nav-denied",
  );
  expect(matches).toHaveLength(1);
  const id = matches[0].id;
  expect(id).toMatch(/^[a-f0-9-]{36}$/i);
  const picker = panel.getByRole("combobox", { name: "Persona" });
  await expect(picker).toHaveValue(id);
  await expect(panel.getByText("使用默认导航")).toBeVisible();
  const down = panel.getByRole("button", { name: "下移 首页" });
  await down.click();
  const save = panel.getByRole("button", { name: "保存", exact: true });
  const rejected = page.waitForResponse(
    (r) =>
      r.url().endsWith("/shell/navigation/" + id) &&
      r.request().method() === "PUT",
  );
  await save.click();
  expect((await rejected).status()).toBe(403);
  await expect(panel.getByRole("alert")).toContainText("没有执行此操作的权限");
  await expect(panel.locator("li[data-item]").nth(1)).toHaveAttribute(
    "data-item",
    "home",
  );
  await expect(panel.getByRole("button", { name: "上移 首页" })).toBeDisabled();
  await expect(panel.locator("fieldset")).toBeVisible();
  await expect(save).toHaveCount(0);
  await expect(page.getByText(/^已保存/)).toHaveCount(0);
});
