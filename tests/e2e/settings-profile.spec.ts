import { expect, test } from "@playwright/test";
import { login } from "./helpers/login";
import { account, fixture, scheduled } from "./helpers/settings";
test.skip(
  !scheduled || process.env.CTX_E2E_045_BIO !== "1",
  "仅 V7 验证通过并单独授权后使用可丢弃简介夹具",
);
for (const clear of [false, true]) {
  test(
    "双窗口拒绝过期" + (clear ? "清空" : "更新") + "，重读须主动丢稿",
    async ({ page, context }) => {
      await login(page, fixture("BIO"));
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
