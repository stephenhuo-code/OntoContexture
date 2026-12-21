import { test, expect } from "@playwright/test";
import { login, logout } from "./helpers/login";
import { fixture } from "./helpers/settings";
import { myDataView, myDataViewports } from "./helpers/my-data";

// 预约 048 隔离夹具后才执行。两个账号必须都有至少一条本人可见资产。
test.skip(
  process.env.CTX_E2E_048 !== "1",
  "等待 048 隔离验证，未执行不得计入验收",
);
for (const viewport of myDataViewports) {
  for (const role of ["ADMIN", "MEMBER"]) {
    test(`048 ${role} ${viewport.width} 头像入口、返回与重新进入`, async ({
      page,
    }) => {
      await page.setViewportSize(viewport);
      await login(page, fixture(role), "/assets");
      const before = page.url();
      const view = myDataView(page);
      const enter = async () => {
        await page.getByLabel(/当前账号：/).click();
        await page
          .getByRole("menuitem", { name: "我的数据与关注", exact: true })
          .click();
        await view.checkOwned();
        await expect(view.summary).toBeVisible();
      };
      await enter();
      await view.following.click();
      await expect(view.following).toHaveAttribute("aria-selected", "true");
      await expect(view.panel.locator(".md-counts")).toHaveCount(0);
      await view.search.fill("返回后不得恢复");
      await page.keyboard.press("Escape");
      await expect(view.panel).toHaveCount(0);
      await expect(page).toHaveURL(before);
      await enter();
      await expect(view.search).toHaveValue("");
      await expect(view.type).toHaveValue("");
    });
  }
}

