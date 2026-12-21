// 042 外壳与导航（T055）：FR-011 路由与选中态、FR-012 历史、FR-014 404、FR-015 二级面板联动、
// 框架联动验收表（双图标条、空间不足、更多）、首次选择与切换 Persona（SC-003、SC-004、SC-005）、
// 领域应用、管理员定制后成员生效（SC-008）。
//
// 测试数据：tests/e2e/shell_fixtures.py 建立专用用户 t042-e2e-member 与两个 Persona（无默认、无定制），
// 结束时按精确名称撤除；不使用、不修改 engineer1 等既有账号的 Persona 状态。
import { execFileSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { expect, test, type Browser, type Page } from "@playwright/test";
import { login, logout } from "./helpers/login";

const PASSWORD = `E2e-${randomBytes(12).toString("hex")}`; // 只在进程内存中
let fixture: { username: string; personas: string[]; domain: string | null };

const fixtures = (action: "setup" | "teardown") =>
  execFileSync("uv", ["run", "python", "tests/e2e/shell_fixtures.py", action], {
    env: { ...process.env, CTX_E2E_SHELL_PASSWORD: PASSWORD },
    stdio: ["ignore", "pipe", "inherit"],
  }).toString();

const member = (
  page: Page,
  target = "/home",
  persona: "later" | "keep" = "later",
) => login(page, fixture.username, target, { password: PASSWORD, persona });

const primary = (page: Page) =>
  page.getByRole("navigation", { name: /^一级导航/ });
// 一级模块列表（用户卡片与个人空间按钮也在主栏 nav 内，选中态与顺序只看这个列表）
const navList = (page: Page) =>
  primary(page).getByRole("list", { name: "导航" });
const subNav = (page: Page, module: string) =>
  page.getByRole("navigation", { name: new RegExp(`^${module}导航`) });
const noOverflow = (page: Page) =>
  page.evaluate(() => document.documentElement.scrollWidth <= innerWidth);

async function expectCurrent(page: Page, module: string | null, sub?: string) {
  const current = navList(page).locator('[aria-current="page"]');
  if (module === null) await expect(current).toHaveCount(0);
  else
    await expect(
      navList(page).getByRole("link", { name: module, exact: true }),
    ).toHaveAttribute("aria-current", "page");
  if (module && sub)
    await expect(
      subNav(page, module).getByRole("link", { name: sub }),
    ).toHaveAttribute("aria-current", "page");
}

async function newMemberPage(browser: Browser) {
  const context = await browser.newContext({ locale: "zh-CN" });
  return context.newPage();
}

test.describe.configure({ mode: "serial" });
test.beforeAll(() => {
  test.setTimeout(180_000);
  fixture = JSON.parse(fixtures("setup").trim().split("\n").pop()!);
});
test.afterAll(() => {
  test.setTimeout(180_000);
  fixtures("teardown");
});

const GOVERN = ["术语库", "本体浏览器", "分类", "指标", "工作流"];
const GOVERN_PATHS = [
  "glossary",
  "ontology",
  "classifications",
  "metrics",
  "workflows",
];
const CONTEXT = ["概览", "AI Context", "文章", "文件", "记忆", "归档"];
const CONTEXT_PATHS = [
  "overview",
  "ai-context",
  "articles",
  "files",
  "memories",
  "archive",
];

for (const viewport of [
  { width: 1280, height: 720 },
  { width: 768, height: 1024 },
]) {
  test(`FR-011 深链与选中态、FR-012 前进后退、FR-014 404（${viewport.width}）`, async ({
    page,
  }) => {
    test.setTimeout(180_000);
    const narrow = viewport.width <= 850;
    await page.setViewportSize(viewport);
    await member(page, "/");
    await expect(page).toHaveURL(/\/home$/);
    await expectCurrent(page, "首页");
    await expect(
      page.getByRole("navigation", {
        name: narrow ? "一级导航（已收起）" : "一级导航",
      }),
    ).toBeVisible();

    await page.goto("/assets");
    await expect(
      page.getByRole("heading", { level: 1, name: /数据资产/ }),
    ).toBeVisible();
    await expectCurrent(page, "探索");
    await page.goto("/assets/sources");
    await expectCurrent(page, "连接");

    // 模块根路径重定向，不产生额外历史（FR-012）
    await page.goto("/governance");
    await expect(page).toHaveURL(/\/governance\/glossary$/);
    await expectCurrent(page, "治理", "术语库");
    await expect(
      page.getByRole("navigation", {
        name: narrow ? "治理导航（已收起）" : "治理导航",
      }),
    ).toBeVisible();
    await page.goBack();
    await expect(page).toHaveURL(/\/assets\/sources$/);
    await expectCurrent(page, "连接");
    await page.goForward();
    await expect(page).toHaveURL(/\/governance\/glossary$/);

    for (const [i, label] of GOVERN.entries()) {
      await page.goto(`/governance/${GOVERN_PATHS[i]}`);
      await expect(
        page.getByRole("heading", { name: `${label}尚未开放` }),
      ).toBeVisible();
      await expectCurrent(page, "治理", label);
    }
    await page.goto("/context-center");
    await expect(page).toHaveURL(/\/context-center\/overview$/);
    for (const [i, label] of CONTEXT.entries()) {
      await page.goto(`/context-center/${CONTEXT_PATHS[i]}`);
      await expect(
        page.getByRole("heading", { name: `${label}尚未开放` }),
      ).toBeVisible();
      await expectCurrent(page, "上下文中心", label);
      expect(await noOverflow(page)).toBe(true);
    }
    // 离开治理或上下文中心后移除原二级栏
    await page.goto("/assets");
    await expect(subNav(page, "上下文中心")).toHaveCount(0);

    await page.goto("/inbox");
    await expect(
      page.getByRole("heading", { level: 1, name: "个人空间" }),
    ).toBeVisible();
    await expectCurrent(page, null);
    await expect(page.getByRole("link", { name: /^个人空间/ })).toHaveAttribute(
      "aria-current",
      "page",
    );
    await page.goto("/approvals");
    await expect(page).toHaveURL(/\/inbox\/tasks$/);
    await page.goto("/agents/new");
    await expect(
      page.getByRole("heading", { name: "对话尚未开放" }),
    ).toBeVisible();
    await expectCurrent(page, null);

    await page.goto("/missing");
    await expect(
      page.getByRole("heading", { name: "页面不存在", level: 1 }),
    ).toBeVisible();
    await page.getByRole("button", { name: "去探索" }).click();
    await expect(page).toHaveURL(/\/assets$/);
    await page.goto("/__dev/ui"); // 生产构建不注册开发示例页
    await expect(
      page.getByRole("heading", { name: "页面不存在", level: 1 }),
    ).toBeVisible();
    await page.getByRole("button", { name: "返回首页" }).click();
    await expect(page).toHaveURL(/\/home$/);
    expect(await noOverflow(page)).toBe(true);
    await page.screenshot({
      path: test.info().outputPath(`shell-${viewport.width}.png`),
      fullPage: true,
    });
  });
}

test("模块切换不重新初始化会话，未开放页不请求业务接口（FR-013、FR-022）", async ({
  page,
}) => {
  await member(page);
  const requests: string[] = [];
  page.on("request", (r) => {
    const path = new URL(r.url()).pathname;
    if (path.startsWith("/bff/")) requests.push(path);
  });
  // 治理与上下文中心各页未开放：只允许外壳自身的待办数请求，不请求业务接口
  for (const label of ["治理", "上下文中心"]) {
    await navList(page).getByRole("link", { name: label, exact: true }).click();
    await expectCurrent(page, label);
  }
  expect(
    requests.every((p) =>
      ["/bff/v1/shell/task-count", "/bff/v1/me"].includes(p),
    ),
  ).toBe(true);
  await navList(page).getByRole("link", { name: "首页", exact: true }).click();
  await expectCurrent(page, "首页");
  // 模块之间切换不重新执行会话初始化
  expect(requests).not.toContain("/bff/v1/shell/session");
});

test("框架联动：双图标条、空间不足（US1、US5，FR-015）", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 720 });
  await member(page, "/governance/classifications");
  await expect(
    page.getByRole("navigation", { name: "一级导航（已收起）" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "收起治理导航" }).click();
  const govRail = page.getByRole("navigation", { name: "治理导航（已收起）" });
  await govRail.getByRole("link", { name: "指标" }).click();
  await expect(page).toHaveURL(/\/governance\/metrics$/);
  await expect(govRail).toBeVisible(); // 同模块切换：保持双图标条
  await expectCurrent(page, "治理", "指标");

  await navList(page)
    .getByRole("link", { name: "上下文中心", exact: true })
    .click();
  await expect(page).toHaveURL(/\/context-center\/overview$/);
  await expect(
    page.getByRole("navigation", { name: "上下文中心导航" }),
  ).toBeVisible();
  await page.goBack(); // 模块变化：重新初始化，二级栏展开
  await expect(page).toHaveURL(/\/governance\/metrics$/);
  await expect(
    page.getByRole("navigation", { name: "治理导航" }),
  ).toBeVisible();
  await expect(
    page.getByRole("navigation", { name: "一级导航（已收起）" }),
  ).toBeVisible();
  await expectCurrent(page, "治理", "指标");

  // 空间不足：缩至 850px 两栏均为图标条，恢复后按普通宽度初始化；用户卡片始终可达
  await page.setViewportSize({ width: 850, height: 720 });
  await expect(govRail).toBeVisible();
  await expect(page.getByLabel(/当前账号：/)).toBeVisible();
  expect(await noOverflow(page)).toBe(true);
  await page.setViewportSize({ width: 1280, height: 720 });
  await expect(
    page.getByRole("navigation", { name: "治理导航" }),
  ).toBeVisible();
  await expect(page.getByLabel(/当前账号：/)).toBeVisible();
});

