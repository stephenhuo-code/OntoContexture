import { expect, test, type Page, type Locator } from "@playwright/test";
import { account, fixture, scheduled } from "./helpers/settings";
import { APP_ORIGIN, login } from "./helpers/login";

// 每个用例使用新的隔离快照。只有对应路径单独获准且生产门禁已通过后才运行。
test.use({ trace: "off", video: "off", screenshot: "off" });
function gate(scope: "VALUE" | "EDIT" | "APPEND") {
  test.skip(
    !scheduled || process.env["CTX_E2E_049_" + scope] !== "1",
    "等待对应写能力核准及隔离窗口",
  );
}
const key = "t049.key",
  number = "t049.a~/0";
const button = (where: Locator, name: string) =>
  where.getByRole("button", { name, exact: true });
async function open(page: Page, management: boolean) {
  const panel = await account(page, management ? "设置" : "个人资料");
  if (management) {
    if (page.viewportSize()?.width === 390)
      await button(panel, "打开导航").click();
    await button(
      panel.getByRole("navigation", { name: "设置分区" }),
      "自定义属性",
    ).click();
  }
  const section = panel.getByRole("region", { name: "自定义属性" });
  await expect(section.getByRole("listitem").first()).toBeVisible();
  return section;
}
async function editor(section: Locator, name: string, management = false) {
  const trigger = button(section, "编辑 " + name);
  await trigger.focus();
  await trigger.press("Enter");
  const dialog = section.getByRole("dialog", {
    name: management ? "编辑属性" : "编辑自定义属性",
  });
  await expect(dialog).toBeVisible();
  await expect(dialog.locator("input:enabled").first()).toBeFocused();
  expect(await dialog.evaluate((n) => n.scrollWidth <= n.clientWidth)).toBe(
    true,
  );
  return dialog;
}
async function save(dialog: Locator) {
  await button(dialog, "保存").click();
  await expect(dialog).toHaveCount(0);
}
async function peer(page: Page) {
  const second = await page.context().newPage();
  await second.goto(page.url());
  return second;
}
for (const width of [1280, 390]) {
  test.describe("已核准属性编辑 " + width, () => {
    test.use({ viewport: { width, height: 844 } });
    for (const management of [false, true]) {
      test(
        (management ? "US1" : "US2") + " 取消、Esc 与失败重试",
        async ({ page }) => {
          gate(management ? "EDIT" : "VALUE");
          await login(
            page,
            fixture(management ? "CP_EDIT_RETRY" : "CP_VALUE_RETRY"),
          );
          const section = await open(page, management);
          const writes: string[] = [];
          page.on("request", (r) => {
            if (
              r.method() === "PATCH" &&
              r.url().includes("/bff/v1/custom-properties/")
            )
              writes.push(r.method());
          });
          const dialog = await editor(section, key, management);
          const field = management
            ? dialog.getByLabel("描述")
            : dialog.getByRole("textbox");
          await field.fill("discard");
          await page.keyboard.press("Escape");
          await expect(button(section, "编辑 " + key)).toBeFocused();
          await editor(section, key, management);
          await expect(field).not.toHaveValue("discard");
          await button(dialog, "取消").click();
          expect(writes).toHaveLength(0);
          await editor(section, key, management);
          await field.fill("  t049  retry  ");
          await button(dialog, "保存").click();
          await expect(dialog.getByRole("alert")).toContainText("重试");
          await expect(field).toHaveValue("  t049  retry  ");
          await save(dialog);
          const row = section.getByRole("listitem").filter({ hasText: key });
          await expect(row).toBeVisible();
          expect(await row.textContent()).toContain("t049  retry");
          expect(writes).toHaveLength(2);
        },
      );
    }
    for (const mode of ["同字段", "异字段", "重排", "目标消失"]) {
      test("US1 旧稿 " + mode, async ({ page }) => {
        gate("EDIT");
        await login(
          page,
          fixture(
            mode === "目标消失"
              ? "CP_REMOVED"
              : mode === "重排"
                ? "CP_REORDER"
                : "CP_EDIT",
          ),
        );
        const section = await open(page, true);
        const before = await section
          .getByRole("listitem")
          .filter({ hasText: "t049.neighbor" })
          .innerText();
        const old = await editor(section, key, true);
        await expect(old.getByLabel("属性名")).toBeDisabled();
        await expect(old.getByLabel("类型")).toBeDisabled();
        await old.getByLabel("描述").fill("t049 stale");
        if (mode === "同字段" || mode === "异字段") {
          const other = await peer(page);
          const fresh = await editor(await open(other, true), key, true);
          await (
            mode === "同字段"
              ? fresh.getByLabel("描述")
              : fresh.getByLabel(/显示名/)
          ).fill("t049 latest");
          await save(fresh);
          await other.close();
        }
        await button(old, "保存").click();
        await expect(old.getByRole("alert")).toContainText(
          mode === "目标消失" ? "不存在" : "冲突",
        );
        await expect(old.getByLabel("描述")).toHaveValue("t049 stale");
        await button(old, "重新读取").click();
        await expect(
          section.getByRole("listitem").filter({ hasText: "t049.neighbor" }),
        ).toHaveText(before, { useInnerText: true });
        await expect(section).not.toContainText("t049 stale");
      });
    }
    test("US1 双授权同名追加", async ({ page }) => {
      gate("APPEND");
      await login(page, fixture("CP_BOTH"));
      const other = await peer(page);
      const first = await open(page, true),
        second = await open(other, true);
      for (const section of [first, second]) {
        await button(section, "新增属性").click();
        await section.getByLabel("属性名", { exact: true }).fill("t049.new");
        await section
          .getByLabel("描述")
          .fill(section === first ? "first" : "second");
      }
      const send = async (tab: Page, section: Locator) => {
        const response = tab.waitForResponse(
          (r) =>
            r.request().method() === "POST" &&
            new URL(r.url()).pathname ===
              "/bff/v1/custom-properties/definitions/user",
        );
        await button(section, "保存").click();
        return (await response).status();
      };
      const statuses = await Promise.all([
        send(page, first),
        send(other, second),
      ]);
      expect([...statuses].sort()).toEqual([200, 409]);
      const firstWon = statuses[0] === 200;
      const loser = firstWon ? second : first;
      await expect((firstWon ? first : second).getByRole("dialog")).toHaveCount(
        0,
      );
      await expect(loser.getByRole("alert")).toContainText(/已存在|冲突/);
      await expect(loser.getByLabel("描述")).toHaveValue(
        firstWon ? "second" : "first",
      );
      await other.close();
      await page.reload();
      const rows = (await open(page, true))
        .getByRole("listitem")
        .filter({ hasText: "t049.new" });
      await expect(rows).toHaveCount(1);
      await expect(rows).toContainText(firstWon ? "first" : "second");
    });
    test("US2 单项清空保留邻项和另一人，047 详情无写入口", async ({
      page,
      browser,
    }) => {
      gate("VALUE");
      test.skip(process.env.CTX_E2E_047 !== "1", "等待 047 专项身份");
      const actor = fixture("CP_VALUE_EDIT"),
        target = fixture("CP_VALUE_OTHER");
      expect(actor).not.toBe(target);
      const other = await browser.newPage({
        baseURL: APP_ORIGIN,
        ignoreHTTPSErrors: true,
        viewport: { width, height: 844 },
      });
      try {
        await login(other, target);
        const snapshot = async () => {
          const response = await other.request.get(
            "/bff/v1/custom-properties/me/values",
          );
          expect(response.status()).toBe(200);
          return (await response.json()).items;
        };
        const before = await snapshot();
        expect(before.length).toBeGreaterThan(0);
        await login(page, actor);
        const section = await open(page, false);
        const neighbor = section
          .getByRole("listitem")
          .filter({ hasText: number });
        const unchanged = await neighbor.textContent();
        const dialog = await editor(section, key);
        await expect(dialog.getByRole("textbox")).not.toHaveValue("");
        await dialog.getByRole("textbox").fill("  ");
        await save(dialog);
        await expect(
          section.getByRole("listitem").filter({ hasText: key }),
        ).toContainText("未填写");
        expect(await neighbor.textContent()).toBe(unchanged);
        expect(await snapshot()).toEqual(before);
        await page.keyboard.press("Escape");
        await page.reload();
        const panel = await account(page, "设置");
        if (width === 390) await button(panel, "打开导航").click();
        const requests: string[] = [];
        page.on("request", (r) => {
          const path = new URL(r.url()).pathname;
          if (
            path.startsWith("/bff/v1/custom-properties/") ||
            (path.startsWith("/bff/v1/members/") && r.method() !== "GET")
          )
            requests.push(r.method());
        });
        await button(panel, "成员与团队").click();
        const search = panel.getByRole("searchbox", {
          name: "搜索姓名或用户名",
        });
        await search.fill(target);
        await panel.getByText(target, { exact: true }).first().click();
        const detail = page.getByRole("dialog", { name: "成员详情" });
        await expect(detail.getByText(target, { exact: true })).toBeVisible();
        await expect(
          detail.getByRole("button", { name: /编辑|保存|清空/ }),
        ).toHaveCount(0);
        await page.keyboard.press("Escape");
        await expect(search).toHaveValue(target);
        expect(requests).toEqual([]);
      } finally {
        await other.close();
      }
    });
    test("US2 末项清空、重填零与整数边界", async ({ page }) => {
      gate("VALUE");
      await login(page, fixture("CP_VALUE_LAST"));
      const section = await open(page, false);
      for (const [raw, value] of [
        ["   ", "未填写"],
        ["-000", "0"],
        ["9007199254740991", "9007199254740991"],
        ["", "未填写"],
      ]) {
        const dialog = await editor(section, number);
        await dialog.getByRole("textbox").fill("9007199254740992");
        await button(dialog, "保存").click();
        await expect(dialog.getByRole("alert")).toContainText(
          "9007199254740991",
        );
        await dialog.getByRole("textbox").fill(raw);
        await save(dialog);
        await expect(
          section
            .getByRole("listitem")
            .filter({ hasText: number })
            .getByText(value, { exact: true }),
        ).toBeVisible();
      }
    });
    for (const mode of ["覆盖", "清空", "不同键", "简介"]) {
      test("US2 双窗 " + mode, async ({ page }) => {
        gate("VALUE");
        if (mode === "简介")
          test.skip(
            process.env.CTX_E2E_045_BIO !== "1",
            "等待 045 简介写入核准",
          );
        await login(page, fixture("CP_VALUE_EDIT"));
        const section = await open(page, false);
        const old = await editor(section, key);
        const draft = mode === "清空" ? "" : "stale";
        await old.getByRole("textbox").fill(draft);
        const other = await peer(page);
        const second = await open(other, false);
        if (mode === "简介") {
          await other.getByRole("button", { name: "编辑简介" }).click();
          const bio = other.getByRole("dialog", { name: "编辑简介" });
          await bio.getByRole("textbox").fill("t049 bio");
          await save(bio);
        } else {
          const fresh = await editor(second, mode === "不同键" ? number : key);
          await fresh
            .getByRole("textbox")
            .fill(mode === "不同键" ? "42" : "  t049  latest  ");
          await save(fresh);
        }
        await other.close();
        await button(old, "保存").click();
        await expect(old.getByRole("alert")).toContainText("冲突");
        await expect(old.getByRole("textbox")).toHaveValue(draft);
        await button(old, "重新读取").click();
        await expect(old).toHaveCount(0);
        await expect(section.getByRole("listitem").first()).toBeVisible();
        await expect(section).not.toContainText("stale");
        if (mode === "覆盖" || mode === "清空")
          expect(await section.textContent()).toContain("t049  latest");
        if (mode === "不同键")
          await expect(section.getByText("42", { exact: true })).toBeVisible();
        if (mode === "简介") {
          await page.reload();
          await open(page, false);
          await expect(
            page.getByText("t049 bio", { exact: true }),
          ).toBeVisible();
        }
      });
    }
  });
}
