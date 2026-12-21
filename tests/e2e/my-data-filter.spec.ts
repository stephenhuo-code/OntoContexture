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

test.use({ trace: "off" });
async function openPanel(page: import("@playwright/test").Page) {
  await login(page, fixture("MEMBER"), "/assets");
  await page.getByLabel(/当前账号：/).click();
  await page
    .getByRole("menuitem", { name: "我的数据与关注", exact: true })
    .click();
  const view = myDataView(page);
  await view.checkOwned();
  return view;
}
test("048 统计局部失败后重试，同末段列按完整路径重选", async ({ page }) => {
  await page.route("**/my-data/stats", (r) => r.abort(), { times: 1 });
  const view = await openPanel(page);
  await expect(view.summary).toBeVisible();
  const counts = view.panel.locator(".md-counts strong");
  await expect(counts).toHaveText(["—", "—", "—"]);
  await view.panel.getByRole("button", { name: "重试统计" }).click();
  await expect(counts).toHaveText([/^\d+$/, /^\d+$/, /^\d+$/]);
  const before = await counts.allTextContents();
  const loaded = page.waitForResponse(
    (r) =>
      r.url().endsWith("/my-data/search") &&
      r.request().postDataJSON().type === "tableColumn",
  );
  await view.type.selectOption("tableColumn");
  const items: { asset: { fqn: string; parentTableId: string } }[] = (
    await (await loaded).json()
  ).items;
  const first = items[0].asset;
  const second = items.findIndex(
    ({ asset: a }) =>
      a.fqn !== first.fqn &&
      a.parentTableId === first.parentTableId &&
      a.fqn.split(".").at(-1) === first.fqn.split(".").at(-1),
  );
  expect(second).toBeGreaterThan(0);
  await expect(view.summary).toContainText(first.parentTableId);
  const summary = page.waitForResponse(
    (r) =>
      r.url().endsWith("/my-data/summary") &&
      r.request().postDataJSON().asset.fqn === items[second].asset.fqn,
  );
  await view.panel
    .locator('[aria-label="资产列表"] button')
    .nth(second)
    .click();
  expect((await (await summary).json()).item.asset).toEqual(
    items[second].asset,
  );
  await expect(view.summary).toContainText(first.parentTableId);
  await expect(counts).toHaveText(before);
});
for (const tab of ["owned", "following"] as const) {
  test("048 " + tab + " 翻到第 400 页并缩小条件", async ({ page }) => {
    test.setTimeout(1800000);
    const term = process.env.CTX_E2E_048_LAST_TERM;
    if (!term) throw Error("需预置两个标签排序第 10001 的唯一关键词");
    const requested: number[] = [];
    page.on("request", (r) => {
      if (r.url().endsWith("/my-data/search") && r.postDataJSON().tab === tab)
        requested.push(r.postDataJSON().page);
    });
    const view = await openPanel(page);
    await expect(view.panel.locator(".md-counts strong").first()).toHaveText(
      "10001",
    );
    await view[tab].click();
    const next = view.panel.getByRole("button", { name: "下一页" });
    for (let n = 1; n <= 400; n++) {
      await expect(
        view.panel.getByText("第 " + n + " 页", { exact: true }),
      ).toBeVisible();
      await expect(view.panel.getByText(/仅可浏览前 10,000/)).toBeVisible();
      if (n < 400) await next.click();
    }
    await expect(next).toBeDisabled();
    expect(new Set(requested)).toEqual(
      new Set(Array.from({ length: 400 }, (_, i) => i + 1)),
    );
    const loaded = page.waitForResponse(
      (r) =>
        r.url().endsWith("/my-data/search") &&
        r.request().postDataJSON().keyword === term,
    );
    await view.search.fill(term);
    const narrowed = await (await loaded).json();
    expect(narrowed.items).toHaveLength(1);
    expect(narrowed.overflow).toBe(false);
    await expect(view.summary).toContainText(narrowed.items[0].name);
    await expect(view.panel.getByText(/仅可浏览前 10,000/)).toHaveCount(0);
    await view.owned.click();
    await expect(view.panel.locator(".md-counts strong").first()).toHaveText(
      "10001",
    );
  });
}
