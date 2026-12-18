import { test, expect } from "@playwright/test";
import { login } from "./helpers/login";
import { fixture } from "./helpers/settings";
import { myDataView } from "./helpers/my-data";

test.skip(
  process.env.CTX_E2E_048 !== "1",
  "等待 048 隔离验证，未执行不得计入验收",
);
test("048 独立统计、关键词上限和两标签只读筛选", async ({ page }) => {
  await login(page, fixture("MEMBER"), "/assets");
  await page.getByLabel(/当前账号：/).click();
  await page
    .getByRole("menuitem", { name: "我的数据与关注", exact: true })
    .click();
  const view = myDataView(page);
  await view.checkOwned();
  const counts = view.panel.locator(".md-counts strong");
  await expect(counts).toHaveText([/^\d+$/, /^\d+$/, /^\d+$/]);
  const before = await counts.allTextContents();
  for (const tab of [view.owned, view.following]) {
    await tab.click();
    await view.search.fill("界".repeat(201));
    await expect(view.panel.getByText(/最多 200 个字符/)).toBeVisible();
    await expect(view.summary).toHaveCount(0);
    await view.type.selectOption("tableColumn");
    const response = page.waitForResponse(
      (r) =>
        r.url().endsWith("/my-data/search") &&
        r.request().method() === "POST" &&
        r.request().postDataJSON().type === "tableColumn",
    );
    await view.search.clear();
    const result = await response;
    expect(result.status()).toBe(200);
    const data = await result.json();
    expect(data.pageState).not.toBe("interrupted");
    if (tab === view.owned) {
      await expect(view.summary).toBeVisible();
      await expect(view.summary.getByText("所属表")).toBeVisible();
      await expect(counts).toHaveText(before);
    } else {
      expect(data.items).toEqual([]);
      await expect(view.summary).toHaveCount(0);
    }
    await expect(
      view.panel.getByRole("button", { name: /^(取消)?关注$/ }),
    ).toHaveCount(0);
  }
});
