import { expect, test } from "@playwright/test";
import { login, logout } from "./helpers/settings-login";
import { fixture, scheduled } from "./helpers/settings";

// 仅使用已预约、按固定名预置的隔离 Persona 及其直接成员。禁止在用例内提权或造数。
test.use({
  trace: "off",
  screenshot: "off",
  video: "off",
  ignoreHTTPSErrors: false,
});
test.skip(!scheduled, "045 跨区联验待预约");

test("双管理员从 Persona 核对成员、导航，返回保留搜索，换人后销毁详情", async ({
  page,
}) => {
  test.setTimeout(120000);
  const fixed = "t045-a";
  const member = fixture("MEMBER");
  await login(page, "ADMIN");
  await page.evaluate(() => {
    location.hash = "personas";
  });
  const panel = page.getByRole("dialog", { name: "设置", exact: true });
  const search = panel.getByRole("searchbox", { name: "搜索 Persona" });
  await search.fill(fixed);
  const row = panel
    .getByRole("button")
    .filter({ has: page.getByText(fixed, { exact: true }) });
  await expect(row).toHaveCount(1);
  const id = await row.getAttribute("data-id");
  expect(id).toMatch(/^[a-f0-9-]{36}$/i);
  const detail = page.waitForResponse((r) =>
    r.url().endsWith("/bff/v1/personas/" + id),
  );
  await row.click();
  const response = await detail;
  expect(response.status()).toBe(200);
  const { directMembers } = await response.json();
  const target = directMembers.find((m: { name: string }) => m.name === member);
  expect(target?.id).toMatch(/^[a-f0-9-]{36}$/i);
  const result = page.waitForResponse((r) =>
    r.url().endsWith("/bff/v1/members/users/" + target.id),
  );
  await panel.getByText(member, { exact: true }).click();
  const seen = await result;
  expect(seen.status()).toBe(200);
  expect((await seen.json()).user.id).toBe(target.id);
  const dialog = panel.getByRole("dialog", { name: "成员详情" });
  await expect(dialog.getByText("@" + member, { exact: true })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
  await panel.getByText("定制导航", { exact: true }).click();
  await expect(panel.getByRole("combobox", { name: "Persona" })).toHaveValue(
    id!,
  );
  await panel.getByRole("button", { name: "取消", exact: true }).click();
  await panel.getByText("全部 Persona", { exact: true }).click();
  await expect(search).toHaveValue(fixed);
  await panel.getByRole("button", { name: "关闭", exact: true }).click();
  await logout(page);
  await login(page, "MEMBER");
  await page.evaluate(() => {
    location.hash = "personas";
  });
  await expect(panel.getByText("无权访问此分区")).toBeVisible();
  await expect(search).toHaveCount(0);
  await expect(dialog).toHaveCount(0);
  await page.keyboard.press("Escape");
  await expect(panel).toHaveCount(0);
});

test("本人资料和个人扩展只读取得，资产面板不复用设置侧栏", async ({ page }) => {
  await login(page, "MEMBER");
  const requests = ["settings/profile", "custom-properties/me/values"].map(
    (path) => page.waitForResponse((r) => r.url().endsWith("/bff/v1/" + path)),
  );
  await page.evaluate(() => {
    location.hash = "profile";
  });
  for (const response of await Promise.all(requests)) {
    expect(response.status()).toBe(200);
    expect(response.request().method()).toBe("GET");
  }
  await expect(page.getByRole("region", { name: "自定义属性" })).toBeVisible();
  await page.evaluate(() => {
    location.hash = "assets";
  });
  const assets = page.getByRole("dialog", { name: "我的数据与关注" });
  await expect(assets.getByRole("tab", { name: "我的数据" })).toBeVisible();
  await expect(
    assets.getByRole("navigation", { name: "设置分区" }),
  ).toHaveCount(0);
  await assets.getByRole("tab", { name: "关注" }).click();
  await expect(assets.getByRole("tab", { name: "关注" })).toHaveAttribute(
    "aria-selected",
    "true",
  );
});
