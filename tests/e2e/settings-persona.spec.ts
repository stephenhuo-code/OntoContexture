import { test, expect } from "@playwright/test";
import { login, logout } from "./helpers/login";
import { fixture, scheduled, account } from "./helpers/settings";
test.skip(
  !scheduled || process.env.CTX_E2E_045_PERSONA !== "1",
  "需要已授权的同名 Persona 可丢弃夹具",
);
test("分别选同名本人默认 A 和系统默认 B，重登不得按 B 自动选择", async ({
  page,
}) => {
  test.setTimeout(120000);
  const username = fixture("PERSONA");
  await login(page, username);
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
  await login(page, username, "/home", { persona: "keep" });
  await expect(
    page.getByRole("dialog", { name: "选择你的 Persona" }),
  ).toBeVisible();
});
