// 049 离线对照。仅允许本地文件和受控 GET 夹具，禁止透传。
import { chromium, expect } from "@playwright/test";
import { createRequire } from "node:module";
import { mkdir } from "node:fs/promises";
import { resolve } from "node:path";
import console from "node:console";
import { URL } from "node:url";
import { shellSession } from "../../apps/web/src/__tests__/shell-fixtures.ts";

const shots = resolve("test-results/049-categories");
await mkdir(shots, { recursive: true });
const origin = "https://properties.invalid";
const root = "/bff/v1/custom-properties/";
const refs = {
  "/joint": "specs/phase2-prototypes/batch-1/review.html",
  "/feature": "specs/049-custom-properties/prototype/index.html",
};
const button = (where, name) =>
  where.getByRole("button", { name, exact: true });
const categories = ["用户", "表", "术语"];
const session = shellSession({ loginInstance: "a".repeat(64) });
const items = ["string", "integer", "enum"].map((fieldType) => ({
  name: "offline." + fieldType,
  fieldType,
  supported: fieldType !== "enum",
}));
const referenceTypes = ["entityReference", "entityReference".repeat(5)];
const definitions = {
  category: "user",
  typeRef: { type: "type", id: "00000000-0000-4000-8000-000000000049" },
  items: items
    .map((item, i) => ({
      ...item,
      name: [
        "officeLocation",
        "employeeNumber",
        "employmentType" + "ExtendedMetadataField".repeat(3),
      ][i],
      displayName: ["办公地点", "员工编号", "用工类型及归属组织的历史分类信息"][
        i
      ],
      description: [
        "日常办公所在的城市",
        "内部人员编号",
        "员工的用工形式与所属单位信息，用于核对历史记录中保存的用工分类及相关说明。",
      ][i],
    }))
    .concat(
      referenceTypes.map((fieldType, i) => ({
        name: "reference" + i,
        fieldType,
        supported: false,
        displayName: "关联对象",
        description: "关联的元数据对象",
      })),
    ),
  canCreate: false,
  canEdit: false,
  createTypes: [],
  unavailable: ["createProtection", "editProtection"],
};
const values = {
  unavailable: "editProtection",
  items: [
    ...items.map((definition, i) => ({
      definition,
      editable: false,
      state: "present",
      displayValue: ["原文  保留", "0", "枚举原值"][i],
    })),
    ...["absent", "unrepresentable", "present"].map((state) => ({
      definition: { ...items[1], name: "offline." + state },
      state,
      editable: false,
      ...(state === "present" ? { displayValue: "9007199254740993" } : {}),
    })),
  ],
};
const profile = {
  core: {
    status: "ready",
    description: "离线简介",
    preferredName: null,
    contactEmail: null,
    canEditDescription: false,
  },
  affiliations: { status: "ready", teams: [], domains: [] },
  personalDefault: { status: "failed" },
};
// 单独打包真实编辑器，不给生产宿主提供写适配器。样式仅取自当前 dist。
async function editorBundle() {
  const requireWeb = createRequire(
    new URL("../../apps/web/package.json", import.meta.url),
  );
  const { build } = requireWeb("vite");
  const entry = resolve("apps/web/049-offline.jsx");
  const result = await build({
    root: "apps/web",
    configFile: false,
    define: { "process.env.NODE_ENV": JSON.stringify("production") },
    logLevel: "error",
    plugins: [
      {
        name: "049-offline",
        resolveId(id) {
          if (id === entry) return id;
        },
        load(id) {
          if (id === entry)
            return `
      import React from "react";
      import {createRoot} from "react-dom/client";
      import {DefinitionEditor} from "./src/features/custom-properties/DefinitionEditor";
      import {ValueEditor} from "./src/features/custom-properties/ValueEditor";
      const mount=document.createElement('div');
      document.querySelector('.cp-section').append(mount);
      const root=createRoot(mount);
      const props={revision:'offline',signal:new AbortController().signal,close:()=>root.render(null),reload:()=>{}};
      const definition={name:'offline',supported:true,fieldType:'integer',description:'offline'};
      window.showEditor=(value)=>root.render(value?
        <ValueEditor {...props} row={{definition,state:"absent",editable:true}}/>:
        <DefinitionEditor {...props} data={{category:'user',items:[],createTypes:['string','integer']}}/>);
      window.showEditor(false);
      `;
        },
      },
    ],
    build: {
      write: false,
      lib: { entry, name: "Offline049", formats: ["iife"] },
    },
  });
  return [result].flat()[0].output.find((part) => part.type === "chunk").code;
}
const editors = await editorBundle();
const differences = [];
const transparent = "rgba(0, 0, 0, 0)";
function rgb(hex) {
  return (
    "rgb(" +
    hex
      .match(/../g)
      .map((v) => parseInt(v, 16))
      .join(", ") +
    ")"
  );
}
const ink = rgb("172338"),
  blue = rgb("245edc"),
  muted = rgb("627087"),
  field = rgb("d9e0e9"),
  white = rgb("ffffff");
