import process from "node:process";
import console from "node:console";

// One approved, read-only shared-site window. No Playwright artifacts or raw errors.
if (process.env.CTX_E2E_046_SHARED_READ !== "1") {
  console.info("046 shared read disabled");
  process.exit(0);
}
const origin = "https://ctx.stephenwebsite.net";
process.env.CTX_E2E_BASE_URL = origin;
process.env.DEBUG = "";
process.env.PWDEBUG = "0";
const { chromium, expect } = await import("@playwright/test");
const { login, logout } = await import("./helpers/login.ts");
const { account } = await import("./helpers/settings.ts");
const { verifyPage, verifyState } =
  await import("./helpers/persona-preflight.ts");
const root = origin + "/bff/v1/personas";
const browser = await chromium.launch();
try {
  for (const admin of [true, false]) {
    const ctx = await browser.newContext({ serviceWorkers: "block" });
    const page = await ctx.newPage();
    page.setDefaultTimeout(12000);
    const result = {
      role: admin ? "admin" : "ordinary",
      stage: "login",
      blocked: 0,
    };
    await ctx.route("**/bff/**", (route) => {
      const req = route.request();
      if (
        ["GET", "HEAD", "OPTIONS"].includes(req.method()) ||
        (req.method() === "POST" &&
          req.url() === origin + "/bff/v1/auth/logout")
      )
        return route.continue();
      result.blocked++;
      return route.abort();
    });
    try {
      const auth = await login(page, admin ? "admin1" : "engineer1", "/home", {
        persona: "keep",
      });
      expect(auth.status()).toBe(200);
      result.stage = "directory";
      const get = (url) =>
        page.request.get(url, { maxRedirects: 0, timeout: 12000 });
      const catalog = await get(root);
      const defaults = await get(root + "/system-default");
      result.read = [catalog.status(), defaults.status()];
      expect(result.read).toEqual(admin ? [200, 200] : [403, 403]);
      const rows = new Map();
      if (admin) {
        expect(
          verifyPage(await catalog.json(), rows, new Set()),
        ).toBeUndefined();
        result.count = rows.size;
      }
      result.stage = "settings";
      const panel = await account(page, "设置");
      const button = (name) => panel.getByRole("button", { name, exact: true });
      for (const name of ["Persona 管理", "Persona 导航"]) {
        await expect(button(name)).toHaveCount(Number(admin));
        if (admin) await expect(button(name)).toBeVisible();
      }
      result.entries = true;
      if (admin) {
        result.stage = "management";
        const response = page.waitForResponse(
          (r) =>
            r.url().split("?")[0] === root && r.request().method() === "GET",
        );
        const [list] = await Promise.all([
          response,
          button("Persona 管理").click(),
        ]);
        expect(list.status()).toBe(200);
        const actual = new Map();
        expect(
          verifyPage(await list.json(), actual, new Set()),
        ).toBeUndefined();
        verifyState(rows, actual, await defaults.json());
        result.consistent = true;
        await expect(button("新建 Persona")).toBeDisabled();
        const items = panel.locator("button.cp-row");
        await expect(items).toHaveCount(rows.size);
        await expect(items.first()).toBeVisible();
        result.stage = "detail";
        await items.first().click();
        for (const name of ["编辑", "管理成员", /^(设为默认|取消默认)$/])
          await expect(button(name)).toBeDisabled();
        result.disabled = true;
      }
      result.stage = "done";
    } catch {
      process.exitCode = 1;
    } finally {
      try {
        const close = page
          .getByRole("dialog", { name: "设置", exact: true })
          .getByRole("button", { name: "关闭", exact: true });
        if (await close.isVisible()) await close.click();
        await logout(page);
        result.logout = true;
      } catch {
        result.logout = false;
        process.exitCode = 1;
      }
      await ctx.close();
      if (result.blocked) process.exitCode = 1;
      console.info(JSON.stringify(result));
    }
  }
} finally {
  await browser.close();
}
