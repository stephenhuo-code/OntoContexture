import { expect, test } from "@playwright/test";
import { login } from "./helpers/login";
import { selectTable } from "./helpers/agent";

// 007 US1 端到端（真实环境：云端已部署 Omnigent、模型 key 已配置、开发态元数据已导入）。
// 断言以 OM 实际数据与 Agent 实际工具调用为准，不基于原型示例值。
const TABLE = "devtest-mes.default.mes.work_order";

test.describe.configure({ mode: "serial" });

for (const width of [1280, 768, 390]) {
  test(`US1（${width}px）：选中表 → 就此资产提问 → 回答出现且来源 FQN 正确`, async ({ page }) => {
    test.setTimeout(8 * 60_000);
    await page.setViewportSize({ width, height: 900 });
    await login(page, "engineer1", "/assets");
    const box = page.getByRole("searchbox", { name: "搜索数据资产" });
    await box.fill("work_order");
    await box.press("Enter");
    await selectTable(page);
    await page.getByRole("button", { name: "就此资产提问" }).click();
    const panel = page.getByRole("complementary", { name: "页面助手" });
    await expect(panel.getByText(`发送时附带：数据表`)).toBeVisible();
    await panel.getByRole("textbox", { name: "输入问题" }).fill("这张表有哪些字段？");
    const sent = Date.now();
    await panel.getByRole("textbox", { name: "输入问题" }).press("Enter");
    // T085：发送后 2 秒内出现处理中反馈
    await expect(panel.getByText("正在处理…")).toBeVisible({ timeout: 2_000 });
    expect(Date.now() - sent).toBeLessThan(2_000);
    const sources = panel.getByRole("region", { name: "来源" });
    await expect(sources.getByText(TABLE)).toBeVisible({ timeout: 6 * 60_000 });
    await expect(panel.getByText(`附带：数据表`).first()).toBeVisible();
  });
}

test("T085：首个会话之后，单资产元数据提问 30 秒内完成", async ({ page }) => {
  test.setTimeout(6 * 60_000);
  await login(page, "engineer1", "/assets");
  const box = page.getByRole("searchbox", { name: "搜索数据资产" });
  await box.fill("work_order");
  await box.press("Enter");
  await selectTable(page);
  await page.getByRole("button", { name: "就此资产提问" }).click();
  const panel = page.getByRole("complementary", { name: "页面助手" });
  const input = panel.getByRole("textbox", { name: "输入问题" });
  await input.fill("这张表的描述是什么？");
  await input.press("Enter");
  await expect(panel.getByRole("region", { name: "来源" })).toBeVisible({ timeout: 5 * 60_000 });
  // 同一会话的第二轮（runner 已就绪）
  await input.fill("它有多少个字段？");
  const started = Date.now();
  await input.press("Enter");
  await expect(panel.getByText("正在处理…")).toBeHidden({ timeout: 30_000 });
  expect(Date.now() - started).toBeLessThan(30_000);
});