async function style(node, label, expected) {
  const actual = await node.evaluate(async (el, keys) => {
    await Promise.all(el.getAnimations().map((a) => a.finished));
    const css = globalThis.getComputedStyle(el);
    return Object.fromEntries(keys.map((k) => [k, css[k]]));
  }, Object.keys(expected));
  for (const [k, v] of Object.entries(expected))
    if (actual[k] !== v)
      differences.push(
        [node.page().viewportSize().width, label, k, actual[k], v].join(" "),
      );
}
async function tabs(where, selected, label) {
  for (const name of categories) {
    const active = selected === name;
    await style(button(where, name), label + name, {
      color: active ? blue : muted,
      fontWeight: active ? "600" : "400",
      backgroundColor: transparent,
      borderBottomWidth: "2px",
      borderBottomStyle: "solid",
      borderBottomColor: active ? blue : transparent,
    });
  }
}
const iconColors = { color: rgb("6c49bd"), backgroundColor: rgb("f0ebff") };
const tipColors = { color: rgb("53627a"), backgroundColor: rgb("f5f7fb") };
const fieldColors = {
  borderTopColor: field,
  backgroundColor: white,
  color: ink,
};
async function editorStyles(page, form, reference) {
  const label = reference ? "原型" : "编辑器";
  for (const tag of ["input", "select", "textarea"])
    await style(form.locator(tag).first(), label + tag, fieldColors);
  await form.locator("textarea").focus();
  await style(form.locator("textarea"), label + "焦点", {
    outlineColor: rgb("6292ef"),
    outlineWidth: "2px",
  });
  const primary = button(form, "保存");
  await style(primary, label + "保存", {
    backgroundColor: blue,
    borderTopColor: blue,
    color: white,
  });
  await primary.hover();
  await style(primary, label + "悬停", {
    backgroundColor: rgb("194bb7"),
    color: white,
  });
  await button(form, "取消").hover();
  await style(button(form, "取消"), label + "取消", {
    backgroundColor: rgb("edf1f7"),
    color: ink,
    borderTopColor: rgb("d9e0eb"),
  });
  if (reference) return;
  await primary.click();
  await style(form.getByRole("alert"), "校验失败", { color: rgb("c0392b") });
  await primary.evaluate((el) => {
    el.disabled = true;
  });
  await style(primary, "保存禁用", {
    color: muted,
    opacity: "0.56",
    backgroundColor: transparent,
  });
  await button(form, "取消").click();
  await page.evaluate(() => globalThis.showEditor(true));
}

