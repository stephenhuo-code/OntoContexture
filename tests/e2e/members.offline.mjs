import { URL } from "node:url";
import console from "node:console";
// 纯离线对照。仅通过 Playwright 路由提供本地文件和内存夹具，无监听端口。
import { chromium, expect } from "@playwright/test";
import { shellSession } from "../../apps/web/src/__tests__/shell-fixtures.ts";

const origin = "https://members.invalid";
const browser = await chromium.launch();
const user = {
  type: "user",
  id: "00000000-0000-4000-8000-000000000001",
  name: "offline-047",
};
const ready = (value) => ({ state: "ready", value });
const empty = ready({ direct: [], inherited: [] });
const session = shellSession({ loginInstance: "a".repeat(64) });
const root = "/bff/v1/members";
try {
  for (const width of [390, 1280]) {
    const context = await browser.newContext({
      offline: true,
      serviceWorkers: "block",
      viewport: { width, height: 820 },
    });
    const page = await context.newPage();
    page.setDefaultTimeout(5000);
    const cases = [
      ["joint", "specs/phase2-prototypes/batch-1/review.html"],
      ["feature", "specs/047-members/prototype/index.html"],
    ];
    let users, teams;
    const calls = [];
    await context.route("**/*", (route) => {
      const request = route.request();
      const url = new URL(request.url());
      if (url.origin !== origin || request.method() !== "GET")
        return route.abort();
      const path = url.pathname;
      const file = cases.find(([key]) => path === "/" + key);
      if (file) return route.fulfill({ path: file[1] });
      if (path === "/home")
        return route.fulfill({ path: "apps/web/dist/index.html" });
      if (/^\/static\/[\w.-]+\.(css|js)$/.test(path))
        return route.fulfill({ path: "apps/web/dist" + path });
      if (path.startsWith(root)) calls.push(path);
      const access = {
        personal: "visible",
        members: users || teams ? "visible" : "denied",
        memberUsers: users ? "visible" : "denied",
        memberTeams: teams ? "visible" : "denied",
      };
      const data = {
        "/bff/v1/me": session.user,
        "/bff/v1/shell/session": session,
        "/bff/v1/settings/access": access,
        [root + "/users"]: { items: [{ user }] },
        [root + "/users/" + user.id]: {
          user,
          teams: ready([]),
          roles: empty,
          personas: empty,
        },
        [root + "/teams"]: { items: [] },
      };
      return Object.hasOwn(data, path)
        ? route.fulfill({ json: data[path] })
        : route.fulfill({ status: 404, json: { code: "test.unmatched" } });
    });
    for (const [key] of cases) {
      await page.goto(origin + "/" + key + "#members");
      await expect(
        page.getByRole("heading", {
          name: "成员与团队",
          exact: true,
          level: 1,
        }),
      ).toBeVisible();
      await expect(page.getByPlaceholder("搜索姓名或用户名")).toBeVisible();
      await page.getByRole("button", { name: "团队", exact: true }).click();
      await expect(
        page.getByText("团队信息", { exact: true }).first(),
      ).toBeVisible();
    }
    for ([users, teams] of [
      [true, true],
      [true, false],
      [false, true],
      [false, false],
    ]) {
      calls.length = 0;
      await page.goto(
        origin + "/home?mode=" + Number(users) + Number(teams) + "#members",
      );
      const panel = page.getByRole("dialog", { name: "设置", exact: true });
      await expect(panel).toBeVisible();
      if (!users && !teams)
        await expect(panel.getByText("无权访问此分区")).toBeVisible();
      else {
        await expect(
          panel.getByRole("heading", { name: "成员与团队", exact: true }),
        ).toHaveCount(1);
        await expect(panel.getByRole("tab")).toHaveCount(
          Number(users) + Number(teams),
        );
        if (users) {
          await expect(
            panel.getByRole("searchbox", { name: "搜索姓名或用户名" }),
          ).toBeVisible();
          const row = panel.getByRole("button", { name: /offline-047/ });
          await row.focus();
          await page.keyboard.press("Enter");
          const dialog = panel.getByRole("dialog", { name: "成员详情" });
          await expect(dialog.getByText("团队继承")).toBeVisible();
          await page.keyboard.press("Escape");
          await expect(row).toBeFocused();
        }
        if (teams) {
          await panel.getByRole("tab", { name: "团队" }).click();
          await expect(
            panel.getByRole("navigation", { name: "团队树" }),
          ).toBeVisible();
          await expect.poll(() => calls.includes(root + "/teams")).toBe(true);
        }
      }
      expect(
        await panel.evaluate((el) => el.scrollWidth <= el.clientWidth),
      ).toBe(true);
      if (!users)
        expect(calls.filter((path) => path.includes("/users"))).toEqual([]);
      if (!teams)
        expect(calls.filter((path) => path.includes("/teams"))).toEqual([]);
      await page.keyboard.press("Escape");
      await expect(panel).toHaveCount(0);
    }
    await context.close();
    console.log(width, "原型两份、权限四组通过");
  }
} finally {
  await browser.close();
}