test("首次选择、稍后与切换 Persona（US2，SC-003、SC-004、SC-005）", async ({
  page,
  browser,
}) => {
  test.setTimeout(180_000);
  const [first, second] = fixture.personas;
  await member(page, "/home", "keep");
  const dialog = page.getByRole("dialog", { name: "选择你的 Persona" });
  await expect(dialog).toBeVisible(); // 双 Persona、无默认：首次进入必弹出
  await expect(dialog.getByRole("radio")).toHaveCount(2);
  await page.keyboard.press("Escape"); // 模态：Esc 不关闭
  await expect(dialog).toBeVisible();
  await dialog.getByRole("button", { name: "稍后" }).click();
  await expect(dialog).toHaveCount(0);
  await page.reload(); // 同一会话保留“稍后”
  await expect(page.getByLabel(/当前账号：/)).toBeVisible();
  await expect(dialog).toHaveCount(0);
  await logout(page);

  // 新会话重新判定：仍无默认，再次弹出；选定并保存为默认
  const page2 = await newMemberPage(browser);
  await member(page2, "/home", "keep");
  const dialog2 = page2.getByRole("dialog", { name: "选择你的 Persona" });
  await dialog2.getByRole("radio", { name: first }).check();
  await dialog2.getByRole("button", { name: "确定" }).click();
  const saved = page2.getByText("已切换并保存为默认 Persona", { exact: true });
  await expect(saved).toBeVisible();
  await expect(saved).toHaveCount(0, { timeout: 10000 });

  // 切换：从打开用户菜单起不超过 3 次点击，2 秒内更新（SC-004）
  await page2.getByLabel(/当前账号：/).click(); // 1
  await page2.getByRole("menuitem", { name: /当前 Persona/ }).click(); // 2
  const started = Date.now();
  await page2.getByRole("menuitemradio", { name: second }).click(); // 3
  await expect(saved).toBeVisible({
    timeout: 2_000,
  });
  expect(Date.now() - started).toBeLessThanOrEqual(2_000);
  await page2.getByLabel(/当前账号：/).click();
  await expect(
    page2.getByRole("menuitem", { name: /当前 Persona/ }),
  ).toContainText(second);
  await page2.context().close();

  // 另一个新会话：不再弹出，当前 Persona 为刚才保存的默认值（SC-005）
  const page3 = await newMemberPage(browser);
  await member(page3, "/home", "keep");
  await expect(page3.getByLabel(/当前账号：/)).toBeVisible();
  await expect(
    page3.getByRole("dialog", { name: "选择你的 Persona" }),
  ).toHaveCount(0);
  await page3.getByLabel(/当前账号：/).click();
  await expect(
    page3.getByRole("menuitem", { name: /当前 Persona/ }),
  ).toContainText(second);
  await page3.context().close();
});

