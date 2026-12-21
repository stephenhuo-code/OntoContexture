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
async function open(page: Page, management: boolean, category = "用户") {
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
  if (management) {
    const key =
      category === "用户"
        ? "user"
        : category === "表"
          ? "table"
          : "glossaryTerm";
    const loaded = page.waitForResponse(
      (r) =>
        r.request().method() === "GET" &&
        new URL(r.url()).pathname ===
          "/bff/v1/custom-properties/definitions/" + key,
    );
    await button(section, category).click();
    expect((await loaded).status()).toBe(200);
    await expect(
      section.getByRole("heading", { name: category, exact: true }),
    ).toBeVisible();
  }
  await expect(
    section
      .locator(management ? "tbody tr[data-property]" : ".cp-list > li")
      .first(),
  ).toBeVisible();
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
const rowFor = (section: Locator, name: string) =>
  section
    .locator("tbody tr[data-property], .cp-list > li")
    .filter({ hasText: name });
function entry(page: Page) {
  const url = new URL(page.url());
  url.hash = "";
  return url.href;
}
async function reopen(page: Page, management: boolean, category = "用户") {
  await page.goto(entry(page));
  await page.reload();
  return open(page, management, category);
}
function observe(page: Page) {
  const statuses: number[] = [];
  const attempts: string[] = [];
  const prefix = "/bff/v1/custom-properties/";
  page.on("request", (r) => {
    if (new URL(r.url()).pathname.startsWith(prefix) && r.method() !== "GET")
      attempts.push(r.method());
  });
  page.on("response", (r) => {
    if (
      new URL(r.url()).pathname.startsWith(prefix) &&
      r.request().method() !== "GET"
    )
      statuses.push(r.status());
  });
  return { statuses, attempts };
}
async function peer(page: Page) {
  const second = await page.context().newPage();
  await second.goto(entry(page));
  return second;
}
for (const width of [1280, 390]) {
  test.describe("已核准属性编辑 " + width, () => {
    test.use({ viewport: { width, height: 844 } });
    for (const category of ["用户", "表", "术语"]) {
      for (const [kind, label] of [
        ["string", "文本"],
        ["integer", "整数"],
      ]) {
        test("US1 创建、搜索与重开 " + category + label, async ({ page }) => {
          gate("APPEND");
          gate("EDIT");
          await login(page, fixture("CP_BOTH"));
          async function select(section: Locator) {
            await expect(rowFor(section, "t049.enum")).toContainText("只读");
            await expect(
              rowFor(section, "t049.enum").getByRole("button"),
            ).toHaveCount(0);
          }
          const section = await open(page, true, category);
          await select(section);
          const before = await rowFor(section, "t049.enum").innerText();
          const { statuses, attempts } = observe(page);
          await button(section, "新增属性").click();
          const form = section.getByRole("dialog");
          await form.getByLabel("属性名", { exact: true }).fill("t049.new");
          await form.getByLabel("类型").selectOption(kind);
          await form.getByLabel("描述").fill("t049 original");
          await save(form);
          const added = rowFor(section, "t049.new");
          await expect(added).toContainText("t049 original");
          await section.getByRole("searchbox").fill("t049.new");
          await expect(
            section.locator("tbody tr[data-property], .cp-list > li"),
          ).toHaveCount(1);
          const edit = await editor(section, "t049.new", true);
          await expect(edit.getByLabel("属性名", { exact: true })).toHaveValue(
            "t049.new",
          );
          await expect(edit.getByLabel("类型")).toHaveValue(kind);
          await edit.getByLabel("描述").fill("t049 revised");
          await save(edit);
          await expect(added).toContainText("t049 revised");
          const latest = await reopen(page, true, category);
          await select(latest);
          await expect(added).toHaveCount(1);
          await expect(added).toContainText(label);
          await expect(added).toContainText("t049 revised");
          await expect(rowFor(latest, "t049.enum")).toHaveText(before, {
            useInnerText: true,
          });
          expect(attempts).toEqual(["POST", "PATCH"]);
          expect(statuses).toEqual([200, 200]);
        });
      }
    }
    for (const scope of ["VALUE", "EDIT"] as const) {
      for (const result of ["PENDING", "PROGRESS", "UNKNOWN"]) {
        test(
          (scope === "VALUE" ? "US2" : "US1") + " 保存结果 " + result,
          async ({ page }) => {
            gate(scope);
            await login(page, fixture("CP_" + scope + "_" + result));
            const management = scope === "EDIT";
            const section = await open(page, management);
            const { attempts, statuses } = observe(page);
            const dialog = await editor(section, key, management);
            const input = management
              ? dialog.getByLabel("描述")
              : dialog.getByRole("textbox");
            await input.fill("t049 waiting");
            await button(dialog, "保存").click();
            if (result === "UNKNOWN")
              await expect(dialog.getByRole("alert")).toContainText(
                "保存结果未确认",
              );
            else
              await expect(dialog.getByRole("status")).toContainText(
                result === "PENDING" ? "等待审批" : "正在后台处理",
              );
            await expect(input).toHaveValue("t049 waiting");
            await expect(input).toBeDisabled();
            await expect(button(dialog, "保存")).toHaveCount(0);
            await button(dialog, "重新读取").click();
            await expect(dialog).toHaveCount(0);
            await expect(rowFor(section, key)).toBeVisible();
            expect(attempts).toEqual(["PATCH"]);
            expect(statuses).toEqual([result === "UNKNOWN" ? 502 : 200]);
          },
        );
      }
    }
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
          const { attempts: writes, statuses } = observe(page);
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
          const row = section
            .locator("tbody tr[data-property], .cp-list > li")
            .filter({ hasText: key });
          await expect(row).toBeVisible();
          expect(await row.textContent()).toContain("t049  retry");
          expect(writes).toEqual(["PATCH", "PATCH"]);
          expect(statuses).toEqual([422, 200]);
          const persisted = rowFor(await reopen(page, management), key);
          await expect(persisted).toBeVisible();
          expect(await persisted.textContent()).toContain("t049  retry");
        },
      );
    }
    test("US1 新增取消、失败后保留整数草稿再试", async ({ page }) => {
      gate("APPEND");
      await login(page, fixture("CP_BOTH_RETRY"));
      const section = await open(page, true);
      const before = await rowFor(section, "t049.neighbor").innerText();
      const { attempts, statuses } = observe(page);
      const add = button(section, "新增属性");
      await add.click();
      const draft = section.getByRole("dialog");
      const name = draft.getByLabel("属性名", { exact: true });
      await name.fill("discard");
      await button(draft, "取消").click();
      await expect(add).toBeFocused();
      expect(attempts).toEqual([]);
      await add.click();
      await expect(name).toHaveValue("");
      await name.fill("t049.new");
      await draft.getByLabel("类型").selectOption("integer");
      await draft.getByLabel("描述").fill("retry append");
      await button(draft, "保存").click();
      await expect(draft.getByRole("alert")).toContainText("重试");
      await expect(name).toHaveValue("t049.new");
      await expect(draft.getByLabel("类型")).toHaveValue("integer");
      await expect(draft.getByLabel("描述")).toHaveValue("retry append");
      await save(draft);
      expect(statuses).toEqual([422, 200]);
      expect(attempts).toEqual(["POST", "POST"]);
      const latest = await reopen(page, true);
      const added = rowFor(latest, "t049.new");
      await expect(added).toHaveCount(1);
      await expect(added).toContainText("整数");
      await expect(added).toContainText("retry append");
      await expect(rowFor(latest, "t049.neighbor")).toHaveText(before, {
        useInnerText: true,
      });
    });
    for (const scope of ["APPEND", "EDIT", "VALUE"] as const) {
      test(
        (scope === "VALUE" ? "US2" : "US1") + " 保存时撤权 " + scope,
        async ({ page }) => {
          gate(scope);
          await login(page, fixture("CP_" + scope + "_REVOKED"));
          const management = scope !== "VALUE";
          const section = await open(page, management);
          const { attempts, statuses } = observe(page);
          if (scope === "APPEND") await button(section, "新增属性").click();
          const dialog =
            scope === "APPEND"
              ? section.getByRole("dialog")
              : await editor(section, key, management);
          if (scope === "APPEND")
            await dialog.getByLabel("属性名", { exact: true }).fill("t049.new");
          await (
            management ? dialog.getByLabel("描述") : dialog.getByRole("textbox")
          ).fill("t049 revoked");
          await save(dialog);
          expect(statuses).toEqual([403]);
          await expect(rowFor(section, key)).toBeVisible();
          await expect(
            button(section, scope === "APPEND" ? "新增属性" : "编辑 " + key),
          ).toHaveCount(0);
          const latest = await reopen(page, management);
          await expect(latest).not.toContainText("t049 revoked");
          if (scope === "APPEND")
            await expect(rowFor(latest, "t049.new")).toHaveCount(0);
          expect(attempts).toEqual([scope === "APPEND" ? "POST" : "PATCH"]);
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
          .locator("tbody tr[data-property], .cp-list > li")
          .filter({ hasText: "t049.neighbor" })
          .innerText();
        const old = await editor(section, key, true);
        await expect(old.getByLabel("属性名")).toBeDisabled();
        await expect(old.getByLabel("类型")).toBeDisabled();
        const stale =
          mode === "异字段" ? old.getByLabel(/显示名/) : old.getByLabel("描述");
        await stale.fill("t049 stale");
        const { statuses } = observe(page);
        if (mode === "同字段" || mode === "异字段") {
          const other = await peer(page);
          const fresh = await editor(await open(other, true), key, true);
          await fresh.getByLabel("描述").fill("t049 latest");
          await save(fresh);
          await other.close();
        }
        await button(old, "保存").click();
        await expect(old.getByRole("alert")).toContainText(
          mode === "目标消失" ? "不存在" : "冲突",
        );
        await expect(stale).toHaveValue("t049 stale");
        expect(statuses).toEqual([mode === "目标消失" ? 404 : 409]);
        await button(old, "重新读取").click();
        await expect(
          section
            .locator("tbody tr[data-property], .cp-list > li")
            .filter({ hasText: "t049.neighbor" }),
        ).toHaveText(before, { useInnerText: true });
        await expect(section).not.toContainText("t049 stale");
        if (mode === "目标消失")
          await expect(rowFor(section, key)).toHaveCount(0);
        if (mode === "同字段" || mode === "异字段") {
          await expect(rowFor(section, key)).toContainText("t049 latest");
          const retry = await editor(section, key, true);
          await expect(retry.getByLabel("描述")).toHaveValue("t049 latest");
          await retry.getByLabel(/显示名/).fill("t049 retained");
          await save(retry);
          expect(statuses).toEqual([409, 200]);
          const latest = await reopen(page, true);
          await expect(rowFor(latest, key)).toContainText("t049 latest");
          await expect(rowFor(latest, key)).toContainText("t049 retained");
          await expect(rowFor(latest, "t049.neighbor")).toHaveText(before, {
            useInnerText: true,
          });
        }
      });
    }
    test("US1 双授权同名追加", async ({ page }) => {
      gate("APPEND");
      await login(page, fixture("CP_BOTH"));
      const other = await peer(page);
      const first = await open(page, true),
        second = await open(other, true);
      const before = await rowFor(first, "t049.neighbor").innerText();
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
      const latest = await reopen(page, true);
      await expect(rowFor(latest, "t049.neighbor")).toHaveText(before, {
        useInnerText: true,
      });
      const rows = latest
        .locator("tbody tr[data-property], .cp-list > li")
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
    test("US2 整数无损范围与只读邻项", async ({ page }) => {
      gate("VALUE");
      await login(page, fixture("CP_VALUE_EDIT"));
      const section = await open(page, false);
      const { attempts, statuses } = observe(page);
      const initial = await rowFor(section, number).innerText();
      const huge = rowFor(section, "t049.huge");
      const unsupported = rowFor(section, "t049.enum");
      await expect(huge).toContainText("9007199254740993");
      const original = await unsupported.innerText();
      for (const row of [huge, unsupported]) {
        await expect(row).toContainText("只读");
        await expect(row.getByRole("button")).toHaveCount(0);
      }
      const dialog = await editor(section, number);
      const input = dialog.getByRole("textbox");
      for (const raw of [
        "-9007199254740992",
        "9007199254740992",
        "9007199254740993",
        "1.00000000000000001",
        "1e3",
        "+1",
      ]) {
        await input.fill(raw);
        await button(dialog, "保存").click();
        await expect(dialog.getByRole("alert")).toContainText(
          "9007199254740991",
        );
        await expect(input).toHaveValue(raw);
      }
      expect(attempts).toEqual([]);
      await button(dialog, "取消").click();
      await reopen(page, false);
      await expect(rowFor(section, number)).toHaveText(initial, {
        useInnerText: true,
      });
      for (const value of ["-9007199254740991", "9007199254740991", "0"]) {
        await editor(section, number);
        await input.fill(value);
        await save(dialog);
        await reopen(page, false);
        await expect(
          rowFor(section, number).getByText(value, { exact: true }),
        ).toBeVisible();
        await expect(huge).toContainText("9007199254740993");
        await expect(unsupported).toHaveText(original, { useInnerText: true });
      }
      expect(statuses).toEqual([200, 200, 200]);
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
        const old = await editor(section, number);
        const { statuses } = observe(page);
        const draft = mode === "清空" ? "" : "73";
        await old.getByRole("textbox").fill(draft);
        const other = await peer(page);
        const second = await open(other, false);
        if (mode === "简介") {
          await other.getByRole("button", { name: "编辑简介" }).click();
          const bio = other.getByRole("dialog", { name: "编辑简介" });
          await bio.getByRole("textbox").fill("t049 bio");
          await save(bio);
        } else {
          const fresh = await editor(second, mode === "不同键" ? key : number);
          await fresh
            .getByRole("textbox")
            .fill(mode === "不同键" ? "  t049  latest  " : "0");
          await save(fresh);
        }
        await other.close();
        await button(old, "保存").click();
        await expect(old.getByRole("alert")).toContainText("冲突");
        await expect(old.getByRole("textbox")).toHaveValue(draft);
        await button(old, "重新读取").click();
        await expect(old).toHaveCount(0);
        await expect(section.getByRole("listitem").first()).toBeVisible();
        expect(statuses).toEqual([409]);
        if (mode === "覆盖" || mode === "清空")
          await expect(
            rowFor(section, number).getByText("0", { exact: true }),
          ).toBeVisible();
        if (mode === "不同键")
          expect(await rowFor(section, key).textContent()).toContain(
            "t049  latest",
          );
        const retry = await editor(section, number);
        await retry.getByRole("textbox").fill(draft);
        await save(retry);
        expect(statuses).toEqual([409, 200]);
        const latest = await reopen(page, false);
        await expect(
          rowFor(latest, number).getByText(draft || "未填写", { exact: true }),
        ).toBeVisible();
        if (mode === "不同键")
          expect(await rowFor(latest, key).textContent()).toContain(
            "t049  latest",
          );
        if (mode === "简介") {
          await expect(
            page.getByText("t049 bio", { exact: true }),
          ).toBeVisible();
        }
      });
    }
  });
}
