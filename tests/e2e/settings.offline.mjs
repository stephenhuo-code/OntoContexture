// T069：仅拦截本地文件和显式内存夹具。不监听端口，不访问任何外部主机。
import { chromium, expect } from "@playwright/test";
import {
  shellSession,
  QE,
  SQE,
  DEFAULT_NAV,
} from "../../apps/web/src/__tests__/shell-fixtures.ts";

const origin = "https://settings.invalid";
const references = {
  "/joint": "specs/phase2-prototypes/batch-1/review.html",
  "/feature": "specs/045-personal-settings/prototype/index.html",
};
const entries = ["当前 Persona", "我的数据与关注", "设置", "退出"];
const sections = [
  "个人资料",
  "权限",
  "偏好设置",
  "Persona 管理",
  "Persona 导航",
  "成员与团队",
  "自定义属性",
  "治理设置",
  "我的数据与关注",
];
const browser = await chromium.launch();

const palette = {
  blue: "#245edc",
  ink: "#172338",
  muted: "#627087",
  line: "#e4e9f1",
  bg: "#f5f7fb",
  soft: "#eaf1ff",
  surface: "#fff",
  field: "#d9e0e9",
  hover: "#edf1f7",
  focus: "#6292ef",
  active: "#e6efff",
  "primary-hover": "#194bb7",
  tip: "#53627a",
  plain: "#d9e0eb",
};
const style = (node, property) =>
  node.evaluate(
    (el, key) => globalThis.getComputedStyle(el).getPropertyValue(key).trim(),
    property,
  );
