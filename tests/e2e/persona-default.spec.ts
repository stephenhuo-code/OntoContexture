import { test, expect, type Page } from "@playwright/test";
import { login, logout } from "./helpers/login";
import { account } from "./helpers/settings";
import {
  suite,
  directory,
  detail,
  button,
  label,
  read,
  root,
  user,
  catalog,
} from "./helpers/personas";
suite();
const path = root + "/system-default";
async function current(page: Page) {
  const values = (await catalog(page)).filter((p) => p.systemDefault);
  expect(values.length).toBeLessThanOrEqual(1);
  const state = await read<{ current: { id: string } | null }>(page, path);
  expect(state.current?.id).toBe(values[0]?.id);
  return values[0]?.name ?? null;
}
test("默认门禁关闭", async ({ page }) => {
  const panel = await directory(page, "readonly");
  const p = await detail(page, panel, "t046-a");
  await expect(
    button(panel, p.systemDefault ? "取消默认" : "设为默认"),
  ).toBeDisabled();
  expect((await read<{ canChange: boolean }>(page, path)).canChange).toBe(
    false,
  );
});
async function prepare(page: Page, role: string, key: string, cancel = false) {
  const panel = await directory(page, role);
  await detail(page, panel, "t046-" + key);
  await button(panel, cancel ? "取消默认" : "设为默认").click();
  const modal = page.getByRole("dialog", { name: "更改系统默认 Persona" });
  await expect(modal).toContainText(label(key));
  return modal;
}
async function confirm(page: Page, status: number) {
  const response = page.waitForResponse(
    (r) => r.request().method() === "PUT" && new URL(r.url()).pathname === path,
  );
  await button(page, "确认").click();
  expect((await response).status()).toBe(status);
}
test.describe("跨记录保护已核准", () => {
  suite(true);
  for (const initial of ["replace", "cancel", "empty"])
    test("竞争过期 " + initial, async ({ page, browser }) => {
      const second = await browser.newPage();
      try {
        const modal = await prepare(
          page,
          "first",
          initial === "cancel" ? "a" : "b",
          initial === "cancel",
        );
        expect(await current(page)).toBe(initial === "empty" ? null : "t046-a");
        if (initial === "replace")
          await expect(modal).toContainText(label("a"));
        await prepare(second, "second", "c");
        await confirm(second, 200);
        expect(await current(page)).toBe("t046-c");
        await confirm(page, 409);
        await expect(modal.getByRole("alert")).toContainText(label("c"));
        expect(await current(page)).toBe("t046-c");
        if (initial === "cancel") {
          await expect(button(modal, "确认")).toHaveCount(0);
          await button(modal, "返回详情").click();
          expect(await current(page)).toBe("t046-c");
        } else {
          await expect(modal).toContainText(label("b"));
          await confirm(page, 200);
          expect(await current(page)).toBe("t046-b");
        }
      } finally {
        await second.close();
      }
    });
  for (const cancel of [false, true])
    test(
      "本人 A 主动选系统 B 后改变系统默认 " + cancel,
      async ({ page, browser }) => {
        await login(page, user("personal"));
        const choose = async (key: string) => {
          await page.getByLabel(/当前账号：/).click();
          await page.getByRole("menuitem", { name: /当前 Persona/ }).click();
          await page.getByRole("menuitemradio", { name: label(key) }).click();
        };
        await choose("a");
        await expect(page.getByText(/已保存.*默认/).first()).toBeVisible();
        await choose("b");
        await expect(page.getByText("已切换", { exact: true })).toBeVisible();
        const profile = await account(page, "个人资料");
        await expect(
          profile
            .locator("dt")
            .filter({ hasText: "默认用户角色" })
            .locator("../dd"),
        ).toContainText("未设置");
        await page.keyboard.press("Escape");
        const admin = await browser.newPage();
        try {
          await prepare(admin, "second", cancel ? "b" : "c", cancel);
          expect(await current(admin)).toBe("t046-b");
          await confirm(admin, 200);
          expect(await current(admin)).toBe(cancel ? null : "t046-c");
        } finally {
          await admin.close();
        }
        await page.reload();
        const check = async () => {
          const session = await read<{
            currentPersona: { persona?: { id: string } };
            personas: { id: string; fixedName: string }[];
          }>(page, "/bff/v1/shell/session");
          const b = session.personas.find((p) => p.fixedName === "t046-b");
          expect(b).toBeDefined();
          expect(session.currentPersona.persona?.id).toBe(b!.id);
          const panel = await account(page, "个人资料");
          await expect(
            panel
              .locator("dt")
              .filter({ hasText: "默认用户角色" })
              .locator("../dd"),
          ).toContainText(label("b"));
          await page.keyboard.press("Escape");
        };
        await check();
        await logout(page);
        await login(page, user("personal"), "/home", { persona: "keep" });
        await check();
      },
    );
});
