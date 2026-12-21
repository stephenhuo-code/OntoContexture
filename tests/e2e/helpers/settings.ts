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

// 仅供获批隔离窗口中的外部操作员/夹具监听。每一步均由真实只读请求判定，不接收人工结果。
export async function waitForTransition(
  page: Page,
  stage: string,
  check: () => Promise<boolean>,
) {
  console.info("045 隔离夹具步骤", stage);
  await expect
    .poll(check, { timeout: 60000, intervals: [1000, 2000] })
    .toBe(true);
  await page.evaluate(() => window.dispatchEvent(new Event("focus")));
}

export async function waitForAccess(
  page: Page,
  stage: string,
  expected: "visible" | "denied",
) {
  await waitForTransition(page, stage, async () => {
    const result = await page.request.get("/bff/v1/settings/access", {
      maxRedirects: 0,
    });
    return (
      result.status() === 200 && (await result.json()).personal === expected
    );
  });
}

export async function changeDomain(page: Page) {
  await page.getByLabel(/当前账号：/).click();
  await page.getByRole("menuitem", { name: "域范围", exact: true }).click();
  const modal = page.getByRole("dialog", { name: "选择当前领域" });
  const name = fixture("DOMAIN");
  const option = modal.getByRole("treeitem", { name, exact: true });
  await expect(option).toHaveAttribute("aria-selected", "false");
  await option.click();
  const reload = page.waitForEvent("domcontentloaded");
  const session = page.waitForResponse(
    (r) =>
      r.url().endsWith("/bff/v1/shell/session") &&
      r.request().method() === "GET",
  );
  await modal.getByRole("button", { name: "应用" }).click();
  await reload;
  const response = await session;
  expect(response.status()).toBe(200);
  const body = await response.json();
  expect(body.currentDomain.name).toBe(name);
  await expect(page.getByLabel(/当前账号：/)).toBeVisible();
  return body.currentPersona;
}
