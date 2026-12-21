import { test, expect, type Page } from "@playwright/test";
import { login, logout, APP_ORIGIN } from "./helpers/login";
import { account } from "./helpers/settings";
import { button, read, root } from "./helpers/personas";
import { verifyPage, verifyState } from "./helpers/persona-preflight";

test.use({
  trace: "off",
  video: "off",
  screenshot: "off",
  ignoreHTTPSErrors: false,
  serviceWorkers: "block",
});
test.skip(process.env.CTX_E2E_046_READ !== "1", "仅限预约的只读窗口");
async function scan(page: Page, limit: number) {
  const rows = new Map<string, boolean>(),
    seen = new Set<string>();
  const query = new URLSearchParams({ limit: String(limit) });
  for (;;) {
    const data = await read<Record<string, unknown>>(page, root + "?" + query);
    const next = verifyPage(data, rows, seen);
    if (!next) return rows;
    query.set("after", next);
  }
}
test("046 现场只读准入、目录与默认核对", async ({ page }) => {
  const role = process.env.CTX_E2E_046_ROLE;
  const actor = process.env.CTX_E2E_046_USER;
  const password = process.env.CTX_E2E_046_PASSWORD;
  if (
    !role ||
    ![
      "dual",
      "om",
      "platform",
      "platform-limited",
      "member",
      "revoked",
    ].includes(role) ||
    !actor ||
    !password ||
    new URL(APP_ORIGIN).protocol !== "https:" ||
    new URL(APP_ORIGIN).origin !== APP_ORIGIN
  )
    throw Error("缺少预约角色、独立身份或 HTTPS 入口");
  const manage = role === "dual" || role === "om";
  const nav = role === "dual" || role.startsWith("platform");
  let attempted = false;
  await page.route("**/bff/v1/personas**", (route) => {
    if (route.request().method() === "GET") return route.continue();
    attempted = true;
    return route.abort();
  });
  const auth = await login(page, actor, "/home", { password });
  expect(auth.status()).toBe(200);
  try {
    const access = await read<Record<string, string>>(
      page,
      "/bff/v1/settings/access",
    );
    expect(access.personas).toBe(manage ? "visible" : "denied");
    expect(access.navigation).toBe(nav ? "visible" : "denied");
    const panel = await account(page, "设置");
    await expect(button(panel, "Persona 管理")).toHaveCount(Number(manage));
    await expect(button(panel, "Persona 导航")).toHaveCount(Number(nav));
    if (!manage) {
      for (const path of [root, root + "/system-default"])
        expect(
          (await page.request.get(path, { maxRedirects: 0 })).status(),
        ).toBe(403);
    } else {
      await button(panel, "Persona 管理").click();
      await expect(button(panel, "新建 Persona")).toBeDisabled();
      const first = await scan(page, 20);
      const second = await scan(page, 100);
      verifyState(first, second, await read(page, root + "/system-default"));
      const key = first.keys().next().value;
      if (key) {
        const item = await read<Record<string, unknown>>(
          page,
          root + "/" + key,
        );
        expect(
          item.type === "persona" &&
            item.id === key &&
            item.systemDefault === first.get(key),
        ).toBe(true);
        expect(item.canEdit === false && item.canManageMembers === false).toBe(
          true,
        );
        await expect(panel.locator(".cp-row").first()).toBeVisible();
      } else await expect(panel.getByText("暂无 Persona")).toBeVisible();
      console.info("046 目录核对条数", first.size);
    }
    expect(attempted).toBe(false);
  } finally {
    const dialog = page.getByRole("dialog", { name: "设置", exact: true });
    if (await dialog.isVisible()) await button(dialog, "关闭").click();
    await logout(page);
  }
});
