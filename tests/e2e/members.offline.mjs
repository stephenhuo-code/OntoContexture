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
const group = {
  team: {
    type: "team",
    id: "00000000-0000-4000-8000-000000000002",
    name: "group-047",
  },
  teamType: "Group",
  hasVisibleChildren: false,
};
group.path = [group.team.id];
const dept = {
  team: {
    ...group.team,
    name: "dept-047",
    id: "00000000-0000-4000-8000-000000000003",
  },
  teamType: "Department",
  hasVisibleChildren: true,
};
dept.path = [dept.team.id];
const asset = {
  id: "00000000-0000-4000-8000-000000000004",
  name: "asset-047",
  entityType: "table",
  fqn: "test.asset",
};
const teamPath = "/bff/v1/members/teams/" + group.team.id;
const clear = "rgba(0, 0, 0, 0)";
const ink = "rgb(23, 35, 56)",
  muted = "rgb(98, 112, 135)",
  blue = "rgb(36, 94, 220)",
  hover = "rgb(237, 241, 247)",
  line = "rgb(228, 233, 241)";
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
          description: "offline profile",
          teams: ready([]),
          roles: { state: "unavailable" },
          personas: empty,
        },
        [root + "/teams"]: { items: [group, dept] },
        [teamPath]: {
          node: group,
          defaultRoles: ready([]),
          defaultPersona: ready(null),
        },
        [teamPath + "/users"]: { items: [{ user }] },
        [teamPath + "/assets"]: { state: "ready", items: [asset] },
        [teamPath + "/assets/" + asset.id]: {
          asset,
          teams: ready([group.team]),
          domains: ready([]),
        },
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
        await expect(panel.getByRole("tab")).toHaveCount(
          Number(users) + Number(teams),
        );
        const userTab = panel.getByRole("tab", { name: "用户" });
        const teamTab = panel.getByRole("tab", { name: "团队" });
        await page.mouse.move(0, 0);
        if (users && teams)
          await checkTabs(page, userTab, teamTab, width + " users");
        await style(panel.getByRole("tablist"), "tab line", {
          borderBottomColor: line,
        });
        if (users) {
          await expect(
            panel.getByRole("searchbox", { name: "搜索姓名或用户名" }),
          ).toBeVisible();
          const row = panel.getByRole("button", { name: /offline-047/ });
          await page.mouse.move(0, 0);
          await style(userTab, "user tab", selected);
          const search = panel.getByRole("searchbox");
          await style(search, "search", {
            color: ink,
            borderTopColor: "rgb(217, 224, 233)",
            backgroundColor: "rgb(255, 255, 255)",
          });
          await search.focus();
          await style(search, "focused search", { borderTopColor: blue });
          await style(row, "member", plain);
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
          await style(dialog.getByText("offline profile"), "profile", {
            color: "rgb(83, 98, 122)",
            backgroundColor: "rgb(245, 247, 251)",
          });
          await page.keyboard.press("Escape");
          await expect(row).toBeFocused();
        }
        if (teams) {
          await panel.getByRole("tab", { name: "团队" }).click();
          await expect(
            panel.getByRole("navigation", { name: "团队树" }),
          ).toBeVisible();
          await expect.poll(() => calls.includes(root + "/teams")).toBe(true);
          await page.mouse.move(0, 0);
          if (users) await checkTabs(page, teamTab, userTab, width + " teams");
          await style(teamTab, "teams tab", selected);
          const tree = panel.getByRole("navigation", { name: "团队树" });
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
            color: "rgb(55, 70, 94)",
          });
          await groupButton.hover();
          await style(groupButton, "team hover", { backgroundColor: hover });
          await groupButton.click();
          await style(groupButton, "current team", activeNode);
          await page.mouse.move(0, 0);
          if (users)
            await style(
              panel.getByRole("button", { name: /offline-047/ }),
              "roster",
              plain,
            );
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
