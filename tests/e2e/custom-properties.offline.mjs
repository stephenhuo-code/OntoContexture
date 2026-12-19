// 049 离线对照。仅允许本地文件和受控 GET 夹具，禁止透传。
import { chromium, expect } from "@playwright/test";
import console from "node:console";
import { URL } from "node:url";
import { shellSession } from "../../apps/web/src/__tests__/shell-fixtures.ts";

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
const definitions = {
  category: "user",
  typeRef: { type: "type", id: "00000000-0000-4000-8000-000000000049" },
  items,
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
  for (const path of Object.keys(refs)) {
    await page.goto(origin + path + "#properties");
    await fit(page.locator(".panel"));
    await expect(
      page.getByRole("heading", { level: 1, name: "自定义属性" }),
    ).toBeVisible();
    const search = page.getByPlaceholder("搜索属性名称");
    for (const name of categories) {
      await button(page, name).click();
      await search.fill("offline-no-match-049");
      await button(page, "清除筛选").click();
      await expect(search).toHaveValue("");
    }
    await button(page, "新增属性").click();
    await expect(page.getByText("新增术语属性", { exact: true })).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.getByText("新增术语属性", { exact: true })).toHaveCount(
      0,
    );
    console.log(width, path, "原型分类、搜索、清除、Esc 通过");
  }
  const panel = page.getByRole("dialog", { name: "设置", exact: true });
  const section = panel.getByRole("region", { name: "自定义属性" });
  const rows = section.getByRole("listitem");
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
  try {
    await expect(section.getByRole("status")).toHaveText("正在加载属性定义…");
    await readOnly(section);
  } finally {
    release();
  }
  await expect(rows).toHaveCount(items.length);
  await readOnly(section);
  await page.keyboard.press("Escape");
  await expect(panel).toHaveCount(0);
  await page.goto(origin + "/home?case=direct#properties");
  await expect(
    section.getByRole("heading", { level: 1, name: "自定义属性" }),
  ).toBeVisible();
  await expect(rows).toHaveCount(items.length);
  await readOnly(section);
  await settings("visible");
  await entry.focus();
  await expect(entry).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(rows).toHaveCount(items.length);
  await fit(panel);
  await readOnly(section);
  for (const [i, label] of ["文本", "整数", "enum"].entries())
    await expect(rows.nth(i)).toContainText(label + " · 只读");
  const search = section.getByRole("searchbox", { name: "搜索属性名称" });
  const count = calls.length;
  await search.fill("offline.enum");
  await expect(rows).toHaveCount(1);
  await expect(rows).toContainText("offline.enum");
  await search.fill("no-match");
  await expect(rows).toHaveCount(0);
  await button(section, "清除筛选").click();
  await expect(rows).toHaveCount(items.length);
  expect(calls.length).toBe(count);
  await button(section, "表").click();
  await expect(section.getByRole("alert")).toBeVisible();
  await expect(rows).toHaveCount(0);
  await readOnly(section);
  await button(section, "术语").click();
  await expect(section.getByText("暂无自定义属性")).toBeVisible();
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
  for (const width of [390, 1280]) await run(browser, width);
} finally {
  await browser.close();
}
