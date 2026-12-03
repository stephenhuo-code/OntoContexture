import { expect, test } from "@playwright/test";
import { login } from "./helpers/login";

// 007 US6：新建对话 → 工作台打开新会话
test("US6：从新建对话发起，在工作台打开该会话", async ({ page }) => {
  test.setTimeout(6 * 60_000);
  await login(page, "engineer1", "/agents/new");
  const form = page.getByRole("region", { name: "新建对话" });
  await expect(form.getByRole("combobox", { name: "Agent" })).toHaveValue("genius");
  await form.getByRole("textbox", { name: "问题" }).fill("你好，你能做什么？");
  await form.getByRole("button", { name: "开始对话" }).click();
  await expect(page).toHaveURL(/\/agents\/workbench\/c\//);
  await expect(
    page.getByRole("region", { name: "Agent 工作台" }).getByText("你好，你能做什么？"),
  ).toBeVisible({ timeout: 5 * 60_000 }); // 消息在 runner 接收后才出现，新会话含冷启动（E3：约 100 秒）
});