test("应用当前领域后保存为默认，新会话相同（US2，SC-005）", async ({
  page,
  browser,
}) => {
  test.skip(!fixture.domain, "环境中没有顶层领域");
  const domain = fixture.domain!;
  await member(page);
  await page.getByLabel(/当前账号：/).click();
  await page.getByRole("menuitem", { name: "域范围", exact: true }).click();
  const picker = page.getByRole("dialog", { name: "选择当前领域" });
  await picker.getByRole("treeitem", { name: domain }).first().click();
  await picker.getByRole("button", { name: "应用" }).click();
  await expect(page.getByLabel(/当前账号：/)).toContainText(domain);
  await page.context().close();

  const page2 = await newMemberPage(browser);
  await member(page2);
  await expect(page2.getByLabel(/当前账号：/)).toContainText(domain);
  // 恢复为全部领域，避免影响后续用例
  await page2.getByLabel(/当前账号：/).click();
  await page2.getByRole("menuitem", { name: "域范围", exact: true }).click();
  const picker2 = page2.getByRole("dialog", { name: "选择当前领域" });
  await picker2
    .getByRole("treeitem", { name: "全部领域（不按领域过滤）" })
    .click();
  await picker2.getByRole("button", { name: "应用" }).click();
  await expect(page2.getByLabel(/当前账号：/)).toContainText("全部领域");
  await page2.context().close();
});