async function color(node, property, hex) {
  const rgb = hex
    .slice(1)
    .match(/../g)
    .map((x) => Number.parseInt(x, 16))
    .join(", ");
  expect(await style(node, property), property + " " + hex).toBe(
    "rgb(" + rgb + ")",
  );
}
// 子区可以自行定义段落与无类按钮。把独立样式放在宿主之前，以便捕捉同权重覆盖。
async function sectionIsolation(panel) {
  const body = panel.locator(".account-body");
  await body.evaluate((el) => {
    const doc = el.ownerDocument;
    const section = doc.createElement("section");
    section.className = "isolation-probe";
    const css = doc.createElement("style");
    css.id = "probe-style";
    css.textContent = `
      .isolation-probe p { color: #123456 }
      .isolation-probe button { background: #234567 }
      .isolation-probe button:hover { background: #345678 }
      .isolation-probe button:disabled { opacity: .75 }
    `;
    doc.head.prepend(css);
    section.innerHTML =
      "<p>子区</p><button>操作</button><button disabled>禁用</button>";
    el.prepend(section);
  });
  const probe = body.locator(".isolation-probe");
  const button = probe.locator("button").first();
  await color(probe.locator("p"), "color", "#123456");
  await probe.locator("p").hover();
  await color(button, "background-color", "#234567");
  await button.hover();
  await color(button, "background-color", "#345678");
  expect(await style(probe.locator("button:disabled"), "opacity")).toBe("0.75");
  await probe.evaluate((el) => {
    el.ownerDocument.getElementById("probe-style").remove();
    el.remove();
  });
}
async function hostColors(page, panel) {
  expect(await style(page.locator(".account-shade"), "background-color")).toBe(
    "rgba(20, 38, 68, 0.33)",
  );
  for (const [key, value] of Object.entries(palette))
    expect(await style(panel, "--b1-" + key), key).toBe(value);
  for (const [key, token] of Object.entries({
    primary: "blue",
    "primary-hover": "primary-hover",
    ink: "ink",
    muted: "muted",
    border: "line",
    surface: "surface",
    background: "bg",
  }))
    expect(await style(panel, "--ctx-" + key), key).toBe(palette[token]);
  await color(panel, "background-color", "#ffffff");
  await color(panel.locator(".account-body > h2"), "color", palette.ink);
  await color(
    panel.locator(".account-main > header"),
    "border-bottom-color",
    palette.line,
  );
  await color(
    panel.getByRole("button", { name: "关闭", exact: true }),
    "color",
    "#58677e",
  );
  await color(
    panel.getByRole("button", { name: "查看权限" }),
    "color",
    palette.blue,
  );
}
async function fullPanel(page, panel, width, name, icon) {
  const heading = panel.locator(".account-body > h2");
  const tile = heading.locator(".account-heading-icon:first-child");
  await expect(
    tile
      .locator('svg[data-icon="' + icon + '"][aria-hidden=true] path')
      .first(),
  ).toBeVisible();
  await color(tile, "background-color", palette.blue);
  await color(tile.locator("svg"), "color", "#ffffff");
  expect(await style(tile, "border-radius")).toBe("11px");
  await expect(panel.locator(".account-main > header svg")).toHaveCount(0);
  const body = panel.locator(".account-body");
  await fit(body);
  // 仅为导出长图解除面板高度上限，保持实际宽度。交互与布局检查使用原视口。
  const height = await panel.evaluate(
    (el) =>
      el.querySelector(".account-body").scrollHeight +
      el.querySelector("header").offsetHeight +
      2,
  );
  const original = page.viewportSize();
  try {
    await page.setViewportSize({ width, height: height + 40 });
    await panel.evaluate((el, h) => {
      el.style.height = h + "px";
    }, height);
    await expect
      .poll(() => body.evaluate((el) => el.scrollHeight <= el.clientHeight))
      .toBe(true);
    await panel.screenshot({
      path: "test-results/045-permissions/" + width + "-" + name + ".png",
    });
  } finally {
    await panel.evaluate((el) => el.style.removeProperty("height"));
    await page.setViewportSize(original);
  }
}
async function fit(panel) {
  await expect(panel).toBeVisible();
  expect(
    await panel.evaluate(
      (el) =>
        el.scrollWidth <= el.clientWidth &&
        el.getBoundingClientRect().right <= globalThis.innerWidth &&
        el.getBoundingClientRect().left >= 0,
    ),
  ).toBe(true);
}
async function ordered(rows, expected) {
  await expect(rows).toHaveCount(expected.length);
  for (const [i, label] of expected.entries())
    await expect(rows.nth(i)).toContainText(label);
}
try {
  for (const width of [1280, 390]) {
    const narrow = width < 850;
    const context = await browser.newContext({
      viewport: { width, height: 840 },
      offline: true,
      serviceWorkers: "block",
    });
    const page = await context.newPage();
    page.setDefaultTimeout(7000);
    const calls = [];
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    const identity = shellSession({
      loginInstance: "a".repeat(64),
      isAdmin: true,
      personas: [QE, SQE],
      currentPersona: { state: "selected", persona: QE },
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
    const group = {
      type: "team",
      id: "d232f855-cc09-47b1-a023-c0b09e8d1343",
      name: "联合测试组",
    };
    const member = {
      type: "user",
      id: "3fa3dfd7-69cf-40ed-82df-c85a0185c711",
      name: "离线成员",
    };
    const node = {
      team: group,
      path: [group.id],
      teamType: "Group",
      hasVisibleChildren: false,
    };
    const teams = "/bff/v1/members/teams";
    const profile = {
      core: {
        status: "ready",
        description: "离线简介",
        preferredName: "离线首选名",
        contactEmail:
          "long-address-for-responsive-layout@offline.example.invalid",
        canEditDescription: true,
      },
      affiliations: {
        status: "ready",
        teams: [group],
        domains: [{ name: "离线所属域" }],
      },
      personalDefault: { status: "ready", persona: QE },
    };
    const json = {
      [teams]: { items: [node] },
      [teams + "/" + group.id]: {
        node,
        defaultRoles: { state: "ready", value: [] },
        defaultPersona: { state: "denied" },
      },
      [teams + "/" + group.id + "/users"]: { items: [{ user: member }] },
      [teams + "/" + group.id + "/assets"]: { state: "unverified" },
      ["/bff/v1/members/users/" + member.id]: {
        user: member,
        description: "详情仅本次可见",
        roles: { state: "denied" },
        teams: { state: "denied" },
        personas: { state: "denied" },
      },
      "/bff/v1/me": identity.user,
      "/bff/v1/shell/session": identity,
      "/bff/v1/shell/task-count": { count: 0 },
      "/bff/v1/settings/access": access,
      "/bff/v1/settings/profile": profile,
      "/bff/v1/custom-properties/me/values": { items: [] },
      "/bff/v1/settings/permissions": {
        membership: {
          status: "ready",
          teams: [],
          directRoles: [],
          inheritedRoles: [],
        },
        digest: { status: "failed" },
      },
      "/bff/v1/shell/personas": { personas: [QE, SQE] },
      ["/bff/v1/shell/navigation/" + QE.id]: { ...DEFAULT_NAV, raw: [] },
    };
    await context.route("**/*", (route) => {
      const req = route.request();
      const url = new globalThis.URL(req.url());
      if (url.origin !== origin) return route.abort();
      const path = url.pathname;
      if (req.method() === "PATCH" && path === "/bff/v1/settings/profile/bio") {
        calls.push(path);
        return route.fulfill({
          status: 409,
          json: { code: "settings.bio_conflict" },
        });
      }
      if (req.method() !== "GET") return route.abort();
      if (Object.hasOwn(references, path))
        return route.fulfill({ path: references[path] });
      if (path === "/home")
        return route.fulfill({ path: "apps/web/dist/index.html" });
      if (/^\/static\/[\w.-]+\.(css|js)$/.test(path))
        return route.fulfill({ path: "apps/web/dist" + path });
      calls.push(path);
      if (Object.hasOwn(json, path)) return route.fulfill({ json: json[path] });
      return route.fulfill({ status: 404, json: { code: "test.unmatched" } });
    });
    for (const key of Object.keys(references)) {
      await page.goto(origin + key + "#menu");
      const menu = page.getByRole("dialog", { name: "用户菜单" });
      await ordered(menu.locator("button"), ["", "当前领域", ...entries]);
      await color(menu, "border-top-color", palette.line);
      await color(menu.locator("button").first(), "color", "#37465e");
      await menu.locator("button").first().click();
      const ref = page.getByRole("dialog", { name: "个人资料", exact: true });
      await fit(ref);
      await color(ref.locator(".cover"), "background-color", "#d7eaff");
      await color(
        ref.getByText("查看权限", { exact: true }),
        "color",
        palette.blue,
      );
      await ref.getByRole("button", { name: "编辑资料", exact: true }).click();
      await expect(page.getByRole("textbox")).toHaveCount(1);
      await page.keyboard.press("Escape");
      await expect(page.getByRole("textbox")).toHaveCount(0);
      await ref.getByText("查看权限", { exact: true }).click();
      await expect(
        page.getByRole("dialog", { name: "权限", exact: true }),
      ).toBeVisible();
      await page.keyboard.press("Escape");
      await expect(ref).toBeVisible();
      if (narrow) await ref.getByRole("button", { name: "设置导航" }).click();
      await ordered(ref.locator("#side button.nav"), sections);
      await expect(ref.locator("#side .sidehead > svg")).toBeVisible();
      await expect(ref.locator("#side button.nav > svg")).toHaveCount(
        sections.length,
      );
      await ref.locator("#side").getByText("偏好设置", { exact: true }).click();
      await expect(
        page.getByRole("switch", { name: "紧凑侧栏" }),
      ).toBeVisible();
      globalThis.console.log(
        width,
        key,
        "菜单、分组、资料、权限返回、偏好通过",
      );
    }
    await page.goto(origin + "/home");
    const avatar = page.getByLabel(/当前账号：/);
    await avatar.click();
    const rows = page.getByRole("menuitem");
    await ordered(rows, ["", "域范围", ...entries]);
    await color(page.locator(".user-menu"), "border-top-color", palette.line);
    await color(rows.first(), "color", "#37465e");
    await rows.nth(1).hover();
    await color(rows.nth(1), "background-color", palette.hover);
    await rows.first().click();
    const panel = page.getByRole("dialog", { name: "设置", exact: true });
    await fit(panel);
    await hostColors(page, panel);
    await expect(panel.getByText("暂无自定义属性")).toBeVisible();
    await fullPanel(page, panel, width, "profile", "user");
    for (const [title, labels] of [
      ["基本信息", ["首选名称", "邮箱", "所属团队"]],
      ["身份与访问", ["用户角色", "默认用户角色", "所属领域", "权限"]],
    ]) {
      const region = panel.getByRole("region", { name: title, exact: true });
      const card = region.locator("dl");
      await fit(card);
      await expect(region.locator("h3 + dl")).toHaveCount(1);
      await ordered(card.locator("dt"), labels);
      await color(card, "background-color", "#ffffff");
      await color(card, "border-top-color", palette.line);
      expect(await style(card, "border-top-width")).toBe("1px");
      expect(await style(card, "border-radius")).toBe("12px");
      for (const [i, row] of (
        await card.locator(":scope > div").all()
      ).entries()) {
        expect(await style(row, "border-top-width")).toBe(i ? "1px" : "0px");
        if (i) await color(row, "border-top-color", palette.line);
        const left = await row.locator("dt").boundingBox();
        const right = await row.locator("dd").boundingBox();
        expect(left.x + left.width).toBeLessThanOrEqual(right.x);
        expect(await style(row.locator("dd"), "text-align")).toBe("right");
        expect(
          await row.evaluate((el) =>
            Array.from(el.children).every(
              (cell) => cell.scrollWidth <= cell.clientWidth + 1,
            ),
          ),
        ).toBe(true);
      }
    }
    await expect(panel.getByText("离线所属域")).toBeVisible();
    const edit = panel.getByRole("button", { name: "编辑简介", exact: true });
    await color(panel.locator(".account-cover"), "background-color", "#d7eaff");
    await color(panel.locator(".account-summary > span"), "color", "#335a9a");
    await color(panel.locator(".account-summary > p"), "color", palette.tip);
    await color(edit, "border-top-color", palette.plain);
    await edit.click();
    const dialog = page.getByRole("dialog", { name: "编辑简介", exact: true });
    await fit(dialog);
    const input = dialog.getByRole("textbox");
    await color(input, "border-top-color", palette.field);
    await input.fill("冲突草稿");
    await color(input, "outline-color", palette.focus);
    const save = dialog.getByRole("button", { name: "保存", exact: true });
    await color(save, "background-color", palette.blue);
    await save.hover();
    await color(save, "background-color", palette["primary-hover"]);
    await save.click();
    await expect(dialog).toContainText("冲突");
    await expect(save).toBeDisabled();
    await color(save, "color", palette.muted);
    expect(await style(save, "opacity")).toBe("0.56");
    expect(await style(save, "background-color")).toBe("rgba(0, 0, 0, 0)");
    await expect(input).toHaveValue("冲突草稿");
    await page.keyboard.press("Escape");
    await expect(edit).toBeFocused();
    const teamLink = panel.getByRole("button", { name: group.name });
    await teamLink.click();
    await expect(
      panel.getByRole("heading", { name: group.name, exact: true }),
    ).toBeVisible();
    await expect(
      panel
        .getByRole("navigation", { name: "成员路径" })
        .locator('[aria-current="page"]'),
    ).toHaveText(group.name);
    await expect(panel.getByRole("navigation", { name: "团队树" })).toHaveCount(
      0,
    );
    await sectionIsolation(panel);
    await panel.getByText(member.name, { exact: true }).click();
    await expect(panel).toContainText("详情仅本次可见");
    await page.keyboard.press("Escape");
    await expect(panel).not.toContainText("详情仅本次可见");
    await expect(
      panel.getByRole("heading", { name: group.name, exact: true }),
    ).toBeVisible();
    await expect(panel.getByRole("tab", { name: "用户" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    await page.keyboard.press("Escape");
    await expect(teamLink).toBeFocused();
    const check = panel.getByRole("button", { name: "查看权限" });
    await check.click();
    await expect(
      panel.getByRole("heading", { name: "直接角色", exact: true }),
    ).toBeVisible();
    await expect(panel.getByText(/读取失败/)).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(check).toBeFocused();
    json["/bff/v1/settings/permissions"].digest = {
      status: "ready",
      totalRoles: 0,
      totalRules: 0,
      totalPolicies: 0,
      teamCount: 0,
      effectiveOperations: [],
      deniedOperations: [],
      grants: [],
    };
    await check.click();
    await expect(panel.getByText("未分配直接角色")).toBeVisible();
    await expect(panel.getByText("暂无团队授权路径")).toBeVisible();
    const stats = panel.locator(".account-stats > div").first();
    await color(stats, "background-color", "#ffffff");
    await color(stats, "color", palette.ink);
    await color(stats, "border-top-color", palette.line);
    await page.keyboard.press("Escape");
    await expect(check).toBeFocused();
    const direct = { id: "r1", name: "资料维护员" },
      inherited = { id: "r2", name: "质量审核员" };
    const policy = (name, allowedOperations, deniedOperations) => ({
      policy: { id: name, name },
      ruleCount: allowedOperations.length + deniedOperations.length,
      allowedOperations,
      deniedOperations,
    });
    json["/bff/v1/settings/permissions"] = {
      membership: {
        status: "ready",
        teams: [group],
        directRoles: [direct],
        inheritedRoles: [inherited],
      },
      digest: {
        status: "ready",
        totalRoles: 2,
        totalPolicies: 3,
        totalRules: 4,
        teamCount: 1,
        effectiveOperations: ["ViewAll", "EditDescription"],
        deniedOperations: ["Delete"],
        grants: [
          {
            source: "direct",
            role: direct,
            teamPath: [],
            policies: [policy("资料维护策略", ["EditDescription"], [])],
          },
          {
            source: "teamRole",
            role: inherited,
            teamPath: [group],
            policies: [policy("质量审核策略", ["ViewAll"], ["Delete"])],
          },
          {
            source: "teamPolicy",
            role: null,
            teamPath: [group],
            policies: [policy("团队只读策略", ["ViewAll"], [])],
          },
        ],
      },
    };
    await check.click();
    const permissions = panel.locator(".permission-page");
    await ordered(permissions.locator("h3"), [
      "成员资格",
      "权限摘要",
      "直接角色",
      "团队权限",
    ]);
    await ordered(permissions.locator("dd"), [
      group.name,
      direct.name,
      inherited.name,
    ]);
    const cards = permissions.locator(".account-stats > div");
    await expect(cards).toHaveCount(3);
    for (const card of await cards.all()) await fit(card);
    if (!narrow) {
      const tops = await cards.evaluateAll((nodes) =>
        nodes.map((n) => n.getBoundingClientRect().top),
      );
      expect(tops).toEqual([tops[0], tops[0], tops[0]]);
    }
    await ordered(permissions.locator(".account-stats strong"), [
      "2",
      "3",
      "1",
    ]);
    await ordered(permissions.locator("h4"), [
      "直接角色 / 资料维护员",
      "团队继承角色 / 联合测试组 / 质量审核员",
      "团队策略 / 联合测试组",
    ]);
    const policyRow = permissions.locator("details").nth(1);
    await expect(policyRow.locator("summary")).toContainText("2 条规则");
    await policyRow.locator("summary").press("Enter");
    await expect(policyRow.getByText("Delete")).toBeHidden();
    await policyRow.locator("summary").press("Space");
    await expect(policyRow.getByText("Delete")).toBeVisible();
    await expect(policyRow.getByText("ViewAll")).toBeVisible();
    await fullPanel(page, panel, width, "permissions", "govern");
    await page.keyboard.press("Escape");
    await expect(check).toBeFocused();
    const nav = panel.getByRole("navigation", { name: "设置分区" });
    if (narrow) {
      await expect(nav).toBeHidden();
      await panel.getByText("打开导航").click();
      await page.keyboard.press("Escape");
      await expect(nav).toBeHidden();
      await panel.getByText("打开导航").click();
    }
    await ordered(nav.locator("button:not(.account-mobile)"), sections);
    expect(await style(nav, "width")).toBe("224px");
    await expect(
      nav.locator('strong > svg[data-icon="menu-gear"]'),
    ).toBeVisible();
    const icons = nav.locator("button:not(.account-mobile) > svg:first-child");
    expect(
      await icons.evaluateAll((nodes) => nodes.map((n) => n.dataset.icon)),
    ).toEqual([
      "user",
      "govern",
      "sliders",
      "menu-persona",
      "menu",
      "team",
      "tags",
      "govern",
      "database",
    ]);
    for (const icon of await icons.all())
      await expect(icon.locator("path").first()).toBeVisible();
    await expect(nav.getByRole("button", { name: /治理设置/ })).toBeDisabled();
    await color(nav, "background-color", "#f8fafd");
    await color(nav, "border-right-color", palette.line);
    await color(nav.locator("small").first(), "color", "#72819a");
    const active = nav.locator("[aria-current]");
    await color(active, "background-color", palette.active);
    await color(active, "color", palette.blue);
    expect(await style(active, "font-weight")).toBe("600");
    const pref = nav.getByText("偏好设置", { exact: true });
    await color(pref, "color", "#37465e");
    await pref.hover();
    await color(pref, "background-color", palette.hover);
    await pref.click();
    const toggle = panel.getByRole("switch", { name: "紧凑侧栏" });
    await color(toggle, "background-color", "#aeb9ca");
    await toggle.click();
    await color(toggle, "background-color", palette.blue);
    await expect(toggle).toHaveAttribute("aria-checked", "true");
    await page.keyboard.press("Escape");
    await expect(check).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(avatar).toBeFocused();
    // 两个同名持有项，核对首次选择、菜单、本人默认、导航选择器的一致性。
    const held = [QE, SQE].map((p) => ({
      ...p,
      name: "联合岗位",
      fixedName: p.fqn,
      disambiguate: true,
    }));
    const labels = held.map((p) => "联合岗位（" + p.fixedName + "）");
    identity.personas = held;
    identity.currentPersona = { state: "unselected", needsChoice: true };
    json["/bff/v1/shell/personas"] = { personas: held };
    profile.personalDefault.persona = held[0];
    await page.goto(origin + "/home");
    const picker = page.getByRole("dialog", { name: "选择你的 Persona" });
    await ordered(picker.getByRole("radio"), labels);
    await expect(picker.getByRole("button", { name: "确定" })).toBeDisabled();
    await page.keyboard.press("Escape");
    await expect(picker).toBeVisible();
    identity.currentPersona = { state: "selected", persona: held[0] };
    await page.reload();
    await avatar.click();
    const current = page.getByRole("menuitem", { name: /当前 Persona/ });
    await expect(current).toContainText(labels[0]);
    await current.click();
    await ordered(page.getByRole("menuitemradio"), labels);
    await page.keyboard.press("Escape");
    await expect(current).toBeFocused();
    await page.keyboard.press("Escape");
    await expect(avatar).toBeFocused();
    await page.goto(origin + "/home#profile");
    await expect(
      panel.locator("dt").filter({ hasText: "默认用户角色" }).locator("../dd"),
    ).toContainText(labels[0]);
    for (const name of labels)
      await expect(panel.getByRole("button", { name })).toBeVisible();
    await page.goto(origin + "/home#navigation");
    await ordered(
      panel.getByRole("combobox", { name: "Persona" }).locator("option"),
      labels,
    );
    await page.keyboard.press("Escape");
    await expect(panel).toHaveCount(0);
    await page.goto(origin + "/home#profile");
    await expect(teamLink).toBeVisible();
    await expect(
      panel.getByRole("region", { name: "自定义属性" }),
    ).toBeVisible();
    access.memberTeams = "denied";
    await page.evaluate(() =>
      globalThis.dispatchEvent(new globalThis.Event("focus")),
    );
    await expect(teamLink).toHaveCount(0);
    await expect(panel.getByText(group.name, { exact: true })).toBeVisible();
    await edit.click();
    await input.fill("换人前草稿");
    identity.loginInstance = "b".repeat(64);
    await page.evaluate(() =>
      globalThis.dispatchEvent(new globalThis.Event("focus")),
    );
    await expect(panel).toHaveCount(0);
    await expect(input).toHaveCount(0);
    await expect(page.getByRole("region", { name: "自定义属性" })).toHaveCount(
      0,
    );
    access.personal = "denied";
    access.personas = "denied";
    calls.length = 0;
    await avatar.click();
    await page.getByRole("menuitem", { name: "设置", exact: true }).click();
    await expect(
      panel.getByRole("combobox", { name: "Persona" }),
    ).toBeVisible();
    await color(
      panel.getByRole("combobox", { name: "Persona" }),
      "border-top-color",
      palette.field,
    );
    await page.evaluate(() => {
      globalThis.location.hash = "profile";
    });
    await expect(panel).toContainText("无权访问此分区");
    expect(
      calls.filter(
        (p) =>
          p.includes("/settings/profile") ||
          p.includes("/custom-properties/") ||
          p.startsWith("/bff/v1/personas"),
      ),
    ).toEqual([]);
    await page.keyboard.press("Escape");
    identity.isAdmin = false;
    access.navigation = "denied";
    await page.goto(origin + "/home#navigation");
    await expect(panel).toContainText("无权访问此分区");
    await expect(panel.getByRole("combobox")).toHaveCount(0);
    expect(errors).toEqual([]);
    await context.close();
    globalThis.console.log(
      width,
      "静态构建、焦点、简介冲突、部分失败、独立入口与撤权通过",
    );
  }
} finally {
  await browser.close();
}
