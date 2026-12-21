import { URL } from "node:url";
import console from "node:console";
// 纯离线对照。仅通过 Playwright 路由提供本地文件和内存夹具，无监听端口。
import { chromium, expect } from "@playwright/test";
import {
  fixtures,
  root,
  response,
} from "../../specs/047-members/ui-fixtures/data.mjs";

const origin = "https://members.invalid";
const browser = await chromium.launch();
const clear = "rgba(0, 0, 0, 0)";
const ink = "rgb(23, 35, 56)",
  muted = "rgb(98, 112, 135)",
  blue = "rgb(36, 94, 220)",
  hover = "rgb(237, 241, 247)";
const plain = { color: ink, backgroundColor: clear, borderTopWidth: "0px" };
const selected = {
  color: blue,
  backgroundColor: clear,
  fontWeight: "600",
  borderBottomColor: blue,
  borderBottomWidth: "2px",
  borderBottomStyle: "solid",
};
const idle = {
  ...selected,
  color: muted,
  fontWeight: "400",
  borderBottomColor: clear,
};
const activeNode = {
  color: blue,
  backgroundColor: "rgb(230, 239, 255)",
  fontWeight: "600",
};
const closeStyle = {
  color: "rgb(88, 103, 126)",
  backgroundColor: clear,
  borderTopWidth: "0px",
};
const differences = [];
async function style(locator, label, expected) {
  await expect(locator).toBeVisible();
  const actual = await locator.evaluate((el, keys) => {
    const css = el.ownerDocument.defaultView.getComputedStyle(el);
    return Object.fromEntries(keys.map((k) => [k, css[k]]));
  }, Object.keys(expected));
  for (const key of Object.keys(expected)) {
    if (actual[key] !== expected[key])
      differences.push([label, key, actual[key], expected[key]]);
  }
}
async function checkTabs(page, on, off, label) {
  await page.mouse.move(0, 0);
  await style(on, label + " selected", selected);
  await style(off, label + " idle", idle);
  await on.hover();
  await style(on, label + " selected hover", selected);
  await off.hover();
  await style(off, label + " hover", { ...idle, backgroundColor: hover });
  await page.mouse.move(0, 0);
}
try {
  for (const width of [390, 1280]) {
    const context = await browser.newContext({
      offline: true,
      serviceWorkers: "block",
      viewport: { width, height: 820 },
    });
    const page = await context.newPage();
    page.setDefaultTimeout(20000);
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
      if (
        path === root + "/users" &&
        url.searchParams.get("adminsOnly") === "true"
      )
        calls.push("adminsOnly");
      const data = fixtures(users, teams);
      if (path === root + "/teams") {
        const items = data[path].items;
        for (let i = 10; i < 34; i++) {
          const id = "00000000-0000-4000-8000-0000000000" + i;
          items.push({
            ...items[0],
            team: { ...items[0].team, id, name: "offline-team-" + i },
            path: [id],
          });
        }
      }
      return Object.hasOwn(data, path)
        ? route.fulfill({ json: response(data, url) })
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
      if (key === "joint") {
        const tabs = page.locator(".tabs button");
        await checkTabs(page, tabs.first(), tabs.last(), width + " prototype");
        const item = page.locator(".box button.item").first();
        await style(item, "prototype row", plain);
        await item.hover();
        await style(item, "prototype row hover", { backgroundColor: hover });
        await item.click();
        const popup = page.getByRole("dialog", { name: "成员详情" });
        const close = popup.locator("button.icon").first();
        await style(close, "prototype close", closeStyle);
        await close.click();
      }
      await page.getByRole("button", { name: "团队", exact: true }).click();
      if (key === "joint") {
        await page.mouse.move(0, 0);
        await style(
          page.locator(".tree nav button.active"),
          "prototype selected team",
          activeNode,
        );
        await style(
          page.locator(".tree nav button.nav:not(.active)").first(),
          "prototype team",
          { color: "rgb(55, 70, 94)", backgroundColor: clear },
        );
      }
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
        await expect(panel.locator(".members-home h2")).toBeVisible();
        await expect(panel.locator(".account-body > h2")).toBeHidden();
        await style(
          panel.locator(".members-home .members-title"),
          "heading layout",
          { display: "flex" },
        );
        const cards = panel.getByRole("navigation", { name: "成员分类" });
        await expect(cards.getByRole("button")).toHaveCount(
          2 * Number(users) + Number(teams),
        );
        expect(calls).toEqual([]);
        await cards
          .getByRole("button", { name: users ? "用户" : "团队" })
          .click();
        await expect(panel.getByRole("tab")).toHaveCount(0);
        await expect(panel.locator(".account-body > h2")).toBeHidden();
        await expect(
          panel.locator(".members-directory .members-title"),
        ).toBeVisible();
        await style(
          panel.locator(".members-directory .account-heading-icon"),
          "title",
          { backgroundColor: blue, color: "rgb(255, 255, 255)" },
        );
        if (users) {
          await expect(
            panel.getByRole("searchbox", { name: "搜索姓名或用户名" }),
          ).toBeVisible();
          const row = panel.getByRole("button", { name: /offline-047/ });
          await page.mouse.move(0, 0);
          await expect(
            panel.getByRole("heading", { name: "用户", exact: true }),
          ).toBeVisible();
          const search = panel.getByRole("searchbox");
          await style(search, "search", {
            color: ink,
            borderTopColor: "rgb(217, 224, 233)",
            backgroundColor: "rgb(255, 255, 255)",
          });
          await search.focus();
          await style(search, "focused search", { borderTopColor: blue });
          await expect(
            panel.getByRole("table", { name: "用户列表" }),
          ).toBeVisible();
          await style(row, "member", { ...plain, color: blue });
          await row.hover();
          await style(row, "member hover", { backgroundColor: hover });
          // 仅在断网夹具里切换原生禁用态，不触发应用事件。
          await row.evaluate((el) => {
            el.disabled = true;
          });
          await style(row, "disabled", {
            color: muted,
            backgroundColor: clear,
            opacity: "0.56",
          });
          await row.evaluate((el) => {
            el.disabled = false;
          });
          await search.focus();
          await page.keyboard.press("Tab");
          await expect(row).toBeFocused();
          await style(row, "focus", {
            outlineColor: "rgb(98, 146, 239)",
            outlineWidth: "2px",
          });
          await page.keyboard.press("Enter");
          const dialog = panel.getByRole("dialog", { name: "成员详情" });
          await expect(dialog.getByText("团队继承")).toBeVisible();
          await page.mouse.move(0, 0);
          await style(
            dialog.getByRole("button", { name: "关闭成员详情" }),
            "close",
            closeStyle,
          );
          await style(dialog.getByRole("button", { name: /重试/ }), "retry", {
            ...plain,
            color: blue,
          });
          await expect(
            dialog.getByRole("heading", { name: "概览" }),
          ).toBeVisible();
          await expect(dialog.getByText("offline profile")).toBeVisible();
          await page.keyboard.press("Escape");
          await expect(row).toBeFocused();
        }
        if (users) {
          await page.keyboard.press("Escape");
          await expect(
            cards.getByRole("button", { name: "用户" }),
          ).toBeFocused();
          expect(calls).not.toContain("adminsOnly");
          await cards.getByRole("button", { name: "管理员" }).click();
          const admins = panel.getByRole("table", { name: "管理员列表" });
          await expect(admins.getByRole("columnheader")).toHaveText(
            users && teams
              ? ["姓名", "电子邮箱", "团队", "角色"]
              : ["姓名", "电子邮箱", "角色"],
          );
          expect(calls).toContain("adminsOnly");
          await panel.getByRole("searchbox").fill("offline");
          await admins.getByRole("button", { name: /offline-047/ }).click();
          await expect(panel.getByText("所属领域")).toBeVisible();
          await expect(panel.getByText("可能来自系统默认")).toBeVisible();
          await page.keyboard.press("Escape");
          await expect(panel.getByRole("searchbox")).toHaveValue("offline");
          await expect(
            admins.getByRole("button", { name: /offline-047/ }),
          ).toBeFocused();
        }
        if (teams) {
          if (users) {
            await page.keyboard.press("Escape");
            await expect(
              cards.getByRole("button", { name: "管理员" }),
            ).toBeFocused();
            await cards.getByRole("button", { name: "团队" }).click();
          }
          await expect(
            panel.getByRole("navigation", { name: "团队树" }),
          ).toBeVisible();
          await expect.poll(() => calls.includes(root + "/teams")).toBe(true);
          await page.mouse.move(0, 0);
          await expect(
            panel.getByRole("heading", { name: "组织", exact: true }),
          ).toBeVisible();
          await expect(
            panel.getByRole("region", { name: "组织概览" }),
          ).toBeVisible();
          await expect
            .poll(() => calls.includes(root + "/organization"))
            .toBe(true);
          await expect(
            panel.getByText("可见用户数", { exact: true }),
          ).toHaveCount(Number(users));
          const tree = panel.getByRole("navigation", { name: "团队树" });
          await expect(
            tree.getByRole("table", { name: "团队列表" }),
          ).toBeVisible();
          const groupButton = tree.getByRole("button", {
            name: "group-047",
            exact: true,
          });
          await style(
            tree.getByRole("button", { name: "展开dept-047" }),
            "toggle",
            closeStyle,
          );
          await style(groupButton, "team", {
            ...plain,
            color: blue,
          });
          await groupButton.hover();
          await style(groupButton, "team hover", { backgroundColor: hover });
          await groupButton.click();
          await expect(tree).toHaveCount(0);
          await expect(
            panel.getByRole("region", { name: "组织概览" }),
          ).toHaveCount(0);
          const trail = panel.getByRole("navigation", { name: "成员路径" });
          await expect(trail.locator('[aria-current="page"]')).toHaveText(
            "group-047",
          );
          await expect(trail.getByRole("button")).toHaveText([
            "成员与团队",
            "组织",
          ]);
          await expect(
            panel.getByRole("heading", { name: "group-047" }),
          ).toBeInViewport();
          await page.mouse.move(0, 0);
          const userTab = panel.getByRole("tab", { name: "用户" });
          const assets = panel.getByRole("tab", { name: "资产" });
          if (users) {
            await expect(userTab).toHaveAttribute("aria-selected", "true");
            const row = panel
              .getByRole("table", { name: "团队用户" })
              .getByRole("button", { name: /offline-047/ });
            await expect(row).toBeVisible();
            await row.click();
            await expect(
              panel.getByRole("dialog", { name: "成员详情" }),
            ).toContainText("offline profile");
            await page.keyboard.press("Escape");
            await expect(row).toBeFocused();
            await assets.click();
          } else {
            await expect(userTab).toHaveCount(0);
            await expect(
              panel.getByText("可见用户数", { exact: true }),
            ).toHaveCount(0);
          }
          await expect(assets).toHaveAttribute("aria-selected", "true");
          const assetButton = panel.getByRole("button", { name: /asset-047/ });
          await style(assetButton, "asset", plain);
          await style(assetButton.locator("small"), "asset FQN", {
            color: muted,
          });
          await assetButton.hover();
          await style(assetButton, "asset hover", { backgroundColor: hover });
          await assetButton.click();
          await page.mouse.move(0, 0);
          const close = panel.getByRole("button", { name: "关闭摘要" });
          await style(close, "asset close", { ...plain, color: blue });
          await close.click();
          await expect(assetButton).toBeFocused();
          await assetButton.click();
          await expect(close).toBeVisible();
          await page.keyboard.press("Escape");
          await expect(close).toHaveCount(0);
          await expect(assetButton).toBeFocused();
          await expect(assets).toHaveAttribute("aria-selected", "true");
          await page.keyboard.press("Escape");
          await expect(groupButton).toBeFocused();
          await expect(groupButton).toBeInViewport();
        }
        if (teams) {
          await panel
            .getByRole("navigation", { name: "成员路径" })
            .getByRole("button", { name: "成员与团队" })
            .click();
        } else
          await panel.getByRole("button", { name: "返回成员分类" }).click();
        await expect(cards).toBeVisible();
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
    console.log(
      width,
      "原型两份、权限四组检查完毕，累计样式差异",
      differences.length,
    );
  }
  expect(differences).toEqual([]);
} finally {
  await browser.close();
}
