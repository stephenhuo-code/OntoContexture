import { expect, test, type Page } from "@playwright/test";
import { APP_ORIGIN, login } from "./helpers/login";
import { myDataView } from "./helpers/my-data";
import { account, fixture } from "./helpers/settings";

test.skip(process.env.CTX_E2E_048 !== "1", "仅限预约的隔离夹具");
test.describe.configure({ retries: 0, timeout: 180000 });
test.use({ trace: "off" });

async function enter(page: Page, user: string) {
  await login(page, user, "/assets");
  await page.getByLabel(/当前账号：/).click();
  await page
    .getByRole("menuitem", { name: "我的数据与关注", exact: true })
    .click();
  const view = myDataView(page);
  await view.checkOwned();
  return view;
}

test("048 全部非表类型只读，047 同组表摘要只读", async ({ page }) => {
  const view = await enter(page, fixture("ADMIN"));
  const kinds = await view.type
    .locator("option")
    .evaluateAll((nodes) =>
      nodes
        .map((n) => (n as HTMLOptionElement).value)
        .filter((k) => k && k !== "table"),
    );
  expect(new Set(kinds).size).toBe(23);
  const action = /^(取消)?关注$/;
  for (const kind of kinds) {
    const loaded = page.waitForResponse(
      (r) =>
        r.url().endsWith("/my-data/summary") &&
        r.request().postDataJSON().asset.entityType === kind,
    );
    await view.type.selectOption(kind);
    const result = await loaded;
    expect(result.status()).toBe(200);
    const summary = await result.json();
    expect(summary.canChangeFollow).toBe(false);
    await expect(view.summary).toContainText(summary.item.name);
    await expect(view.panel.getByRole("button", { name: action })).toHaveCount(
      0,
    );
  }
  await page.keyboard.press("Escape");
  await expect(view.panel).toHaveCount(0);
  const panel = await account(page, "设置");
  await panel.getByRole("button", { name: "成员与团队", exact: true }).click();
  await panel
    .getByRole("navigation", { name: "成员分类" })
    .getByRole("button", { name: "团队" })
    .click();
  const tree = panel.getByRole("navigation", { name: "团队树" });
  const path = process.env.CTX_E2E_048_GROUP_PATH?.split("/");
  if (!path?.every((n) => n.trim())) throw Error("需要 047 可见团队路径");
  for (const name of path.slice(0, -1))
    await tree
      .getByRole("button", { name: "展开" + name, exact: true })
      .click();
  await tree.getByRole("button", { name: path.at(-1)!, exact: true }).click();
  await expect(tree).toHaveCount(0);
  await panel.getByRole("tab", { name: "资产", exact: true }).click();
  const table = process.env.CTX_E2E_048_TABLE_FQN;
  if (!table) throw Error("需要同组表全名");
  await panel.getByText(table + " · table", { exact: true }).click();
  await expect(panel.getByLabel("资产摘要")).toContainText(table);
  await expect(panel.getByRole("button", { name: action })).toHaveCount(0);
});

test("048 两人先后关注及取消同一自有表，延迟核对无重发", async ({
  browser,
}) => {
  test.skip(
    process.env.CTX_E2E_048_G4 !== "approved",
    "待 G4 及专用延迟场景批准",
  );
  const id = process.env.CTX_E2E_048_TABLE_ID;
  if (!id || !/^[a-f0-9]{8}(-[a-f0-9]{4}){3}-[a-f0-9]{12}$/.test(id))
    throw Error("需要双方自有的专用表 UUID");
  const users = [fixture("ADMIN"), fixture("MEMBER")];
  expect(users[0]).not.toEqual(users[1]);
  const pages: Page[] = [];
  const endpoint = "/bff/v1/my-data/tables/" + id + "/follow";
  // 每次点击只准发往已预约的表一次。未知结果时停测，由夹具负责人核实后恢复。
  async function prepare(user: string) {
    const page = await browser.newPage({ baseURL: APP_ORIGIN });
    pages.push(page);
    const writes: string[] = [];
    let permit = "";
    await page.route("**/my-data/**", async (route) => {
      const req = route.request(),
        method = req.method();
      if (!["PUT", "DELETE", "PATCH"].includes(method)) return route.continue();
      writes.push(method);
      if (
        method !== permit ||
        req.url() !== APP_ORIGIN + endpoint ||
        req.postData() !== null
      )
        return route.abort();
      permit = "";
      return route.continue();
    });
    const view = await enter(page, user);
    const counts = view.panel.locator(".md-counts strong");
    await expect(counts).toHaveText([/^\d+$/, /^\d+$/, /^\d+$/]);
    const before = await counts.allTextContents();
    async function select(following: boolean) {
      const response = page.waitForResponse(
        (r) =>
          r.url().endsWith("/my-data/summary") &&
          r.request().postDataJSON().asset.id === id &&
          r.request().postDataJSON().search.type === "table",
      );
      await view.type.selectOption("table");
      const data = await (await response).json();
      expect(data.item.follow).toBe(following ? "following" : "absent");
      expect(data.canChangeFollow).toBe(true);
      await expect(view.summary).toContainText(data.item.name);
    }
    await select(false);
    async function change(target: boolean) {
      const method = target ? "PUT" : "DELETE";
      const count = writes.length;
      const button = view.panel.getByRole("button", {
        name: target ? "关注" : "取消关注",
        exact: true,
      });
      const received = page.waitForResponse(
        (r) =>
          r.url() === APP_ORIGIN + endpoint && r.request().method() === method,
      );
      permit = method;
      await button.click();
      const receipt = await (await received).json();
      expect(receipt).toMatchObject({
        outcome: { status: "completed" },
        relation: { following: target, indexStatus: "lagging" },
      });
      await expect(
        view.panel.getByText("关注变更已保存，列表同步中"),
      ).toBeVisible();
      if (target) {
        await view.following.click();
        await select(true);
      } else {
        await expect(view.summary).toHaveCount(0);
        await view.owned.click();
        await select(false);
      }
      for (const failure of [true, false]) {
        const read = page.waitForResponse(
          (r) =>
            r.url() === APP_ORIGIN + endpoint && r.request().method() === "GET",
        );
        await view.recheck.click();
        const result = await read;
        if (failure) {
          expect([502, 503, 504]).toContain(result.status());
          await expect(view.recheck).toBeVisible();
        } else {
          expect(await result.json()).toEqual({
            following: target,
            indexStatus: "synced",
          });
          await expect(view.recheck).toHaveCount(0);
        }
      }
      expect(writes).toHaveLength(count + 1);
      if (!target) await expect(counts).toHaveText(before);
    }
    async function verify(expected: boolean) {
      const result = await page.request.get(APP_ORIGIN + endpoint, {
        maxRedirects: 0,
      });
      expect(result.status()).toBe(200);
      expect((await result.json()).following).toBe(expected);
    }
    return { change, verify, writes };
  }
  try {
    const a = await prepare(users[0]),
      b = await prepare(users[1]);
    for (const target of [true, false]) {
      await a.change(target);
      await b.verify(!target);
      await b.change(target);
      await a.verify(target);
      await b.verify(target);
    }
    for (const actor of [a, b]) expect(actor.writes).toEqual(["PUT", "DELETE"]);
  } finally {
    for (const page of pages) await page.context().close();
  }
});
