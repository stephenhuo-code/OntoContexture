// 048 隔离验收约定。由预约环境提供主体、真实引用与恢复动作，不接受凭据。
import { expect, type Page } from "@playwright/test";
export const myDataViewports = [
  { width: 1440, height: 960 },
  { width: 390, height: 844 },
] as const;
export interface MyDataFixture {
  groupId: string;
  tableId: string;
  columnFqn: string;
  initialFollow: boolean;
  restoreFollow: (tableId: string, initial: boolean) => Promise<void>;
  restoreDomain: () => Promise<void>;
  removeIsolatedAssets: () => Promise<void>;
}

export async function withIsolatedAssets(
  fixture: MyDataFixture,
  check: () => Promise<void>,
) {
  const failures: unknown[] = [];
  try {
    await check();
  } catch (error) {
    failures.push(error);
  }
  for (const restore of [
    () => fixture.restoreFollow(fixture.tableId, fixture.initialFollow),
    () => fixture.restoreDomain(),
    () => fixture.removeIsolatedAssets(),
  ]) {
    try {
      await restore();
    } catch (error) {
      failures.push(error);
    }
  }
  if (failures.length)
    throw new AggregateError(failures, "048 断言或隔离数据恢复失败");
}

export function myDataView(page: Page) {
  const panel = page.getByRole("region", { name: "我的数据与关注" });
  return {
    panel,
    owned: panel.getByRole("tab", { name: "我的数据" }),
    following: panel.getByRole("tab", { name: "关注" }),
    search: panel.getByRole("searchbox", { name: "搜索资产" }),
    type: panel.getByRole("combobox", { name: "资产类型" }),
    domain: (name: string) => panel.getByRole("button", { name, exact: true }),
    summary: panel.getByRole("article"),
    recheck: panel.getByRole("button", { name: "重新核对" }),
    async checkOwned() {
      await expect(
        panel.getByRole("tab", { name: "我的数据" }),
      ).toHaveAttribute("aria-selected", "true");
      for (const title of ["拥有的资产", "表", "数据库"])
        await expect(
          panel.getByText(title, { exact: true }).first(),
        ).toBeVisible();
      await expect(panel.getByRole("searchbox")).toBeVisible();
      await expect
        .poll(() => panel.evaluate((el) => el.scrollWidth <= el.clientWidth))
        .toBe(true);
    },
  };
}
