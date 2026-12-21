// Static T065 comparison. Requests never continue to the network.
import { URL } from "node:url";
import console from "node:console";
import { chromium, expect } from "@playwright/test";
import { shellSession } from "../../apps/web/src/__tests__/shell-fixtures.ts";
import { existsSync } from "node:fs";
const origin = "https://personas.invalid";
const root = "/bff/v1/personas";
const refs = [
  ["feature", "specs/046-personas/prototype/index.html"],
  ["review", "specs/phase2-prototypes/batch-1/review.html"],
];
const row = {
  type: "persona",
  id: "00000000-0000-4000-8000-000000000046",
  name: "offline-046",
  displayName: "离线核对",
  systemDefault: false,
  nameCollision: false,
  directCount: 1,
};
const user = {
  type: "user",
  id: "00000000-0000-4000-8000-000000000047",
  name: "offline-user",
};
// Render the real editor in isolation. No production capability flags or write handlers.
import { createRequire } from "node:module";
const web = createRequire(
  new URL("../../apps/web/package.json", import.meta.url),
);
const { build } = await import(new URL("file://" + web.resolve("vite")));
const bundle = await build({
  root: "apps/web",
  define: { "process.env.NODE_ENV": JSON.stringify("production") },
  logLevel: "error",
  build: {
    write: false,
    lib: { entry: "offline-editor", formats: ["es"], fileName: "editor" },
    rollupOptions: { output: { codeSplitting: false } },
  },
  plugins: [
    {
      name: "offline-persona-form",
      resolveId(id) {
        if (id.endsWith("/offline-editor")) return "\0offline-editor";
      },
      load(id) {
        if (id === "\0offline-editor")
          return `
 import {createElement} from 'react';
 import {createRoot} from 'react-dom/client';
 import {PersonaForm} from '/src/features/personas/PersonaForm';
 const target=document.querySelector('.ctx-personas').appendChild(document.createElement('div'));
 createRoot(target).render(createElement(PersonaForm,{kind:'edit',persona:{name:'offline'},signal:new AbortController().signal,canChoose:false}));
 `;
      },
    },
  ],
});
const editor = [bundle].flat()[0].output.find((x) => x.isEntry).code;
const failures = [];
const browser = await chromium.launch();
try {
  for (const width of [1280, 390]) {
    const context = await browser.newContext({
      offline: true,
      serviceWorkers: "block",
      viewport: { width, height: 820 },
    });
    const page = await context.newPage();
    page.setDefaultTimeout(5000);
    const errors = [],
      blocked = [],
      reads = [];
    page.on("pageerror", (e) => errors.push(e.message));
    const palette = {};
    async function compare(name, locator, properties, reference = false) {
      await expect(locator).toBeVisible();
      const values = await locator.evaluate(
        (el, props) => props.map((key) => globalThis.getComputedStyle(el)[key]),
        properties.split(" "),
      );
      if (reference) palette[name] = values;
      else if (JSON.stringify(palette[name]) !== JSON.stringify(values))
        failures.push({ width, name, expected: palette[name], actual: values });
    }
    const pair = "color backgroundColor";
    async function formColors(form, reference) {
      await compare(
        "field",
        form.locator("textarea"),
        "color backgroundColor borderTopColor",
        reference,
      );
      await form.locator("textarea").focus();
      await compare(
        "focus",
        form.locator("textarea"),
        "outlineColor",
        reference,
      );
      const cancel = form.getByRole("button", { name: "取消" });
      const save = form.getByRole("button", { name: "保存" });
      await page.mouse.move(0, 0);
      await compare("plain", cancel, pair + " borderTopColor", reference);
      await cancel.hover();
      await compare("plain-hover", cancel, pair, reference);
      await compare("primary", save, pair + " borderTopColor", reference);
      await save.hover();
      await compare("primary-hover", save, pair, reference);
    }
    let mode = "";
    await context.route("**/*", (route) => {
      const r = route.request(),
        url = new URL(r.url()),
        path = url.pathname;
      if (url.origin !== origin || r.method() !== "GET") {
        blocked.push(r.method() + " " + path);
        return route.abort();
      }
      const ref = refs.find(([key]) => path === "/" + key);
      if (ref) return route.fulfill({ path: ref[1] });
      if (path === "/home")
        return route.fulfill({ path: "apps/web/dist/index.html" });
      if (/^\/static\/[\w.-]+\.(css|js)$/.test(path))
        return route.fulfill({ path: "apps/web/dist" + path });
      const admin = mode !== "om";
      const session = shellSession({
        isAdmin: admin,
        loginInstance: "a".repeat(64),
      });
      const access = {
        personal: "visible",
        personas: ["denied", "unknown"].includes(mode) ? mode : "visible",
        navigation: admin ? "visible" : "denied",
        members: "visible",
        memberUsers: mode === "limited" ? "denied" : "visible",
        memberTeams: "denied",
      };
      if (path.startsWith(root)) reads.push(path);
      if (path === root && mode === "unconfigured")
        return route.fulfill({
          status: 503,
          json: {
            code: "settings.unconfigured",
            message: "fixture",
            trace_id: "offline",
          },
        });
      const data = {
        "/bff/v1/me": session.user,
        "/bff/v1/shell/session": session,
        "/bff/v1/settings/access": access,
        [root]: {
          items:
            mode === "empty"
              ? []
              : mode === "dual"
                ? [
                    row,
                    {
                      ...row,
                      id: user.id,
                      name: "second",
                      systemDefault: true,
                    },
                  ]
                : [row],
          canCreate: false,
          canCreateWithMembers: false,
          ...(mode === "partial" ? { next: "" } : {}),
        },
        [root + "/" + row.id]: {
          ...row,
          directMembers: mode === "missing" ? null : [user],
          canEdit: false,
          canManageMembers: false,
        },
      };
      return Object.hasOwn(data, path)
        ? route.fulfill({ json: data[path] })
        : route.fulfill({ status: 404, json: { code: "test.unmatched" } });
    });
    const button = (name) => page.getByRole("button", { name, exact: true });
    const heading = page.getByRole("heading", {
      name: "Persona 管理",
      level: 1,
      exact: true,
    });
    for (const [key] of refs) {
      await page.goto(origin + "/" + key + "#personas");
      await expect(heading).toBeVisible();
      await expect(page.getByPlaceholder("搜索 Persona")).toBeVisible();
      await expect(button("新建 Persona")).toBeVisible();
      if (key === "review") {
        const first = page.getByRole("button", { name: /位直接成员/ }).first();
        await page.mouse.move(0, 0);
        const search = page
          .locator(".search")
          .filter({ has: page.getByPlaceholder("搜索 Persona") });
        await compare("search", search, "borderTopColor backgroundColor", true);
        await page.getByPlaceholder("搜索 Persona").focus();
        await compare("search-focus", search, "borderTopColor", true);
        await compare(
          "list",
          first.locator("xpath=ancestor::*[contains(@class,'box')][1]"),
          "borderTopColor backgroundColor",
          true,
        );
        await compare("row", first, pair, true);
        await compare("icon", first.locator(".tile"), pair, true);
        await compare(
          "alternate",
          page
            .getByRole("button", { name: /位直接成员/ })
            .nth(1)
            .locator(".tile"),
          pair,
          true,
        );
        await compare("count", first.locator(".neutral"), pair, true);
        await compare("subtitle", first.locator(".muted"), "color", true);
        await first.hover();
        await compare("row-hover", first, pair, true);
        palette.disabled = ["rgb(98, 112, 135)", "rgba(0, 0, 0, 0)", "0.56"];
        palette.link = ["rgb(36, 94, 220)", "rgb(237, 241, 247)"];
      }
      await page
        .getByRole("button", { name: /位直接成员/ })
        .first()
        .click();
      await expect(button("管理成员")).toBeVisible();
      await expect(page.getByText("偏好与定制", { exact: true })).toBeVisible();
      if (key === "review") {
        await compare("tip", page.getByText(/这里只列出直接分配/), pair, true);
        await button("编辑").click();
        await formColors(page.locator("#form"), true);
      }
    }
    console.log(width, "两份原型通过");
    if (!existsSync("apps/web/dist/index.html")) throw Error("先构建 Web");
    for (mode of [
      "dual",
      "om",
      "limited",
      "missing",
      "denied",
      "unknown",
      "partial",
      "unconfigured",
      "empty",
    ]) {
      reads.length = 0;
      await page.goto(origin + "/home?case=" + mode + "#personas");
      const panel = page.getByRole("dialog", { name: "设置", exact: true });
      await expect(panel).toBeVisible();
      if (mode === "denied" || mode === "unknown") {
        await expect(panel.getByRole("alert")).toContainText(
          mode === "denied" ? "无权访问此分区" : "无法核实权限",
        );
        expect(reads).toEqual([]);
      } else {
        await expect(heading).toBeVisible();
        await expect(button("新建 Persona")).toBeDisabled();
        if (mode === "empty")
          await expect(panel.getByText("暂无 Persona")).toBeVisible();
        else if (mode === "partial" || mode === "unconfigured") {
          await expect(panel.getByRole("alert")).toContainText(
            mode === "partial" ? "未加载完整" : "个人空间尚未配置",
          );
          await expect(panel.getByText("暂无 Persona")).toHaveCount(0);
          mode = "retry";
          await button("重试").click();
          await expect(panel.getByText(row.name)).toBeVisible();
        } else {
          const entry = panel.getByRole("button", { name: /offline-046/ });
          await expect(entry).toContainText(row.displayName);
          if (mode === "dual") {
            await page.mouse.move(0, 0);
            const search = page.getByPlaceholder("搜索 Persona");
            await compare("search", search, "borderTopColor backgroundColor");
            await search.focus();
            await compare("search-focus", search, "borderTopColor");
            await compare(
              "disabled",
              button("新建 Persona"),
              pair + " opacity",
            );
            await compare(
              "list",
              panel.locator(".cp-list"),
              "borderTopColor backgroundColor",
            );
            await compare("row", entry, pair);
            await compare("icon", entry.locator(".cp-icon"), pair);
            await compare("alternate", panel.locator(".cp-icon").nth(1), pair);
            await compare("count", entry.getByText(/直接成员/), pair);
            await compare("subtitle", entry.locator("small"), "color");
            await entry.hover();
            await compare("row-hover", entry, pair);
          }
          await entry.focus();
          await page.keyboard.press("Enter");
          await expect(button("管理成员")).toBeDisabled();
          await expect(button("编辑")).toBeDisabled();
          await expect(button("设为默认")).toBeDisabled();
          await expect(button("定制导航")).toHaveCount(Number(mode !== "om"));
          if (mode === "missing" || mode === "limited") {
            await expect(panel.getByText(/成员名单暂不可用/)).toBeVisible();
            await expect(panel.getByText(user.name)).toHaveCount(0);
          } else await expect(panel.getByText(user.name)).toBeVisible();
          if (mode === "dual") {
            await compare("tip", panel.getByText(/这里只列出直接分配/), pair);
            await compare("disabled", button("编辑"), pair + " opacity");
            await button("定制导航").hover();
            await compare("link", button("定制导航"), pair);
            await page.addScriptTag({ type: "module", content: editor });
            await formColors(panel.locator(".cp-form"), false);
          }
          await page.keyboard.press("Escape");
          await expect(entry).toBeFocused();
        }
      }
      expect(
        await panel.evaluate((el) => el.scrollWidth <= el.clientWidth),
      ).toBe(true);
      await page.keyboard.press("Escape");
      await expect(panel).toHaveCount(0);
    }
    // Revoke authority while an authorized detail GET is still in flight.
    mode = "dual";
    await page.goto(origin + "/home?case=late#personas");
    const panel = page.getByRole("dialog", { name: "设置", exact: true });
    let release;
    const gate = new Promise((resolve) => {
      release = resolve;
    });
    const late = origin + root + "/" + row.id;
    await page.route(late, async (route) => {
      await gate;
      await route.fulfill({
        json: {
          ...row,
          directMembers: [user],
          canEdit: false,
          canManageMembers: false,
        },
      });
    });
    const request = page.waitForRequest(late);
    await panel.getByRole("button", { name: /offline-046/ }).click();
    await request;
    try {
      mode = "denied";
      await page.evaluate(() =>
        globalThis.dispatchEvent(new globalThis.Event("focus")),
      );
      await expect(panel.getByRole("alert")).toContainText("无权访问此分区");
    } finally {
      release();
    }
    await page.unrouteAll({ behavior: "wait" });
    await expect(panel.getByText(user.name)).toHaveCount(0);
    await expect(panel.getByRole("alert")).toContainText("无权访问此分区");
    expect(errors).toEqual([]);
    expect(blocked).toEqual([]);
    console.log(width, "9 组静态状态及撤权迟到响应通过");
    await context.close();
  }
} finally {
  await browser.close();
}

expect(failures).toEqual([]);
