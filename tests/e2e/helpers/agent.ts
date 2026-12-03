import { expect, type Page } from "@playwright/test";

export const TABLE = "devtest-mes.default.mes.work_order";

/** 在资产搜索结果中选中「生产工单」表（点卡片的路径区，标题链接会进入详情页） */
export async function selectTable(page: Page) {
  const card = page
    .getByRole("list", { name: "搜索结果" })
    .getByRole("article", { name: "生产工单" })
    .first();
  // 结果更新后第一条已自动选中；窄屏下摘要面板覆盖结果列表，已选中时不再点击
  if ((await card.getAttribute("aria-current")) !== "true")
    await card.click({ position: { x: 6, y: 6 } }); // 点卡片左上角，避开标题链接
  await expect(
    page.getByRole("complementary", { name: "资产摘要" }).getByText(TABLE),
  ).toBeVisible();
}
