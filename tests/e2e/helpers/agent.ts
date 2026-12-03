import { expect, type Page } from "@playwright/test";

export const TABLE = "devtest-mes.default.mes.work_order";

/** 在资产搜索结果中选中「生产工单」表（点卡片的路径区，标题链接会进入详情页） */
export async function selectTable(page: Page) {
  const card = page
    .getByRole("list", { name: "搜索结果" })
    .getByRole("article", { name: "生产工单" })
    .first();
  // 点卡片左上角（避开标题链接）；窄屏下路径区可能隐藏
  await card.click({ position: { x: 6, y: 6 } });
  await expect(
    page.getByRole("complementary", { name: "资产摘要" }).getByText(TABLE),
  ).toBeVisible();
}
