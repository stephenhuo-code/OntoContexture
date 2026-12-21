// 仅限已预约的共享演示站点。无 Playwright 录制，不导出响应、异常正文或会话。
import { chromium, expect } from "@playwright/test";
import console from "node:console";
import { randomUUID } from "node:crypto";
import process from "node:process";
import { URL } from "node:url";
import { APP_ORIGIN, login, logout } from "./helpers/login.ts";

if (
  process.env.CTX_E2E_049_SHARED_READ !== "1" ||
  APP_ORIGIN !== "https://ctx.stephenwebsite.net" ||
  process.env.DEBUG ||
  process.env.PWDEBUG
) {
  throw Error("需要确认 049 共享只读窗口、指定站点及关闭调试");
}
const root = "/bff/v1/custom-properties/";
async function smoke(browser, user) {
  const context = await browser.newContext({
    locale: "zh-CN",
    serviceWorkers: "block",
  });
  const page = await context.newPage();
  page.setDefaultTimeout(30000);
  const dialog = page.getByRole("dialog", { name: "设置", exact: true });
  const section = dialog.getByRole("region", { name: "自定义属性" });
  let stage = "login",
    authenticated = false,
    blocked = false,
    errors = 0,
    calls = 0;
  page.on("pageerror", () => {
    errors++;
  });
  await context.route(APP_ORIGIN + "/bff/**", (route) => {
    const req = route.request(),
      path = new URL(req.url()).pathname;
    if (
      !["GET", "HEAD"].includes(req.method()) &&
      !(
        stage === "logout" &&
        req.method() === "POST" &&
        path === "/bff/v1/auth/logout"
      )
    ) {
      blocked = true;
      return route.abort();
    }
    if (path.startsWith(root)) calls++;
    return route.continue();
  });
  async function closePanel() {
    if (await dialog.isVisible()) {
      await dialog.getByRole("button", { name: "关闭", exact: true }).click();
      await dialog.waitFor({ state: "hidden" });
    }
  }
  async function read(path, action) {
    stage = path;
    const [response] = await Promise.all([
      page.waitForResponse(
        (r) =>
          r.url() === APP_ORIGIN + root + path &&
          r.request().method() === "GET",
      ),
      action(),
    ]);
    const body = await response.json();
    const count = Array.isArray(body.items) ? body.items.length : -1;
    console.log(
      user,
      path,
      response.status(),
      count,
      body.code === "properties.invalid_response" ? "invalid_response" : "",
    );
    expect(response.status()).toBe(200);
    expect(response.headers()["cache-control"]).toContain("no-store");
    expect(count).toBeGreaterThanOrEqual(0);
    expect(body.revision === undefined).toBe(true);
    if (path === "me/values")
      expect(body.items.every((row) => row.editable === false)).toBe(true);
    else {
      expect(body.category === path.split("/")[1]).toBe(true);
      expect(body.canCreate === false && body.canEdit === false).toBe(true);
    }
    const rows =
      path === "me/values"
        ? section.getByRole("listitem")
        : section.locator("tbody tr[data-property]");
    await expect(section).toBeVisible();
    await expect(
      section.getByText(
        path === "me/values" ? "暂无自定义属性" : "未找到自定义属性",
        { exact: true },
      ),
    ).toHaveCount(count ? 0 : 1);
    await expect(rows).toHaveCount(count);
    await expect(rows.filter({ hasText: "只读" })).toHaveCount(count);
    await expect(section.getByRole("alert")).toHaveCount(0);
    await expect(
      section.getByRole("button", { name: /新增|编辑|删除/ }),
    ).toHaveCount(0);
    if (count && path.startsWith("definitions/")) {
      await section.getByRole("searchbox").fill("049-no-match-" + randomUUID());
      await expect(rows).toHaveCount(0);
      await section.getByRole("button", { name: "清除筛选" }).click();
      await expect(rows).toHaveCount(count);
    }
  }
  async function menu(name) {
    await page.getByLabel(/当前账号：/).click();
    await page.getByRole("menuitem", { name, exact: true }).click();
  }
  try {
    const me = await login(page, user);
    authenticated = me.status() === 200;
    expect(authenticated).toBe(true);
    await menu("设置");
    await dialog
      .getByRole("navigation", { name: "设置分区" })
      .getByRole("button", { name: "自定义属性", exact: true })
      .click();
    await expect(section.getByText("数据资产")).toBeVisible();
    expect(calls).toBe(0);
    for (const [category, name] of [
      ["user", "用户"],
      ["table", "表"],
      ["glossaryTerm", "术语"],
    ]) {
      await read("definitions/" + category, () =>
        section.getByRole("button", { name, exact: true }).click(),
      );
      await section.getByRole("button", { name: "返回分类" }).click();
    }
    await closePanel();
    expect(calls).toBe(3);
    for (const target of ["glossary", "glossaryTerm"]) {
      stage = "creation/" + target;
      const response = await page.request.get(APP_ORIGIN + root + stage, {
        maxRedirects: 0,
      });
      const body = await response.json();
      console.log(
        user,
        stage,
        response.status(),
        Array.isArray(body.items) ? body.items.length : -1,
      );
      expect(response.headers()["cache-control"]).toContain("no-store");
      if (response.status() === 403) {
        expect(body.items === undefined).toBe(true);
      } else {
        expect(response.status()).toBe(200);
        expect(body.target === target && Array.isArray(body.items)).toBe(true);
      }
    }
    await read("me/values", () => menu("个人资料"));
    await closePanel();
    expect(calls).toBe(4);
    expect(errors).toBe(0);
    expect(blocked).toBe(false);
    console.log(user, "只读页面通过");
  } catch {
    console.log(user, "未通过", stage);
    process.exitCode = 1;
  } finally {
    stage = "logout";
    if (authenticated) {
      try {
        await closePanel();
        await logout(page);
        console.log(user, "已退出");
      } catch {
        console.log(user, "退出未确认");
        process.exitCode = 1;
      }
    }
    await context.close();
  }
}
async function main() {
  const browser = await chromium.launch();
  try {
    for (const user of ["engineer1", "admin1"]) await smoke(browser, user);
  } finally {
    await browser.close();
  }
}
await main().catch(() => {
  console.log("浏览器检查未完成");
  process.exitCode = 1;
});