test.use({ trace: "off" });
test.describe.configure({ retries: 0 });
test("048 同一浏览器退出换人后不沿用原主体选择", async ({ page }) => {
  const users = [fixture("MEMBER"), fixture("ADMIN")];
  expect(users[0]).not.toBe(users[1]);
  const view = myDataView(page);
  const ids: string[] = [];
  for (const user of users) {
    await login(page, user, "/assets");
    await page.getByLabel(/当前账号：/).click();
    const first = page.waitForResponse((r) =>
      r.url().endsWith("/my-data/summary"),
    );
    await page
      .getByRole("menuitem", { name: "我的数据与关注", exact: true })
      .click();
    await view.checkOwned();
    await expect(view.type).toHaveValue("");
    await expect(view.search).toHaveValue("");
    const result = await first;
    expect(result.status()).toBe(200);
    ids.push((await result.json()).item.asset.id);
    await expect(view.summary).toBeVisible();
    await view.following.click();
    await view.search.fill("前一主体筛选");
    await page.keyboard.press("Escape");
    await expect(view.panel).toHaveCount(0);
    await logout(page);
  }
  expect(ids[0]).toBeTruthy();
  expect(ids[1]).toBeTruthy();
  expect(ids[1]).not.toBe(ids[0]);
});
for (const tab of ["owned", "following"] as const) {
  test("048 " + tab + " 切域失败保留、成功重载和清域", async ({ page }) => {
    test.skip(
      process.env.CTX_E2E_048_DOMAIN_WRITE !== "approved",
      "须单独批准隔离账号默认域变更",
    );
    const label = process.env.CTX_E2E_048_DOMAIN_NAME,
      fqn = process.env.CTX_E2E_048_DOMAIN_FQN;
    if (!label || !fqn) throw Error("缺少已预约的一级领域");
    await login(page, fixture("MEMBER"), "/assets");
    await page.getByLabel(/当前账号：/).click();
    await page
      .getByRole("menuitem", { name: "我的数据与关注", exact: true })
      .click();
    const view = myDataView(page);
    await view.checkOwned();
    await view[tab].click();
    await view.type.selectOption("table");
    const term = process.env.CTX_E2E_048_DOMAIN_TERM;
    if (!term) throw Error("需两标签切域前后均超过一页的关键词");
    const ready = page.waitForResponse(
      (r) =>
        r.url().endsWith("/my-data/search") &&
        r.request().postDataJSON().keyword === term,
    );
    await view.search.fill(term);
    expect((await (await ready).json()).more).toBe(true);
    const next = view.panel.getByRole("button", { name: "下一页" });
    await next.click();
    await expect(
      view.panel.getByText("第 2 页", { exact: true }),
    ).toBeVisible();
    await expect(view.summary).toBeVisible();
    const selected = view.panel.locator(
      '[aria-label="资产列表"] [aria-pressed=true]',
    );
    const old = await selected.innerText();
    async function choose(from: string, to: string) {
      await view.domain(from).click();
      await page.getByRole("treeitem", { name: to, exact: true }).click();
      await page.getByRole("button", { name: "应用", exact: true }).click();
    }
    const all = "全部领域";
    await page.route(
      "**/bff/v1/shell/domain",
      (route) =>
        route.fulfill({
          status: 403,
          json: {
            code: "auth.denied",
            message: "拒绝切域",
            trace_id: "offline",
            details: {},
          },
        }),
      { times: 1 },
    );
    await choose(all, label);
    await expect(view.panel.getByText("拒绝切域")).toBeVisible();
    await expect(view.domain(all)).toBeEnabled();
    await expect(
      view.panel.getByText("第 2 页", { exact: true }),
    ).toBeVisible();
    expect(await selected.innerText()).toEqual(old);
    await expect(view.search).toHaveValue(term);
    async function switchAndCheck(from: string, to: string, expected: string) {
      const reload = page.waitForEvent(
        "framenavigated",
        (frame) => frame === page.mainFrame(),
      );
      const session = page.waitForResponse(
        (r) => r.url().endsWith("/shell/session") && r.status() === 200,
      );
      await choose(from, to);
      await reload;
      expect((await (await session).json()).currentDomain?.fqn ?? all).toBe(
        expected,
      );
      await expect(view.domain(expected)).toBeEnabled();
      await expect(view[tab]).toHaveAttribute("aria-selected", "true");
      await expect(view.type).toHaveValue("table");
      await expect(view.search).toHaveValue(term!);
      await expect(
        view.panel.getByText("第 1 页", { exact: true }),
      ).toBeVisible();
      await expect(view.summary).toBeVisible();
    }
    try {
      await switchAndCheck(all, label, fqn);
    } finally {
      if (
        await view
          .domain(fqn)
          .isEnabled({ timeout: 5000 })
          .catch(() => false)
      )
        await switchAndCheck(fqn, all, all);
    }
    await expect(view.domain(all)).toBeEnabled();
    // 再次从后页切入目标域，重载后拒绝资产读取。用新页面重读真实域并恢复。
    await next.click();
    await expect(
      view.panel.getByText("第 2 页", { exact: true }),
    ).toBeVisible();
    await expect(view.summary).toBeVisible();
    const route = "**/bff/v1/my-data/**";
    await page.route(route, (r) =>
      r.fulfill({
        status: 403,
        json: {
          code: "mydata.denied",
          message: "无权访问",
          trace_id: "offline",
          details: {},
        },
      }),
    );
    try {
      const navigation = page.waitForEvent(
        "framenavigated",
        (frame) => frame === page.mainFrame(),
      );
      await choose(all, label);
      await navigation;
      await expect(
        page.getByText("无权查看当前内容", { exact: true }),
      ).toBeVisible();
      await expect(view.panel).toHaveCount(0);
      await expect(view.summary).toHaveCount(0);
    } finally {
      await page.unroute(route);
      await page.goto("/assets");
      await page.getByLabel(/当前账号：/).click();
      await page
        .getByRole("menuitem", { name: "我的数据与关注", exact: true })
        .click();
      await expect(view.domain(fqn)).toBeEnabled();
      await choose(fqn, all);
      await expect(view.domain(all)).toBeEnabled();
      await view.checkOwned();
    }
  });
}
