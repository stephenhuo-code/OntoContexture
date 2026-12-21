// User menu visual and keyboard regression. No request reaches the network.
import { chromium, expect } from "@playwright/test";
import { URL } from "node:url";
import console from "node:console";
import {
  QE,
  SQE,
  shellSession,
} from "../../apps/web/src/__tests__/shell-fixtures.ts";

const origin = "https://offline.invalid";
async function fit(card) {
  await expect(card).toBeVisible();
  expect(
    await card.evaluate((el) => {
      const r = el.getBoundingClientRect();
      return (
        r.left >= 0 &&
        r.right <= globalThis.innerWidth &&
        r.top >= 0 &&
        r.bottom <= globalThis.innerHeight &&
        el.scrollWidth <= el.clientWidth &&
        [r.left + 12, r.right - 2].every((x) =>
          el.contains(
            el.ownerDocument.elementFromPoint(x, r.top + r.height / 2),
          ),
        )
      );
    }),
  ).toBe(true);
}
const browser = await chromium.launch();
try {
  for (const width of [1280, 390, 320]) {
    const context = await browser.newContext({
      offline: true,
      serviceWorkers: "block",
      viewport: { width, height: 740 },
    });
    const page = await context.newPage();
    page.setDefaultTimeout(5000);
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    const session = shellSession({
      loginInstance: "c".repeat(64),
      personas: [QE, SQE],
      currentPersona: { state: "selected", persona: { ...QE } },
    });
    const access = {
      personal: "visible",
      members: "visible",
      memberUsers: "visible",
      memberTeams: "visible",
      properties: "visible",
      assets: "visible",
      navigation: "visible",
      personas: "visible",
    };
    const data = {
      "/bff/v1/me": session.user,
      "/bff/v1/shell/session": session,
      "/bff/v1/settings/access": access,
      "/bff/v1/shell/task-count": { open: 0 },
    };
    await context.route("**/*", (route) => {
      const req = route.request(),
        url = new URL(req.url()),
        path = url.pathname;
      if (url.origin !== origin || req.method() !== "GET") {
        errors.push("unexpected request");
        return route.abort();
      }
      if (path === "/review")
        return route.fulfill({
          path: "specs/phase2-prototypes/batch-1/review.html",
        });
      if (path === "/home")
        return route.fulfill({ path: "apps/web/dist/index.html" });
      if (/^\/static\/[\w.-]+\.(js|css)$/.test(path))
        return route.fulfill({ path: "apps/web/dist" + path });
      return Object.hasOwn(data, path)
        ? route.fulfill({ json: data[path] })
        : route.fulfill({ status: 404, json: { code: "test.unmatched" } });
    });
    await page.goto(origin + "/review#menu");
    const ref = page.locator(".menu");
    await expect(ref).toBeVisible();
    const styles = (locator, keys) =>
      locator.evaluate(
        (el, props) => props.map((p) => globalThis.getComputedStyle(el)[p]),
        keys.split(" "),
      );
    const cardProps =
      "width backgroundColor borderRadius borderTopColor padding boxShadow";
    const expected = await styles(ref, cardProps);
    const navProps = "color fontSize columnGap padding";
    const nav = await styles(ref.locator(".nav").nth(1), navProps);
    await page.goto(origin + "/home");
    const trigger = page.getByLabel(/当前账号：/);
    const portrait = trigger.locator('svg[aria-hidden="true"]');
    await expect(portrait).toBeVisible();
    const artwork = await portrait.innerHTML();
    const position = await portrait.boundingBox();
    expect(
      await styles(portrait, "width height borderRadius backgroundColor"),
    ).toEqual(["32px", "32px", "50%", "rgb(222, 235, 255)"]);
    await portrait.click();
    const menu = page.getByRole("menu", { name: "真实工程师" });
    const profile = menu.getByRole("menuitem", { name: "个人资料" });
    await expect(profile).toBeVisible();
    expect(await styles(menu, cardProps)).toEqual(expected);
    await fit(menu);
    await expect(menu).not.toContainText(/subject-1|用户 *ID|租户[：:]/);
    await expect(menu.getByRole("separator")).toHaveCount(3);
    await expect(profile.locator('[data-icon="chevron"]')).toBeVisible();
    const avatar = profile.locator("svg").first();
    expect(await avatar.innerHTML()).toBe(artwork);
    expect(await portrait.boundingBox()).toEqual(position);
    expect(
      await styles(avatar, "width height borderRadius backgroundColor"),
    ).toEqual(["42px", "42px", "50%", "rgb(222, 235, 255)"]);
    const lines = await Promise.all(
      ["真实工程师", "AI 工程师", "local"].map((text) =>
        profile.getByText(text, { exact: true }).boundingBox(),
      ),
    );
    expect(lines[0].y < lines[1].y && lines[1].y < lines[2].y).toBe(true);
    for (const label of ["当前领域", "当前 Persona"]) {
      const row = menu.getByRole("menuitem", { name: new RegExp(label) });
      expect(await styles(row, navProps)).toEqual(nav);
      const [icon, caption, value] = await Promise.all(
        [
          row.locator("svg"),
          row.getByText(label, { exact: true }),
          row.locator("small"),
        ].map((el) => el.boundingBox()),
      );
      expect(icon.width).toBe(19);
      expect(icon.x < caption.x && caption.x + caption.width <= value.x).toBe(
        true,
      );
      expect(
        Math.abs(caption.y + caption.height / 2 - value.y - value.height / 2),
      ).toBeLessThan(1);
      await row.hover();
      await expect(row).toHaveCSS("background-color", "rgb(237, 241, 247)");
    }
    const current = menu.getByRole("menuitem", { name: /当前 Persona/ });
    await expect(current).toContainText(QE.name);
    await current.click();
    const sub = page.getByRole("menu", { name: "切换 Persona" });
    await fit(sub);
    await expect(sub.getByRole("menuitemradio").first()).toBeFocused();
    await page.keyboard.press("Escape");
    await expect(current).toBeFocused();
    await page.keyboard.press("Escape");
    await expect(trigger).toBeFocused();
    expect(await portrait.innerHTML()).toBe(artwork);
    expect(await portrait.boundingBox()).toEqual(position);
    access.personal = "denied";
    session.user.display_name = "很长的姓名".repeat(10);
    session.currentPersona.persona.name = "长岗位".repeat(12);
    await page.reload();
    await trigger.click();
    const limited = page.getByRole("menu");
    await expect(limited.getByRole("group", { name: "资料" })).toBeVisible();
    await expect(limited.locator('[data-icon="chevron"]')).toHaveCount(0);
    await fit(limited);
    expect(errors).toEqual([]);
    await context.close();
    console.log(width, "菜单、头像、权限、键盘及防裁切通过");
  }
} finally {
  await browser.close();
}
