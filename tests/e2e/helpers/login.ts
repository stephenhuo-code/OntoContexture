import { expect, type Page } from "@playwright/test";
export const APP_ORIGIN =
  process.env.CTX_E2E_BASE_URL ?? "http://localhost:8080";

export async function keycloakLogin(
  page: Page,
  username: string,
  password = username,
) {
  await expect(
    page.locator("#username:visible, #password:visible").first(),
  ).toBeVisible();
  const usernameField = page.locator("#username");
  if (await usernameField.isVisible()) {
    if (await usernameField.isEditable()) await usernameField.fill(username);
    else await expect(usernameField).toHaveValue(username);
  }
  const passwordField = page.locator("#password");
  if (!(await passwordField.isVisible()))
    await page
      .locator("input[type=submit],button[type=submit]")
      .first()
      .click();
  await passwordField.fill(password);
  await page.locator("input[type=submit],button[type=submit]").first().click();
}

/**
 * 等外壳加载完成（042）。持有多个 Persona 且无默认的账号会弹出模态的首次选择框（FR-032），
 * 默认点“稍后”关闭（只记在本会话，不写 OM），使依赖外壳的用例不受测试账号 Persona 状态影响；
 * 专门验证首次选择的用例传 persona: "keep"。
 */
export async function enterShell(
  page: Page,
  { persona = "later" }: { persona?: "later" | "keep" } = {},
) {
  const dialog = page.getByRole("dialog", { name: "选择你的 Persona" });
  const card = page.getByLabel(/当前账号：/);
  await expect(dialog.or(card).first()).toBeVisible({ timeout: 30_000 });
  if (persona === "later" && (await dialog.isVisible())) {
    await dialog.getByRole("button", { name: "稍后", exact: true }).click();
    await expect(dialog).toHaveCount(0);
  }
}

/** 042：“退出”在用户菜单中（FR-028） */
export async function logout(page: Page) {
  await page.getByLabel(/当前账号：/).click();
  await page.getByRole("menuitem", { name: "退出", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "使用企业账号登录", exact: true }),
  ).toBeVisible();
}

/** 同一 BrowserContext 经已注册的 8080 回调登录；不导出 Cookie 或 token。 */
export async function login(
  page: Page,
  username = "engineer1",
  target = "/home",
  {
    password = username,
    persona = "later",
  }: { password?: string; persona?: "later" | "keep" } = {},
) {
  await page.goto(APP_ORIGIN + target);
  await expect(
    page.getByRole("button", { name: "使用企业账号登录", exact: true }),
  ).toBeVisible();
  const me = page.waitForResponse(
    (r) =>
      new URL(r.url()).pathname === "/bff/v1/me" &&
      [200, 403].includes(r.status()),
  );
  await page
    .getByRole("button", { name: "使用企业账号登录", exact: true })
    .click();
  await keycloakLogin(page, username, password);
  const response = await me;
  await page.waitForURL(
    (url) => url.origin === APP_ORIGIN && !url.pathname.startsWith("/bff/"),
  );
  if (response.status() === 200) await enterShell(page, { persona });
  return response;
}
