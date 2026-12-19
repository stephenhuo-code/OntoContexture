// 仅本地 Chromium，对照两份 HTML 和本树构建。所有请求均在离线上下文内截获。
import { argv } from "node:process";
import { URL } from "node:url";
import { log } from "node:console";
import { chromium, expect } from "@playwright/test";
import { shellSession } from "../../apps/web/src/__tests__/shell-fixtures.ts";

const origin = "https://my-data.invalid";
const docs = new Map([
  ["/joint", "specs/phase2-prototypes/batch-1/review.html"],
  ["/feature", "specs/048-my-data/prototype/index.html"],
  ["/home", "apps/web/dist/index.html"],
]);
const parent = "00000000-0000-4000-8000-000000000048";
const fqn = "offline.db." + "scope".repeat(16);
const table = {
  asset: { entityType: "table", id: parent, fqn },
  name: "本地表",
  follow: "following",
};
const column = {
  asset: {
    entityType: "tableColumn",
    id: fqn + ".only",
    fqn: fqn + ".only",
    parentTableId: parent,
  },
  name: "独立列",
  follow: "unsupported",
};
const session = shellSession({ loginInstance: "a".repeat(64) });
const browser = await chromium.launch();
try {
  for (const width of [1440, 390]) {
    const context = await browser.newContext({
      offline: true,
      serviceWorkers: "block",
      viewport: { width, height: 844 },
    });
    const page = await context.newPage();
    const errors = [],
      writes = [],
      queries = [];
    page.on("pageerror", (err) => errors.push(err.message));
    let simulateLoss = false;
    const followCalls = [];
    const endpoint = "/bff/v1/my-data/tables/" + parent + "/follow";
    let allowed = true,
      partial = true;
    await context.route("**/*", (route) => {
      const req = route.request();
      const { origin: source, pathname: path } = new URL(req.url());
      if (source !== origin) return route.abort();
      const method = req.method();
      // 独立断连用例。拦截后中止变更，核对仅返回拒绝。
      if (simulateLoss && req.url() === origin + endpoint) {
        followCalls.push([
          method,
          req.postData(),
          req.headers()["x-my-data-recheck"] ?? null,
        ]);
        if (method === "GET")
          return route.fulfill({
            status: 403,
            json: {
              code: "mydata.denied",
              message: "无权查看",
              trace_id: "offline",
              details: {},
            },
          });
        return route.abort();
      }
      if (!["GET", "POST"].includes(method)) {
        writes.push(path);
        return route.abort();
      }
      if (method === "GET") {
        if (docs.has(path)) return route.fulfill({ path: docs.get(path) });
        if (/^\/static\/[\w.-]+\.(css|js)$/.test(path))
          return route.fulfill({ path: "apps/web/dist" + path });
        const data = {
          "/bff/v1/me": session.user,
          "/bff/v1/shell/session": session,
          "/bff/v1/settings/access": {
            personal: "visible",
            assets: allowed ? "visible" : "denied",
          },
        };
        if (Object.hasOwn(data, path))
          return route.fulfill({ json: data[path] });
      }
      if (path.startsWith("/bff/v1/my-data/")) {
        queries.push(path);
        if (!allowed) return route.abort();
        if (method === "GET" && path.endsWith("/stats"))
          return route.fulfill({
            json: { total: partial ? null : 1, table: 1, database: 0 },
          });
        if (method === "POST") {
          const body = req.postDataJSON();
          if (path.endsWith("/search")) {
            const items = body.keyword
              ? []
              : body.type === "tableColumn"
                ? [column]
                : [table];
            return route.fulfill({
              json: {
                items,
                more: false,
                issues: [],
                overflow: false,
                pageState: "end",
              },
            });
          }
          if (path.endsWith("/summary"))
            return route.fulfill({
              json: {
                item: body.asset.id === parent ? table : column,
                description: "仅本地夹具",
                domains: [],
                owners: [],
                unavailable: [],
                canChangeFollow: simulateLoss && body.asset.id === parent,
              },
            });
        }
      }
      return route.fulfill({ status: 404, json: { code: "test.unmatched" } });
    });
    for (const doc of ["/feature", "/joint"]) {
      await page.goto(origin + doc + "#assets");
      await expect(
        page.getByRole("heading", { name: "我的数据", level: 1, exact: true }),
      ).toBeVisible();
      await expect(page.getByPlaceholder("搜索资产")).toBeVisible();
      const type = page.getByLabel("资产类型");
      if (doc === "/feature") {
        await type.selectOption({ label: "列" });
        await expect(page.getByText("所属表", { exact: true })).toBeVisible();
        await expect(
          page.locator('.split button[onclick^="follow("]'),
        ).toHaveCount(0);
        await page.getByLabel("评审场景").selectOption({ label: "部分失败" });
        await type.selectOption({ label: "表" });
        const choices = page.locator('.split [onclick^="choice="]');
        const pending = page.getByText(/关注变更已保存，列表同步中/);
        for (let i = 0; i < (await choices.count()); i++) {
          await choices.nth(i).click();
          const change = page.locator('.split button[onclick^="follow("]');
          if (await change.count()) await change.click();
          if (await pending.count()) break;
        }
        await expect(pending.first()).toBeVisible();
        await page.getByRole("button", { name: "重新核对" }).click();
        await expect(page.getByText(/关注列表仍在同步/)).toBeVisible();
      } else {
        await expect(type.locator("option")).toHaveText([
          "全部类型",
          "表",
          "数据库",
        ]);
      }
      await page
        .locator(".tabs")
        .getByRole("button", { name: "关注", exact: true })
        .click();
      await expect(
        page.getByRole("heading", { name: "我的关注", level: 1, exact: true }),
      ).toBeVisible();
    }
    if (argv.includes("--prototypes")) {
      expect(errors).toEqual([]);
      await context.close();
      log(width, "两份原型通过");
      continue;
    }
    await page.goto(origin + "/home#assets");
    const panel = page.getByRole("region", { name: "我的数据与关注" });
    const counts = panel.locator(".md-counts strong");
    const summary = panel.getByRole("article");
    await expect(summary).toContainText("仅本地夹具");
    await expect(counts).toHaveText(["—", "1", "0"]);
    partial = false;
    await panel.getByRole("button", { name: "重试统计" }).click();
    await expect(counts).toHaveText(["1", "1", "0"]);
    for (const locator of [panel, summary]) {
      expect(
        await locator.evaluate((el) => el.scrollWidth <= el.clientWidth),
      ).toBe(true);
    }
    await panel.getByLabel("资产类型").selectOption("tableColumn");
    await expect(summary).toContainText(parent);
    await expect(counts).toHaveText(["1", "1", "0"]);
    await expect(
      panel.getByRole("button", { name: /^(取消)?关注$/ }),
    ).toHaveCount(0);
    const search = panel.getByRole("searchbox");
    await search.fill("x".repeat(201));
    await expect(panel.getByText(/最多 200 个字符/)).toBeVisible();
    await expect(summary).toHaveCount(0);
    await search.fill("空样本");
    await expect(panel.getByText("无匹配结果")).toBeVisible();
    const following = panel.getByRole("tab", { name: "关注" });
    await following.focus();
    await page.keyboard.press("Enter");
    await expect(following).toHaveAttribute("aria-selected", "true");
    await expect(counts).toHaveCount(0);
    await expect(search).toHaveValue("");
    await expect(summary).toContainText("本地表");
    await expect(
      panel.getByRole("button", { name: /^(取消)?关注$/ }),
    ).toHaveCount(0);
    await page.keyboard.press("Escape");
    await expect(panel).toHaveCount(0);
    allowed = false;
    queries.length = 0;
    await page.goto(origin + "/home?denied#assets");
    await expect(page.getByText("无权访问此分区")).toBeVisible();
    await expect(panel).toHaveCount(0);
    expect(queries).toEqual([]);
    expect(writes).toEqual([]);
    allowed = true;
    simulateLoss = true;
    await page.goto(origin + "/home?loss#assets");
    await panel.getByRole("button", { name: "取消关注", exact: true }).click();
    await expect(panel.getByText("关注结果待核对")).toBeVisible();
    await expect(
      panel.getByRole("button", { name: "取消关注", exact: true }),
    ).toHaveCount(0);
    await following.click();
    await expect(panel.getByText("关注结果待核对")).toBeVisible();
    await panel.getByRole("button", { name: "重新核对" }).click();
    await expect(
      page.getByText("无权查看当前内容", { exact: true }),
    ).toBeVisible();
    await expect(panel).toHaveCount(0);
    expect(followCalls).toEqual([
      ["DELETE", null, null],
      ["GET", null, null],
    ]);
    expect(writes).toEqual([]);
    expect(errors).toEqual([]);
    await context.close();
    log(
      width,
      "原型、联合稿、局部统计、列摘要、空状态、键盘、失权、禁写及断连后只读核对通过",
    );
  }
} finally {
  await browser.close();
}
