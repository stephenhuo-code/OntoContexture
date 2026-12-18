import { expect, type Page } from "@playwright/test";

export async function account(page: Page, entry: "个人资料" | "设置") {
  await page.getByLabel(/当前账号：/).click();
  await page.getByRole("menuitem", { name: entry, exact: true }).click();
  const dialog = page.getByRole("dialog", { name: "设置", exact: true });
  await expect(dialog).toBeVisible();
  return dialog;
}

// 仅在另行预约的隔离验证中传入专用夹具账号名，不能以已有业务账号代替。
export function fixture(key: string) {
  const username = process.env["CTX_E2E_045_" + key];
  if (!username || !/^t045-[a-z0-9-]+$/.test(username))
    throw Error("需要 045 专用夹具账号 " + key);
  return username;
}
export const scheduled = process.env.CTX_E2E_045 === "1";