test("管理员定制 Persona 侧栏，成员下次进入生效（US3，SC-008、SC-012 更多）", async ({
  page,
  browser,
}) => {
  test.setTimeout(180_000);
  const persona = fixture.personas[1]; // 上一用例已保存为成员的默认 Persona
  await login(page, "admin1");
  const started = Date.now();
  await page.getByLabel(/当前账号：/).click();
  await page.getByRole("menuitem", { name: "设置", exact: true }).click();
  const settings = page.getByRole("dialog", { name: "设置" });
  await settings
    .getByRole("button", { name: "Persona 导航", exact: true })
    .click();
  const select = settings.getByRole("combobox", { name: "Persona" });
  await select.selectOption({ label: persona });
  await expect(settings.getByText("使用默认导航")).toBeVisible();
  await settings.getByRole("button", { name: "隐藏 连接" }).click();
  await settings.getByRole("button", { name: "移入“更多” 治理" }).click();
  await settings.getByRole("button", { name: "保存" }).click();
  await expect(
    page.getByRole("status").filter({
      hasText: "已保存。该 Persona 的成员下次加载时生效",
    }),
  ).toBeVisible();
  expect(Date.now() - started).toBeLessThan(60_000); // SC-008：一次定制不超过 1 分钟

  const memberPage = await newMemberPage(browser);
  await member(memberPage);
  const nav = navList(memberPage);
  await expect(
    nav.getByRole("link", { name: "连接", exact: true }),
  ).toHaveCount(0);
  await expect(
    nav.getByRole("link", { name: "治理", exact: true }),
  ).toHaveCount(0);
  const order = async () =>
    (await nav.locator(":scope > li").allTextContents()).map((t) => t.trim());
  await expect(nav.getByRole("button", { name: "更多" })).toBeVisible();
  const before = await order();
  expect(before).toEqual(["首页", "探索", "上下文中心", "更多"]);
  await nav.getByRole("button", { name: "更多" }).click();
  await memberPage
    .getByRole("menu", { name: "更多" })
    .getByRole("menuitem", { name: "治理", exact: true })
    .click();
  await expect(memberPage).toHaveURL(/\/governance\/glossary$/);
  await expect(nav.getByRole("button", { name: "更多" })).toHaveAttribute(
    "aria-current",
    "page",
  );
  // 隐藏不阻断深链；隐藏的一级项不高亮
  await memberPage.goto("/assets/sources");
  await expectCurrent(memberPage, null);
  await memberPage.reload();
  await expect(nav.getByRole("button", { name: "更多" })).toBeVisible();
  await expect.poll(order).toEqual(before); // 重新加载后顺序一致
  await memberPage.context().close();
});

test("数据资产浏览栏可用鼠标拖动调整宽度，刷新后保持（负责人 2026-11-08 反馈）", async ({
  page,
}) => {
  await page.addInitScript(() => {
    if (!sessionStorage.getItem("ctx.e2e.widthReset")) {
      localStorage.removeItem("ctx.secondaryWidth");
      sessionStorage.setItem("ctx.e2e.widthReset", "1");
    }
  });
  // 042：浏览栏属于探索（/assets）；连接页没有浏览栏
  await member(page, "/assets");
  const sep = page.getByRole("separator", { name: "调整浏览栏宽度" });
  const b = (await sep.boundingBox())!;
  await page.mouse.move(b.x + 3, b.y + 300);
  await page.mouse.down();
  await page.mouse.move(b.x + 123, b.y + 300, { steps: 6 });
  await page.mouse.up();
  await expect(sep).toHaveAttribute("aria-valuenow", "356");
  await page.reload();
  await expect(
    page.getByRole("separator", { name: "调整浏览栏宽度" }),
  ).toHaveAttribute("aria-valuenow", "356");
});
