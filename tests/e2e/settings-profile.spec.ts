import { expect, test } from "@playwright/test";
import { login, logout } from "./helpers/settings-login";
import { account, scheduled, waitForAccess } from "./helpers/settings";
test.use({
  trace: "off",
  screenshot: "off",
  video: "off",
  ignoreHTTPSErrors: false,
});
test.skip(
  !scheduled || process.env.CTX_E2E_045_BIO !== "1",
  "仅 V7 验证通过并单独授权后使用可丢弃简介夹具",
);
for (const clear of [false, true]) {
  test(
    "双窗口拒绝过期" + (clear ? "清空" : "更新") + "，重读须主动丢稿",
    async ({ page, context }) => {
      await login(page, "BIO_USER");
      const other = await context.newPage();
      await other.goto(page.url());
      for (const tab of [page, other]) {
        const panel = await account(tab, "个人资料");
        await panel.getByRole("button", { name: "编辑简介" }).click();
      }
      const dialog = (p: typeof page) =>
        p.getByRole("dialog", { name: "编辑简介" });
      const latest = "独立更新 " + Date.now();
      const draft = clear ? "" : "旧稿\n  保留空格 ";
      await dialog(page).getByRole("textbox").fill(draft);
      await dialog(other).getByRole("textbox").fill(latest);
      await dialog(other).getByRole("button", { name: "保存" }).click();
      await expect(other.getByText(latest, { exact: true })).toBeVisible();
      await page.bringToFront();
      const save = dialog(page).getByRole("button", { name: "保存" });
      await save.click();
      await expect(dialog(page)).toContainText("冲突");
      await expect(dialog(page)).toContainText("放弃当前草稿");
      await expect(dialog(page).getByRole("textbox")).toHaveValue(draft);
      await expect(save).toBeDisabled();
      await dialog(page).getByRole("button", { name: "重新读取" }).click();
      await expect(page.getByText(latest, { exact: true })).toBeVisible();
      await other.close();
    },
  );
}

test("简介和 049 分别保存，重登复读，撤权时关闭编辑层并清除两区原值", async ({
  page,
}) => {
  test.skip(
    process.env.CTX_E2E_045_EXTENSION !== "1",
    "须同时通过 045 和 049 个人值写入门禁",
  );
  test.setTimeout(180000);
  await login(page, "BIO_EXTENSION");
  const panel = await account(page, "个人资料");
  const marker = crypto.randomUUID();
  const bio = "简介-" + marker;
  const extension = "属性-" + marker;
  const values = panel.getByRole("region", { name: "自定义属性" });
  const edit = panel.getByRole("button", { name: "编辑简介" });
  await edit.click();
  const dialog = panel.getByRole("dialog", { name: "编辑简介" });
  await dialog.getByRole("textbox").fill(bio);
  const reloaded = page.waitForResponse(
    (r) =>
      r.url().endsWith("/custom-properties/me/values") &&
      r.request().method() === "GET",
  );
  await dialog.getByRole("button", { name: "保存" }).click();
  expect((await reloaded).status()).toBe(200);
  await expect(panel.getByText(bio, { exact: true })).toBeVisible();
  await values
    .getByRole("button", { name: "编辑 t045-text", exact: true })
    .click();
  const editor = panel.getByRole("dialog", { name: "编辑自定义属性" });
  await editor.getByRole("textbox").fill(extension);
  const profile = page.waitForResponse(
    (r) =>
      r.url().endsWith("/settings/profile") && r.request().method() === "GET",
  );
  await editor.getByRole("button", { name: "保存", exact: true }).click();
  expect((await (await profile).json()).core.description).toBe(bio);
  await expect(values).toContainText(extension);
  await page.keyboard.press("Escape");
  await logout(page);
  await login(page, "BIO_EXTENSION");
  await account(page, "个人资料");
  await expect(values).toContainText(extension);
  await expect(panel.getByText(bio, { exact: true })).toBeVisible();
  await edit.click();
  await dialog.getByRole("textbox").fill("未提交-" + marker);
  await waitForAccess(page, "撤销 BIO_EXTENSION 本人 ViewAll", "denied");
  await expect(panel).toContainText("无权访问此分区");
  await expect(dialog).toHaveCount(0);
  await expect(panel).not.toContainText(marker);
  await expect(values).toHaveCount(0);
});
