import { test, expect } from "@playwright/test";
import { login, logout } from "./helpers/settings-login";
import {
  scheduled,
  account,
  changeDomain,
  waitForTransition,
} from "./helpers/settings";
test.use({
  trace: "off",
  screenshot: "off",
  video: "off",
  ignoreHTTPSErrors: false,
});
test.skip(
  !scheduled || process.env.CTX_E2E_045_PERSONA !== "1",
  "需要已授权的同名 Persona 可丢弃夹具",
);
test("分别选同名本人默认 A 和系统默认 B，重登不得按 B 自动选择", async ({
  page,
}) => {
  test.setTimeout(120000);
  await login(page, "PERSONA_USER");
  const dialog = await account(page, "个人资料");
  for (const fixed of ["t045-a", "t045-b"]) {
    const target = dialog.getByRole("button", {
      name: new RegExp("（" + fixed + "）$"),
    });
    const read = page.waitForResponse((r) =>
      r.url().endsWith("/settings/profile"),
    );
    await target.click();
    const response = await read;
    const { personalDefault } = await response.json();
    expect(personalDefault.status).toBe("ready");
    if (fixed === "t045-a")
      expect(personalDefault.persona.fixedName).toBe(fixed);
    else expect(personalDefault.persona).toBeNull();
  }
  await page.keyboard.press("Escape");
  await logout(page);
  await login(page, "PERSONA_USER", "/home", { persona: "keep" });
  await expect(
    page.getByRole("dialog", { name: "选择你的 Persona" }),
  ).toBeVisible();
});

test("切域保留当前项，系统默认变更重判，失去持有的选择返回 409", async ({
  page,
}) => {
  test.setTimeout(180000);
  await login(page, "PERSONA_CHANGE");
  const panel = await account(page, "个人资料");
  const a = panel.getByRole("button", { name: /（t045-a）$/ });
  const select = page.waitForResponse(
    (r) => r.url().endsWith("/shell/persona") && r.request().method() === "PUT",
  );
  await a.click();
  const choice = await (await select).json();
  expect(choice.savedAsDefault).toBe(true);
  await expect(
    panel.locator("dt").filter({ hasText: "默认用户角色" }).locator("../dd"),
  ).toContainText("t045-a");
  await page.keyboard.press("Escape");
  const current = await changeDomain(page);
  expect(current.persona.id).toBe(choice.currentPersona.persona.id);
  await account(page, "个人资料");
  await waitForTransition(
    page,
    "将 PERSONA_CHANGE 的 t045-a 设为系统默认",
    async () => {
      const response = await page.request.get("/bff/v1/settings/profile");
      const projection = (await response.json()).personalDefault;
      return (
        response.status() === 200 &&
        projection?.status === "ready" &&
        projection.persona === null
      );
    },
  );
  await expect(
    panel.locator("dt").filter({ hasText: "默认用户角色" }).locator("../dd"),
  ).toContainText("未设置");
  const target = panel.getByRole("button", { name: /（t045-b）$/ });
  await expect(target).toBeEnabled();
  console.info(
    "045 隔离夹具步骤",
    "撤销 PERSONA_CHANGE 对 t045-b 的全部持有，保留 a",
  );
  await expect
    .poll(
      async () => {
        const result = await page.request.get("/bff/v1/shell/session");
        const { personas } = await result.json();
        return (
          result.status() === 200 &&
          personas.length === 1 &&
          personas[0].id === current.persona.id
        );
      },
      { timeout: 60000, intervals: [1000, 2000] },
    )
    .toBe(true);
  const rejected = page.waitForResponse(
    (r) => r.url().endsWith("/shell/persona") && r.request().method() === "PUT",
  );
  await target.click();
  expect((await rejected).status()).toBe(409);
  await expect(page.getByText(/所选 Persona 已不可用/)).toBeVisible();
  await expect(target).toHaveCount(0);
  await expect(
    panel.locator("dt").filter({ hasText: "默认用户角色" }).locator("../dd"),
  ).toContainText("未设置");
});
