import { expect, test } from "@playwright/test";
import { login } from "./helpers/login";
import { selectTable } from "./helpers/agent";

// 007 US2：助手 → 在工作台继续 → 追问 → 返回资产页 → 状态保留 → 打开助手看到追问
const TABLE = "devtest-mes.default.mes.work_order";

test("US2：在工作台继续同一会话，返回后资产页状态保留", async ({ page }) => {
  test.setTimeout(10 * 60_000);
  await login(page, "engineer1", "/assets");
  const box = page.getByRole("searchbox", { name: "搜索数据资产" });
  await box.fill("work_order");
  await box.press("Enter");
  await selectTable(page);
  await page.getByRole("button", { name: "就此资产提问" }).click();
  const panel = page.getByRole("complementary", { name: "页面助手" });
  await panel.getByRole("textbox", { name: "输入问题" }).fill("这张表做什么用？");
  await panel.getByRole("textbox", { name: "输入问题" }).press("Enter");
  await expect(panel.getByRole("region", { name: "来源" })).toBeVisible({ timeout: 6 * 60_000 });
  await panel.getByRole("button", { name: "在工作台继续" }).click();
  await expect(page).toHaveURL(/\/agents\/workbench\/c\//);
  const workbench = page.getByRole("region", { name: "Agent 工作台" });
  // 工作台（上游英文界面）中能看到页面上下文前缀（D8）
  await expect(workbench.getByText("[页面上下文] 数据表", { exact: false })).toBeVisible({ timeout: 3 * 60_000 });
  await workbench.getByRole("textbox").last().fill("请再列出字段名");
  await workbench.getByRole("textbox").last().press("Enter");
  // 经一级导航返回资产页（工作台内的会话导航会增加历史记录）
  await page.getByRole("navigation", { name: "一级导航" }).getByRole("link", { name: "资产" }).click();
  await expect(page.getByRole("searchbox", { name: "搜索数据资产" })).toHaveValue("work_order");
  // 助手打开状态随页面状态保留；未打开时再打开
  const assistant = page.getByRole("complementary", { name: "页面助手" });
  if (!(await assistant.isVisible()))
    await page.getByRole("button", { name: "页面助手", exact: true }).click();
  await expect(
    assistant.getByText("请再列出字段名"),
  ).toBeVisible({ timeout: 3 * 60_000 });
});
