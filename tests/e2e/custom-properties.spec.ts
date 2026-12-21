import { expect, test } from "@playwright/test";
import { login } from "./helpers/login";
import { account, fixture, scheduled } from "./helpers/settings";

// 仅供专项预约的隔离只读回归。门禁验证和可写场景独立执行。
test.skip(
  !scheduled || process.env.CTX_E2E_049_READ !== "1",
  "等待 045/049 隔离只读夹具及预约",
);
test.use({ trace: "off" });
const root = "/bff/v1/custom-properties/";
for (const width of [1280, 390]) {
  test.describe("属性分区 " + width, () => {
    test.use({ viewport: { width, height: 844 } });
    for (const role of [
      "HIDDEN",
      "RESTRICTED",
      "READ",
      "CREATE",
      "EDIT",
      "BOTH",
    ]) {
      test("US1 定义读取与禁写 " + role, async ({ page }) => {
        const reads: string[] = [];
        page.on("request", (request) => {
          const path = new URL(request.url()).pathname;
          if (path.startsWith(root))
            reads.push(request.method() + " " + path.slice(root.length));
        });
        await login(page, fixture("CP_" + role));
        const panel = await account(page, "设置");
        if (width === 390)
          await panel.getByRole("button", { name: "打开导航" }).click();
        const nav = panel.getByRole("navigation", { name: "设置分区" });
        await expect(nav).toBeVisible();
        const entry = nav.getByRole("button", { name: "自定义属性" });
        if (role === "HIDDEN") {
          await expect(entry).toHaveCount(0);
          await page.evaluate(() => {
            location.hash = "properties";
          });
          await expect(page.getByText(/无权访问/)).toBeVisible();
          await expect(
            page.getByRole("region", { name: "自定义属性" }),
          ).toHaveCount(0);
          expect(reads).toEqual([]);
          return;
        }
        let release: () => void = () => {};
        if (role === "READ") {
          const loading = new Promise<void>((resolve) => {
            release = resolve;
          });
          await page.route(
            "**" + root + "definitions/user",
            async (route) => {
              await loading;
              await route.continue();
            },
            { times: 1 },
          );
        }
        await entry.focus();
        await entry.press("Enter");
        const section = panel.getByRole("region", { name: "自定义属性" });
        await expect(section.getByText("数据资产")).toBeVisible();
        expect(reads).toEqual([]);
        await section
          .getByRole("button", { name: "用户", exact: true })
          .click();
        if (role === "READ") {
          try {
            await expect(section.getByRole("status")).toHaveText(
              "正在加载属性定义…",
            );
            await expect(
              section.getByRole("button", { name: /编辑|新增/ }),
            ).toHaveCount(0);
          } finally {
            release();
          }
        }
        const expected: string[] = [];
        for (const [category, title] of [
          ["user", "用户"],
          ["table", "表"],
          ["glossaryTerm", "术语"],
        ]) {
          const card = section.getByRole("button", {
            name: title,
            exact: true,
          });
          if (category !== "user") await card.click();
          await expect(
            section.getByRole("heading", { name: title, exact: true }),
          ).toBeVisible();
          expected.push("GET definitions/" + category);
          if (role === "RESTRICTED" && category === "table") {
            await expect(section.getByRole("alert")).toBeVisible();
            await expect(
              section.locator("tbody tr[data-property]"),
            ).toHaveCount(0);
          } else {
            const rows = section.locator("tbody tr[data-property]");
            await expect(rows.first()).toContainText("只读");
            const other = rows.filter({ hasText: "t049.enum" });
            await expect(other).toContainText("只读");
            const count = await rows.count();
            await section
              .getByRole("searchbox")
              .fill("missing-" + crypto.randomUUID());
            await expect(rows).toHaveCount(0);
            await section.getByRole("button", { name: "清除筛选" }).click();
            await expect(rows).toHaveCount(count);
            await expect(
              section.getByRole("button", { name: /新增|编辑|删除/ }),
            ).toHaveCount(0);
          }
          expect(reads).toEqual(expected);
          expect(
            await section.evaluate((n) => n.scrollWidth <= n.clientWidth),
          ).toBe(true);
          await section.getByRole("button", { name: "返回分类" }).click();
        }
        await page.keyboard.press("Escape");
        await expect(section).toBeHidden();
        await expect(
          panel.getByRole("switch", { name: "紧凑侧栏" }),
        ).toBeVisible();
        await page.keyboard.press("Escape");
        await expect(panel).toBeHidden();
      });
    }
    for (const role of ["DENIED", "READ", "EDIT"]) {
      test("US2 本人值独立读取 " + role, async ({ page }) => {
        const requests: string[] = [];
        page.on("request", (r) => {
          const path = new URL(r.url()).pathname;
          if (path.startsWith(root))
            requests.push(r.method() + " " + path.slice(root.length));
        });
        await login(page, fixture("CP_VALUE_" + role));
        const panel = await account(page, "个人资料");
        const section = panel.getByRole("region", { name: "自定义属性" });
        if (role === "DENIED") {
          await expect(section.getByRole("alert")).toBeVisible();
          await expect(section.getByRole("listitem")).toHaveCount(0);
        } else {
          await expect(
            section.getByRole("listitem").filter({ hasText: "t049.enum" }),
          ).toContainText("只读");
          await expect(section.getByText("0", { exact: true })).toBeVisible();
          await expect(
            section.getByText("未填写", { exact: true }).first(),
          ).toBeVisible();
          await expect(
            section.getByRole("button", { name: /编辑/ }),
          ).toHaveCount(0);
        }
        expect(requests).toEqual(["GET me/values"]);
      });
    }
  });
}

// 独立于 033 页面。使用浏览器会话核对 049 创建读取的分类与隔离，不读写表单。
for (const target of ["glossary", "glossaryTerm"]) {
  for (const state of ["PRESENT", "EMPTY", "DENIED", "FAILED"]) {
    test("US3 " + target + " " + state, async ({ page }) => {
      const path = root + "creation/" + target;
      const anonymous = await page.request.get(path, { maxRedirects: 0 });
      expect(anonymous.status()).toBe(401);
      await login(page, fixture("CP_" + state));
      const response = await page.request.get(path, { maxRedirects: 0 });
      expect(response.headers()["cache-control"]).toContain("no-store");
      const body = await response.json();
      if (state === "DENIED" || state === "FAILED") {
        expect(response.status()).toBe(state === "DENIED" ? 403 : 503);
        expect(body).not.toHaveProperty("items");
        return;
      }
      expect(response.status()).toBe(200);
      expect(Object.keys(body).sort()).toEqual(["items", "target"]);
      expect(body.target).toBe(target);
      if (state === "EMPTY") expect(body.items).toEqual([]);
      else {
        expect(body.items).toContainEqual(
          expect.objectContaining({ name: target + ".key", supported: true }),
        );
        expect(body.items).not.toContainEqual(
          expect.objectContaining({
            name:
              (target === "glossary" ? "glossaryTerm" : "glossary") + ".key",
          }),
        );
      }
    });
  }
}
