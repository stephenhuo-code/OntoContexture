// 共享窗口只读冒烟。独立于专用夹具，禁止录制、输出响应正文或错误详情。
import { chromium, expect } from "@playwright/test";
import * as helpers from "./helpers/login.ts";
import process from "node:process";
import console from "node:console";
import { URL } from "node:url";

const origin = "https://ctx.stephenwebsite.net";
if (
  process.env.CTX_E2E_BASE_URL !== origin ||
  process.env.CTX_045_SHARED_READ !== "1" ||
  process.env.DEBUG ||
  process.env.PWDEBUG
)
  throw Error("需要指定共享只读窗口并关闭调试");
const paths = [
  "settings/access",
  "settings/profile",
  "settings/permissions",
  "custom-properties/me/values",
  "members/users",
  "members/teams",
  "personas",
  "custom-properties/definitions/user",
  "my-data/stats",
  "my-data/search",
  "my-data/summary",
];
const browser = await chromium.launch();
try {
  for (const user of ["engineer1", "admin1"]) {
    const c = await browser.newContext({
      locale: "zh-CN",
      serviceWorkers: "block",
    });
    const p = await c.newPage();
    p.setDefaultTimeout(30000);
    let stage = "login",
      logged = false,
      blocked = 0;
    const report = (...args) => console.info(user, ...args);
    const bad = (step) => {
      report(step, "failed");
      process.exitCode = 1;
    };
    await c.route("**/*", (route) => {
      const req = route.request(),
        url = new URL(req.url());
      if (
        ["GET", "HEAD", "OPTIONS"].includes(req.method()) ||
        (req.method() === "POST" &&
          url.protocol === "https:" &&
          ((url.origin === origin && url.pathname === "/bff/v1/auth/logout") ||
            (stage === "assets" &&
              url.origin === origin &&
              ["/bff/v1/my-data/search", "/bff/v1/my-data/summary"].includes(
                url.pathname,
              )) ||
            (stage === "login" &&
              /\/realms\/[^/]+\/login-actions\/authenticate$/.test(
                url.pathname,
              ))))
      )
        return route.continue();
      report(stage, "blocked-request", req.method());
      blocked++;
      return route.abort();
    });
    p.on("pageerror", () => bad("pageerror"));
    p.on("response", (r) => {
      const path = new URL(r.url()).pathname;
      for (const key of paths)
        if (path === "/bff/v1/" + key) report(key, r.status());
      if (path.startsWith("/bff/v1/shell/navigation/"))
        report("navigation", r.status());
    });
    const panel = p.getByRole("dialog", { name: "设置", exact: true });
    const avatar = p.getByLabel(/当前账号：/);
    const enter = async (name) => {
      await avatar.click();
      await p.getByRole("menuitem", { name, exact: true }).click();
      await expect(panel).toBeVisible();
    };
    const button = (name) => panel.getByRole("button", { name, exact: true });
    try {
      const response = await helpers.login(p, user, "/home", {
        persona: "keep",
      });
      logged = response.status() === 200;
      await expect(avatar).toBeVisible();
      report(stage, response.status());
      stage = "profile";
      const values = p
        .waitForResponse(
          (r) =>
            new URL(r.url()).pathname === "/bff/v1/custom-properties/me/values",
        )
        .catch(() => null);
      await enter("个人资料");
      await expect(
        panel.getByRole("heading", { name: "基本信息" }),
      ).toBeVisible();
      const region = panel.getByRole("region", { name: "自定义属性" });
      await expect(region).toBeVisible();
      const status = (await values)?.status();
      if (!status) bad("extension-no-response");
      if (status >= 400) {
        await expect(region.getByRole("alert")).toBeVisible();
        bad("extension-read");
      }
      await expect(region.getByText("正在加载属性值…")).toHaveCount(0, {
        timeout: 15000,
      });
      report(
        stage,
        "ready",
        "extension-alert",
        await region.getByRole("alert").count(),
        "extension-empty",
        await region.getByText("暂无自定义属性", { exact: true }).isVisible(),
      );
      stage = "permissions";
      await button("查看权限").click();
      await expect(
        panel.getByRole("heading", { name: "权限", exact: true }),
      ).toBeVisible();
      await expect(
        panel.locator(".account-stats").getByText("角色总数"),
      ).toBeVisible({ timeout: 15000 });
      await p.keyboard.press("Escape");
      await expect(button("查看权限")).toBeVisible();
      await button("关闭").click();
      await expect(avatar).toBeFocused();
      report(stage, "return-ok");
      stage = "settings";
      await enter("设置");
      await expect(
        panel.getByRole("switch", { name: "紧凑侧栏" }),
      ).toBeVisible();
      report(stage, "ready");
      for (const key of [
        "navigation",
        "personas",
        "members",
        "properties",
        "assets",
      ]) {
        stage = key;
        const nav = panel.locator('[data-settings-focus="nav-' + key + '"]');
        if (!(await nav.count())) {
          if (user === "admin1" || !["navigation", "personas"].includes(key))
            bad(key);
          report(key, "hidden");
          continue;
        }
        if (user === "engineer1" && ["navigation", "personas"].includes(key)) {
          bad(key);
          continue;
        }
        const routeKey = {
          members: "members/users",
          personas: "personas",
          properties: "custom-properties/definitions/user",
          navigation: "shell/navigation/",
          assets: "my-data/search",
        }[key];
        const read = p
          .waitForResponse(
            (r) => new URL(r.url()).pathname.startsWith("/bff/v1/" + routeKey),
            { timeout: 18000 },
          )
          .catch(() => null);
        const stats =
          key === "assets"
            ? p
                .waitForResponse(
                  (r) => new URL(r.url()).pathname === "/bff/v1/my-data/stats",
                )
                .catch(() => null)
            : null;
        await nav.click();
        if (key === "members") {
          const cards = panel.getByRole("navigation", { name: "成员分类" });
          await expect(
            cards.getByRole("button", { name: "团队" }),
          ).toBeVisible();
          await cards.getByRole("button", { name: "用户" }).click();
        }
        if (key === "properties")
          await panel
            .getByRole("region", { name: "自定义属性" })
            .getByRole("button", { name: "用户", exact: true })
            .click();
        if ((await read)?.status() !== 200) bad(key + "-read");
        if (key === "assets") {
          const assets = p.getByRole("dialog", { name: "我的数据与关注" });
          await expect(
            assets.getByRole("tab", { name: "我的数据" }),
          ).toBeVisible();
          await expect(assets.getByRole("tab", { name: "关注" })).toBeVisible();
          if ((await stats)?.status() !== 200) bad("assets-stats");
          const summary = assets.getByRole("heading", {
            name: "资产信息",
            exact: true,
          });
          await expect(
            summary
              .or(assets.getByText("暂无记录", { exact: true }))
              .or(assets.getByRole("alert"))
              .first(),
          ).toBeVisible({ timeout: 18000 });
          if (await assets.getByRole("alert").count()) bad("assets-alert");
          report(key, "summary-visible", await summary.isVisible());
          report(
            key,
            "opened",
            "alerts",
            await assets.getByRole("alert").count(),
          );
          continue;
        }
        await expect(nav).toHaveAttribute("aria-current", "page");
        if (key === "members")
          await expect(
            panel.getByRole("table", { name: "用户列表" }),
          ).toBeVisible();
        if (key === "navigation")
          await expect(
            panel.getByRole("combobox", { name: "Persona" }),
          ).toBeVisible();
        if (key === "personas")
          await expect(
            panel.getByRole("searchbox", { name: "搜索 Persona" }),
          ).toBeVisible();
        report(
          key,
          "opened",
          "alerts",
          await panel.getByRole("alert").count(),
          "tabs",
          await panel.getByRole("tab").count(),
          "combobox",
          await panel.getByRole("combobox").count(),
        );
      }
    } catch {
      bad(stage);
    } finally {
      try {
        if (logged) {
          const close = p
            .getByRole("button", { name: "关闭", exact: true })
            .first();
          if (await close.isVisible()) await close.click();
          await helpers.logout(p);
          report("logout", "ok");
        }
      } catch {
        bad("logout");
      }
      report("blocked", blocked);
      if (blocked) process.exitCode = 1;
      await c.close();
    }
  }
} finally {
  await browser.close();
}
