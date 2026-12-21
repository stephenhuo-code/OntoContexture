import { test, expect } from "@playwright/test";
import { account } from "./helpers/settings";
import { login, logout } from "./helpers/login";
import {
  open,
  read,
  catalog,
  directory,
  button,
  detail,
  label,
  root,
  suite,
  user,
} from "./helpers/personas";
suite();
for (const width of [390, 1280])
  for (const role of [
    "dual",
    "om",
    "platform",
    "platform-limited",
    "member",
    "revoked",
  ]) {
    test(width + " 设置及直达 " + role, async ({ page }) => {
      await page.setViewportSize({ width, height: 820 });
      const panel = await open(page, role);
      const manage = ["dual", "om"].includes(role);
      const nav = role === "dual" || role.startsWith("platform");
      await expect(button(panel, "Persona 管理")).toHaveCount(Number(manage));
      await expect(button(panel, "Persona 导航")).toHaveCount(Number(nav));
      if (width === 390) await page.keyboard.press("Escape");
      await page.keyboard.press("Escape");
      await expect(panel).toBeHidden();
      await page.evaluate(() => {
        location.hash = "personas";
      });
      if (!manage) {
        await expect(page.getByText("无权访问此分区")).toBeVisible();
        expect((await page.request.get(root)).status()).toBe(403);
        return;
      }
      const p = await detail(page, panel, "t046-a");
      expect(p.displayName).toBe("同名");
      await expect(panel.getByText("名称 · t046-a")).toBeVisible();
      await expect(button(panel, "定制导航")).toHaveCount(Number(nav));
      await expect(
        panel.getByText("直接成员（" + p.directCount + "）"),
      ).toBeVisible();
      expect(
        await panel.evaluate((el) => el.scrollWidth <= el.clientWidth),
      ).toBe(true);
      await button(panel, "全部 Persona").click();
      await expect(
        panel
          .getByRole("button")
          .filter({ hasText: "t046-a" })
          .filter({ hasText: "直接成员 ·" }),
      ).toBeFocused();
      await page.keyboard.press("Escape");
      await expect(panel).toBeHidden();
    });
  }
test.describe("已核准本人偏好变更", () => {
  suite(true);
  test("全目录、跨页重名、领域隔离和搜索", async ({ page }) => {
    await login(page, user("dual"));
    const ids = async () => {
      const all = await catalog(page);
      const expected = Number(process.env.CTX_E2E_046_COUNT);
      expect([100, 101, 200, 201]).toContain(expected);
      expect(all).toHaveLength(expected);
      const refs = (
        await read<{ personas: { id: string }[] }>(
          page,
          "/bff/v1/shell/personas",
        )
      ).personas;
      const result = all.map((p) => p.id).sort();
      expect(refs.map((p) => p.id).sort()).toEqual(result);
      return result;
    };
    const before = await ids();
    await page.getByLabel(/当前账号：/).click();
    await page.getByRole("menuitem", { name: "域范围", exact: true }).click();
    const picker = page.getByRole("dialog", { name: "选择当前领域" });
    await picker
      .getByRole("treeitem", { name: "t046-domain", exact: true })
      .click();
    await button(picker, "应用").click();
    await expect(page.getByLabel(/当前账号：/)).toContainText("t046-domain");
    expect(await ids()).toEqual(before);
    const all = await catalog(page);
    for (const q of [
      " T046-A ",
      "同名",
      "t046-description-only",
      "t046-no-match",
    ]) {
      const expected = all.filter((p) =>
        [p.name, p.displayName, p.description].some((s) =>
          s?.toLowerCase().includes(q.trim().toLowerCase()),
        ),
      );
      expect(expected.length > 0).toBe(!q.endsWith("no-match"));
      expect((await catalog(page, q)).map((p) => p.id).sort()).toEqual(
        expected.map((p) => p.id).sort(),
      );
    }
  });
});
test("首次选择、头像及本人资料消歧", async ({ page }) => {
  await login(page, user("chooser"), "/home", { persona: "keep" });
  const first = page.getByRole("dialog", { name: "选择你的 Persona" });
  for (const key of ["a", "b"])
    await expect(first.getByRole("radio", { name: label(key) })).toBeVisible();
  await button(first, "稍后").click();
  await page.getByLabel(/当前账号：/).click();
  await page.getByRole("menuitem", { name: /当前 Persona/ }).click();
  for (const key of ["a", "b"])
    await expect(
      page.getByRole("menuitemradio", { name: label(key) }),
    ).toBeVisible();
  await page.keyboard.press("Escape");
  await page.keyboard.press("Escape");
  const profile = await account(page, "个人资料");
  for (const key of ["a", "b"])
    await expect(button(profile, label(key))).toBeVisible();
  await expect(
    profile.getByText("未设置", { exact: true }).first(),
  ).toBeVisible();
});
for (const [role, text] of [
  ["unconfigured", "个人空间尚未配置，请联系管理员"],
  ["partial", "未加载完整，请重试"],
]) {
  test("失败不显示空目录 " + role, async ({ page }) => {
    const panel = await directory(page, role);
    await expect(panel.getByText(text, { exact: false }).first()).toBeVisible();
    await expect(panel.getByText("暂无 Persona")).toHaveCount(0);
    await button(panel, "重试").click();
    await expect(panel.getByText("暂无 Persona")).toHaveCount(0);
  });
}
test("已发出的真实目录响应不能跨退出和换人", async ({ page }) => {
  let release!: () => void, received!: () => void;
  const gate = new Promise<void>((resolve) => (release = resolve));
  const pending = new Promise<void>((resolve) => (received = resolve));
  const panel = await open(page);
  await page.route(
    /\/bff\/v1\/personas(\?|$)/,
    async (route) => {
      const response = await route.fetch();
      expect(response.status()).toBe(200);
      received();
      await gate;
      await route.fulfill({ response });
    },
    { times: 1 },
  );
  try {
    await button(panel, "Persona 管理").click();
    await pending;
    await button(panel, "关闭").click();
    await logout(page);
    await login(page, user("member"));
  } finally {
    release();
  }
  await page.unrouteAll({ behavior: "wait" });
  const next = await account(page, "设置");
  await expect(button(next, "Persona 管理")).toHaveCount(0);
  await expect(page.getByText("t046-a", { exact: true })).toHaveCount(0);
});
