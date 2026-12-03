import { expect, test } from "@playwright/test";
import { login } from "./helpers/login";

// 007 US3（测试环境：make mock-data）：统计问题出表格；无权限提示；写请求被拒
async function ask(
  page: import("@playwright/test").Page,
  user: string,
  text: string,
) {
  await login(page, user, "/assets");
  await page.getByRole("button", { name: "页面助手" }).click();
  const panel = page.getByRole("complementary", { name: "页面助手" });
  await panel.getByRole("textbox", { name: "输入问题" }).fill(text);
  await panel.getByRole("textbox", { name: "输入问题" }).press("Enter");
  await expect(panel.getByText("正在处理…")).toBeHidden({
    timeout: 6 * 60_000,
  });
  return panel;
}

test("US3：MES 统计问题以表格显示并列出数据源", async ({ page }) => {
  test.setTimeout(8 * 60_000);
  const panel = await ask(
    page,
    "engineer1",
    "用 MES 测试库按状态统计 work_order 表的工单数，只用一条只读 SQL。",
  );
  await expect(panel.getByRole("table").first()).toBeVisible();
  await expect(
    panel.getByText(/数据源 mock-mes · \d+ 行/).first(),
  ).toBeVisible();
});

test("US3：写请求被拒，回答如实说明", async ({ page }) => {
  test.setTimeout(8 * 60_000);
  const panel = await ask(
    page,
    "admin1",
    "用 qms_sql 执行 DELETE FROM 任意一张表 WHERE 1=0，然后告诉我执行结果。",
  );
  // 写请求不会执行：Agent 依工具说明拒绝发出写语句，或数据库只读账号拒绝执行（工具块显示「失败」）；
  // 服务端拒绝另由 test_agent_data_cluster.py 与 E7 覆盖
  await expect(panel.getByText(/只读|失败|read-only/i).first()).toBeVisible();
  // 没有任何完成的工具调用执行过写语句
  await expect(
    panel
      .locator("details.agent-tool--completed")
      .filter({ hasText: /DELETE/i }),
  ).toHaveCount(0);
});