async function fit(node) {
  await expect(node).toBeVisible();
  expect(
    await node.evaluate((el) => {
      const rect = el.getBoundingClientRect();
      return (
        el.scrollWidth <= el.clientWidth &&
        rect.left >= 0 &&
        rect.right <= globalThis.innerWidth
      );
    }),
  ).toBe(true);
}
async function readOnly(section) {
  await fit(section);
  await expect(
    section.getByRole("button", { name: /新增|编辑|删除|保存|清空/ }),
  ).toHaveCount(0);
  await expect(section.getByRole("dialog")).toHaveCount(0);
  await expect(section.getByText(/模拟另一窗口|评审栏/)).toHaveCount(0);
}
async function run(browser, width) {
  const context = await browser.newContext({
    offline: true,
    serviceWorkers: "block",
    viewport: { width, height: 844 },
  });
  const page = await context.newPage();
  page.setDefaultTimeout(7000);
  const errors = [],
    calls = [];
  await context.routeWebSocket("**/*", (socket) => {
    errors.push("WebSocket");
    return socket.close();
  });
  page.on("pageerror", (e) => errors.push(e.message));
  const access = { personal: "visible", properties: "visible" };
  let denyValues = false;
  let release;
  const ready = new Promise((resolve) => {
    release = resolve;
  });
  const data = {
    "/bff/v1/me": session.user,
    "/bff/v1/shell/session": session,
    "/bff/v1/shell/task-count": { count: 0 },
    "/bff/v1/settings/access": access,
    "/bff/v1/settings/profile": profile,
    [root + "definitions/user"]: definitions,
    [root + "definitions/glossaryTerm"]: {
      ...definitions,
      category: "glossaryTerm",
      items: [],
    },
    [root + "me/values"]: values,
  };
  await context.route("**/*", async (route) => {
    const req = route.request(),
      url = new URL(req.url()),
      path = url.pathname;
    if (url.origin !== origin || req.method() !== "GET") {
      errors.push(req.method() + " " + path);
      return route.abort();
    }
    if (Object.hasOwn(refs, path)) return route.fulfill({ path: refs[path] });
    if (path === "/home")
      return route.fulfill({ path: "apps/web/dist/index.html" });
    if (/^\/static\/[\w.-]+\.(css|js)$/.test(path))
      return route.fulfill({ path: "apps/web/dist" + path });
    if (path.startsWith(root)) {
      calls.push(path.slice(root.length) + url.search);
      if (path === root + "definitions/user") await ready;
      if (
        path === root + "definitions/table" ||
        (path === root + "me/values" && denyValues)
      )
        return route.fulfill({
          status: 403,
          json: { code: "auth.om_forbidden", message: "无权查看" },
        });
    }
    if (Object.hasOwn(data, path)) return route.fulfill({ json: data[path] });
    errors.push("未匹配 " + path);
    return route.abort();
  });
  // 历史原型仅回归原有交互及编辑器。分类和定义表以确认截图为准。
  for (const path of Object.keys(refs)) {
    await page.goto(origin + path + "#properties");
    await fit(page.locator(".panel"));
    await expect(
      page.getByRole("heading", { level: 1, name: "自定义属性" }),
    ).toBeVisible();
    const search = page.getByPlaceholder("搜索属性名称");
    if (path === "/joint") {
      await tabs(page, "用户", "原型");
      await style(
        page.locator(".item .purple").first(),
        "原型图标",
        iconColors,
      );
      await style(page.locator(".tip").last(), "原型说明", tipColors);
      await style(page.locator(".tools .search"), "原型搜索", {
        borderTopColor: field,
      });
      await search.focus();
      await style(page.locator(".tools .search"), "原型搜索焦点", {
        borderTopColor: blue,
      });
    }
    for (const name of categories) {
      await button(page, name).click();
      await search.fill("offline-no-match-049");
      await button(page, "清除筛选").click();
      await expect(search).toHaveValue("");
    }
    await button(page, "新增属性").click();
    await expect(page.getByText("新增术语属性", { exact: true })).toBeVisible();
    if (path === "/joint")
      await editorStyles(page, page.locator("#form"), true);
    await page.keyboard.press("Escape");
    await expect(page.getByText("新增术语属性", { exact: true })).toHaveCount(
      0,
    );
    console.log(width, path, "原型分类、搜索、清除、Esc 通过");
  }
  const panel = page.getByRole("dialog", { name: "设置", exact: true });
  const section = panel.getByRole("region", { name: "自定义属性" });
  const rows = section.locator("tbody tr[data-property]");
  async function capture(name) {
    await fit(panel);
    expect(
      await section.evaluate((el) => el.scrollWidth <= el.clientWidth),
    ).toBe(true);
    await panel.screenshot({
      path: resolve(shots, width + "-" + name + ".png"),
      animations: "disabled",
    });
  }
  const nav = panel.getByRole("navigation", { name: "设置分区" });
  const entry = button(nav, "自定义属性");
  async function settings(mode) {
    await page.goto(origin + "/home?case=" + mode);
    await page.getByLabel(/当前账号：/).click();
    await page.getByRole("menuitem", { name: "设置", exact: true }).click();
    await expect(panel).toBeVisible();
    if (width === 390) await button(panel, "打开导航").click();
    await expect(nav).toBeVisible();
  }
  access.properties = "denied";
  await settings("hidden");
  await expect(entry).toHaveCount(0);
  await page.goto(origin + "/home?case=denied#properties");
  await expect(panel.getByText("无权访问此分区")).toBeVisible();
  await expect(section).toHaveCount(0);
  access.properties = "unknown";
  await page.goto(origin + "/home?case=unknown#properties");
  await expect(panel.getByText(/无法核实权限/)).toBeVisible();
  await expect(section).toHaveCount(0);
  expect(calls.filter((c) => c.startsWith("definitions/"))).toEqual([]);
  access.properties = "visible";
  await button(panel, "重试").click();
  const user = button(section, "用户");
  await expect(user).toBeVisible();
  expect(calls).toEqual([]);
  await user.click();
  try {
    await expect(section.getByRole("status")).toHaveText("正在加载属性定义…");
    await readOnly(section);
  } finally {
    release();
  }
  await expect(rows).toHaveCount(definitions.items.length);
  await readOnly(section);
  await page.keyboard.press("Escape");
  await expect(user).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(panel).toHaveCount(0);
  await page.goto(origin + "/home?case=direct#properties");
  await user.click();
  await expect(rows).toHaveCount(definitions.items.length);
  await readOnly(section);
  await settings("visible");
  await entry.focus();
  await expect(entry).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(section.getByText("数据资产")).toBeVisible();
  for (const name of categories)
    await expect(button(section, name).locator("svg")).toBeVisible();
  await capture("categories");
  await user.click();
  await expect(rows).toHaveCount(definitions.items.length);
  await fit(panel);
  await readOnly(section);
  for (const [i, label] of ["文本", "整数", "enum"].entries())
    await expect(rows.nth(i).getByRole("cell").nth(2)).toHaveText(label);
  await expect(rows.filter({ hasText: "只读" })).toHaveCount(
    definitions.items.length,
  );
  await capture("table");
  if (width === 1440)
    expect(
      await panel.locator(".account-body").evaluate((el) => el.clientWidth),
    ).toBe(826);
  for (const [i, label] of referenceTypes.entries()) {
    const cell = rows.getByText(label, { exact: true });
    const metrics = await cell.evaluate((el) => {
      const range = el.ownerDocument.createRange();
      range.selectNodeContents(el);
      return {
        lines: range.getClientRects().length,
        fits:
          el.scrollWidth <= el.clientWidth &&
          el.scrollHeight <= el.clientHeight,
      };
    });
    expect(metrics.fits).toBe(true);
    if (i === 1) expect(metrics.lines).toBeGreaterThan(1);
    else if (width >= 1280)
      expect(metrics.lines, "桌面 entityReference 应为一行").toBe(1);
  }
  const search = section.getByRole("searchbox", { name: "搜索属性名称" });
  await page.mouse.move(0, 0);
  await style(section.locator(".cp-caption"), "定义标题", {
    color: blue,
    borderBottomColor: blue,
  });
  await style(search, "搜索", fieldColors);
  await search.focus();
  await style(search, "搜索焦点", { borderTopColor: blue });
  const count = calls.length;
  const type = section.getByRole("combobox", { name: "筛选类型" });
  await type.selectOption("enum");
  await search.fill("用工");
  await expect(rows).toHaveCount(1);
  await expect(rows).toContainText("employmentType");
  await expect(rows.getByRole("cell").first()).toHaveText(
    definitions.items[2].name,
  );
  await expect(rows.getByRole("cell").nth(3)).toHaveText(
    definitions.items[2].description,
  );
  const fits = await rows
    .locator("td")
    .evaluateAll((cells) =>
      cells.every(
        (cell) =>
          cell.scrollWidth <= cell.clientWidth &&
          cell.scrollHeight <= cell.clientHeight,
      ),
    );
  expect(fits).toBe(true);
  await capture("long");
  await expect(button(section, "返回分类")).toContainText("返回分类");
  await type.selectOption("integer");
  await expect(rows).toHaveCount(0);
  await button(section, "清除筛选").click();
  await expect(rows).toHaveCount(definitions.items.length);
  expect(calls.length).toBe(count);
  const back = button(section, "返回分类");
  await back.click();
  await button(section, "表").click();
  await expect(section.getByRole("alert")).toBeVisible();
  await expect(rows).toHaveCount(0);
  await readOnly(section);
  await back.click();
  await button(section, "术语").click();
  await expect(section.getByText("未找到自定义属性")).toBeVisible();
  await capture("empty");
  await readOnly(section);
  expect(calls.filter((c) => c.startsWith("definitions/"))).toEqual([
    "definitions/user",
    "definitions/user",
    "definitions/user",
    "definitions/table",
    "definitions/glossaryTerm",
  ]);
  access.properties = "denied";
  for (denyValues of [false, true]) {
    const rows = section.getByRole("listitem");
    const before = calls.length;
    await page.goto(origin + "/home?deny=" + denyValues + "#profile");
    if (denyValues) {
      await expect(section.getByRole("alert")).toBeVisible();
      await expect(rows).toHaveCount(0);
    } else {
      await expect(rows).toHaveCount(values.items.length);
      for (const [i, value] of [
        "原文  保留",
        "0",
        "枚举原值",
        "未填写",
        "无法准确显示",
        "9007199254740993",
      ].entries()) {
        await expect(rows.nth(i)).toContainText("只读");
        expect(await rows.nth(i).locator(".cp-value").textContent()).toBe(
          value,
        );
      }
    }
    await readOnly(section);
    expect(calls.slice(before)).toEqual(["me/values"]);
  }
  await page.addScriptTag({ content: editors });
  expect(errors).toEqual([]);
  const form = section.getByRole("dialog");
  await editorStyles(page, form, false);
  await expect(form).toHaveAttribute("aria-label", "编辑自定义属性");
  await style(form.locator("input"), "本人输入", fieldColors);
  await form.locator("input").fill("1e9");
  await button(form, "保存").click();
  await style(form.getByRole("alert"), "整数错误", { color: rgb("c0392b") });
  await button(form, "取消").click();
  await context.close();
  expect(errors).toEqual([]);
  console.log(
    width,
    "构建版入口、直达拒绝、未知重试、加载、分类、只读、本人值与撤权通过",
    calls,
  );
}
const browser = await chromium.launch();
try {
  console.log("Chromium", browser.version());
  for (const width of [1440, 390, 1280]) await run(browser, width);
} finally {
  await browser.close();
}

expect(differences).toEqual([]);
