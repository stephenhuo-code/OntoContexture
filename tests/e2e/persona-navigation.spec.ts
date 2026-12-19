// Separate from 042's beforeAll/afterAll, which provision and remove t042 accounts.
import { test, expect } from "@playwright/test";
import { login } from "./helpers/login";
import { suite, open, detail, button, label, user } from "./helpers/personas";
suite();
for (const role of [
  "dual",
  "platform-limited",
  "platform",
  "om",
  "member",
  "revoked",
]) {
  test("独立入口与预选 " + role, async ({ page }) => {
    const profile: string[] = [];
    page.on("request", (r) => {
      if (new URL(r.url()).pathname === "/bff/v1/settings/profile")
        profile.push(r.method());
    });
    const panel = await open(page, role);
    const nav = button(panel, "Persona 导航");
    const manage = button(panel, "Persona 管理");
    const can = role === "dual" || role.startsWith("platform");
    await expect(nav).toHaveCount(Number(can));
    await expect(manage).toHaveCount(Number(role === "dual" || role === "om"));
    if (role === "om" || role === "dual") {
      await manage.click();
      const target = await detail(page, panel, "t046-b");
      await expect(button(panel, "定制导航")).toHaveCount(Number(can));
      if (can) {
        await button(panel, "定制导航").click();
        await expect(
          panel.getByRole("combobox", { name: "Persona" }),
        ).toHaveValue(target.id);
      }
    }
    if (can) {
      await nav.click();
      const picker = panel.getByRole("combobox", { name: "Persona" });
      await picker.selectOption({ label: label("a") });
      await expect(panel.getByText("使用默认导航")).toBeVisible();
      if (role === "platform-limited") expect(profile).toEqual([]);
    }
  });
}
test("SC-004 三次点击内切换到已定制侧栏", async ({ page }) => {
  await login(page, user("switch"));
  const nav = page
    .getByRole("navigation", { name: /^一级导航/ })
    .getByRole("list", { name: "导航" });
  const link = nav.getByRole("link", { name: "连接", exact: true });
  await expect(link).toBeVisible();
  let clicks = 0;
  await page.getByLabel(/当前账号：/).click();
  clicks++;
  await page.getByRole("menuitem", { name: /当前 Persona/ }).click();
  clicks++;
  const radio = page.getByRole("menuitemradio", { name: label("b") });
  const start = Date.now();
  await radio.click();
  clicks++;
  await expect(link).toHaveCount(0, { timeout: 2000 });
  await expect(button(nav, "更多")).toBeVisible({ timeout: 2000 });
  expect(Date.now() - start).toBeLessThanOrEqual(2000);
  expect(clicks).toBeLessThanOrEqual(3);
});
test.describe("已核准导航写入", () => {
  suite(true);
  for (const role of ["dual", "platform-denied", "platform-limited"])
    test("本人保存与拒绝 " + role, async ({ page }) => {
      const panel = await open(page, role);
      if (role === "dual") {
        await button(panel, "Persona 管理").click();
        await detail(page, panel, "t046-a");
        await button(panel, "定制导航").click();
      } else {
        await button(panel, "Persona 导航").click();
        await panel
          .getByRole("combobox", { name: "Persona" })
          .selectOption({ label: label("a") });
      }
      const id = await panel
        .getByRole("combobox", { name: "Persona" })
        .inputValue();
      const target = "/bff/v1/shell/navigation/" + id;
      const before = await page.request.get(target);
      expect(before.status()).toBe(200);
      await button(panel, "隐藏 连接").click();
      const reply = page.waitForResponse(
        (r) =>
          new URL(r.url()).pathname === target &&
          r.request().method() === "PUT",
      );
      await button(panel, "保存").click();
      const result = await reply;
      const after = await page.request.get(target);
      expect(after.status()).toBe(200);
      if (role === "platform-denied") {
        expect(result.status()).toBe(403);
        await expect(panel.getByRole("alert").first()).toBeVisible();
        expect(await after.json()).toEqual(await before.json());
      } else {
        expect(result.status()).toBe(200);
        expect((await result.json()).outcome.status).toBe("completed");
        expect((await after.json()).raw).toContainEqual(
          expect.objectContaining({ id: "connections", isHidden: true }),
        );
      }
    });
});
