import type { components } from "../../packages/ts-api/src/bff";
// 仅在已授权的 047 隔离窗口运行。未预约不读取账号，不计入验收。
import { expect, test, type Locator, type Page } from "@playwright/test";
import { login, logout, APP_ORIGIN } from "./helpers/login";
import { account } from "./helpers/settings";
import type {
  MemberRow,
  MemberDetail,
  MemberTeamNode,
  MemberTeamAsset,
  MemberTeamAssetSummary,
} from "../../packages/ts-api/src/index";
const scheduled = process.env.CTX_E2E_047 === "1";
test.skip(!scheduled, "047 隔离联验待预约");
if (scheduled) {
  const approved = process.env.CTX_E2E_047_ORIGIN;
  if (
    !approved ||
    approved !== APP_ORIGIN ||
    !approved.startsWith("https://") ||
    !URL.canParse(approved) ||
    new URL(approved).origin !== approved
  )
    throw Error("047 预约源不匹配，请核对两个 HTTPS 入口");
}
test.use({ trace: "off", screenshot: "off", video: "off" });

function fixture(role: string) {
  const user = process.env["CTX_E2E_047_" + role];
  if (!user || !/^t047-[a-z0-9-]+$/.test(user))
    throw Error("缺少专用夹具 " + role);
  return user;
}
const root = "/bff/v1/members";
function watch(page: Page) {
  const writes: string[] = [];
  const reads: string[] = [];
  page.on("request", (req) => {
    const path = new URL(req.url()).pathname;
    if (!path.startsWith(root + "/")) return;
    if (req.method() !== "GET") writes.push(req.method());
    else reads.push(path);
  });
  return { reads, writes };
}

async function expectMemberCards(
  panel: Locator,
  role: "BOTH" | "USERS" | "TEAMS",
) {
  const names = {
    BOTH: ["团队", "用户", "管理员"],
    USERS: ["用户", "管理员"],
    TEAMS: ["团队"],
  }[role];
  const buttons = panel
    .getByRole("navigation", { name: "成员分类" })
    .getByRole("button");
  await expect(buttons).toHaveCount(names.length);
  for (const [index, name] of names.entries())
    await expect(buttons.nth(index)).toHaveAccessibleName(name);
}

for (const width of [390, 1280])
  for (const role of ["BOTH", "USERS", "TEAMS", "NEITHER"] as const) {
    test(width + " " + role + " 设置入口与成员独立资格", async ({ page }) => {
      await page.setViewportSize({ width, height: 820 });
      await login(page, fixture(role));
      const { reads, writes } = watch(page);
      const panel = await account(page, "设置");
      const entry = panel.getByRole("button", {
        name: "成员与团队",
        exact: true,
      });
      if (width === 390)
        await panel.getByRole("button", { name: "打开导航" }).click();
      if (role === "NEITHER") {
        await expect(entry).toHaveCount(0);
        await page.keyboard.press("Escape");
        await page.evaluate(() => {
          location.hash = "members";
        });
        await expect(page.getByText("无权访问此分区")).toBeVisible();
        await expect(
          panel.getByRole("navigation", { name: "成员分类" }),
        ).toHaveCount(0);
        expect(reads).toEqual([]);
      } else {
        await entry.click();
        await expectMemberCards(panel, role);
        await expect(
          panel.getByRole("heading", { name: "成员与团队", exact: true }),
        ).toHaveCount(1);
        await panel
          .getByRole("navigation", { name: "成员分类" })
          .getByRole("button", { name: role === "TEAMS" ? "团队" : "用户" })
          .click();
        if (role === "TEAMS") {
          await expect(
            panel.getByRole("heading", { name: "组织", exact: true }),
          ).toBeVisible();
          await expect(
            panel
              .getByRole("navigation", { name: "团队树" })
              .getByRole("button")
              .first(),
          ).toBeVisible();
          expect(reads.every((p) => !p.endsWith("/users"))).toBe(true);
        } else {
          await expect(
            panel.getByRole("heading", { name: "用户", exact: true }),
          ).toBeVisible();
          const search = panel.getByRole("searchbox", {
            name: "搜索姓名或用户名",
          });
          const target = fixture("SUBJECT");
          const response = page.waitForResponse((r) => {
            const u = new URL(r.url());
            return (
              u.pathname === root + "/users" &&
              u.searchParams.get("q") === target
            );
          });
          await search.fill(target);
          const result = await response;
          expect(result.status()).toBe(200);
          const data = (await result.json()) as { items: MemberRow[] };
          const hit = data.items.find((x) => x.user.name === target);
          if (!hit) throw Error("独立可见的用户夹具缺失");
          if (role === "USERS") expect(hit).not.toHaveProperty("teams");
          const button = panel
            .getByRole("table", { name: "用户列表" })
            .getByRole("row")
            .filter({
              has: page.getByRole("cell", { name: target, exact: true }),
            })
            .getByRole("button");
          const detail = page.waitForResponse(
            (r) => new URL(r.url()).pathname === root + "/users/" + hit.user.id,
          );
          await button.click();
          expect((await detail).status()).toBe(200);
          const dialog = page.getByRole("dialog", { name: "成员详情" });
          await expect(
            dialog.getByText("@" + target, { exact: true }),
          ).toBeVisible();
          await expect(
            dialog.getByRole("button", { name: /管理|编辑|分配|同步|关注/ }),
          ).toHaveCount(0);
          await page.keyboard.press("Escape");
          await expect(dialog).toHaveCount(0);
          await expect(search).toHaveValue(target);
          await expect(button).toBeVisible();
        }
      }
      expect(writes).toEqual([]);
    });
  }

async function read<T>(page: Page, path: string) {
  const r = await page.request.get(APP_ORIGIN + root + path, {
    maxRedirects: 0,
  });
  expect(r.status()).toBe(200);
  expect(r.headers()["cache-control"]).toContain("no-store");
  return (await r.json()) as T;
}
async function all<T>(page: Page, path: string, id: (v: T) => string) {
  const ids = new Set<string>(),
    pages = new Set<string>();
  let next: string | undefined;
  do {
    const query = new URLSearchParams({ limit: "100" });
    if (next) query.set("after", next);
    const response: { state?: string; items: T[]; next?: string } = await read(
      page,
      path + (path.includes("?") ? "&" : "?") + query,
    );
    if (response.state !== undefined) expect(response.state).toBe("ready");
    for (const row of response.items) {
      const key = id(row);
      expect(ids.has(key)).toBe(false);
      ids.add(key);
    }
    next = response.next;
    if (next) {
      expect(pages.has(next)).toBe(false);
      pages.add(next);
    }
  } while (next);
  return ids;
}
function uuidList(name: string) {
  const values = process.env["CTX_E2E_047_" + name]?.split(",");
  if (
    !values?.length ||
    values.some((x) => !/^[a-f0-9]{8}(-[a-f0-9]{4}){3}-[a-f0-9]{12}$/.test(x))
  )
    throw Error("需要独立核实的 UUID 夹具 " + name);
  return values;
}
test("两条完整路径、跨页名单、同域组资产与仅团队权摘要", async ({ page }) => {
  test.setTimeout(180000);
  const paths = [uuidList("PATH_A"), uuidList("PATH_B")];
  const id = paths[0].at(-1)!;
  expect(paths[1].at(-1)).toBe(id);
  expect(paths[1]).not.toEqual(paths[0]);
  for (const role of ["BOTH", "TEAMS"]) {
    const isolated = await page
      .context()
      .browser()!
      .newPage({ baseURL: APP_ORIGIN });
    try {
      await login(isolated, fixture(role));
      for (const path of paths) {
        const joined = path.join(",");
        const route = "/teams/" + id;
        const detail = await read<{ node: MemberTeamNode }>(
          isolated,
          route + "?path=" + joined,
        );
        expect(detail.node.path).toEqual(path);
        expect(detail.node.teamType).toBe("Group");
        if (role === "TEAMS") {
          expect(detail).not.toHaveProperty("userCount");
          expect(detail.node).not.toHaveProperty("userCount");
        }
        const members = route + "/users?path=" + joined;
        if (role === "TEAMS") {
          const denied = await isolated.request.get(
            APP_ORIGIN + root + members,
            { maxRedirects: 0 },
          );
          expect(denied.status()).toBe(403);
          expect(await denied.json()).not.toHaveProperty("items");
        } else {
          expect(
            await all<MemberRow>(isolated, members, (r) => r.user.id),
          ).toEqual(new Set(uuidList("USER_IDS")));
        }
        const assets = await all<MemberTeamAsset>(
          isolated,
          route + "/assets?path=" + joined,
          (r) => {
            expect(r.entityType).not.toBe("tableColumn");
            return r.id;
          },
        );
        expect(assets).toEqual(new Set(uuidList(role + "_ASSETS")));
        const assetId = Array.from(assets)[0];
        const summary = await read<MemberTeamAssetSummary>(
          isolated,
          route + "/assets/" + assetId + "?path=" + joined,
        );
        expect(summary.asset.id).toBe(assetId);
        if (role === "TEAMS") expect(summary).not.toHaveProperty("users");
      }
    } finally {
      await isolated.context().close();
    }
  }
});

for (const [role, casePath] of [
  ["BOTH", "PATH_A"],
  ["TEAMS", "PATH_A"],
  ["TEAMS", "EMPTY_PATH"],
]) {
  test(
    role + " " + casePath + " 团队树的完整路径、可访问名称及名单隔离",
    async ({ page }) => {
      await page.setViewportSize({ width: 1280, height: 820 });
      await login(page, fixture(role));
      const { reads, writes } = watch(page);
      const panel = await account(page, "设置");
      await panel
        .getByRole("button", { name: "成员与团队", exact: true })
        .click();
      await panel
        .getByRole("navigation", { name: "成员分类" })
        .getByRole("button", { name: "团队" })
        .click();
      const tree = panel.getByRole("navigation", { name: "团队树" });
      const path = uuidList(casePath);
      const target = fixture("SUBJECT");
      for (const [index, id] of path.entries()) {
        const prefix = path.slice(0, index + 1);
        const { node } = await read<{ node: MemberTeamNode }>(
          page,
          "/teams/" + id + "?path=" + prefix.join(","),
        );
        expect(node.path).toEqual(prefix);
        const name = node.team.displayName || node.team.name;
        if (index + 1 < path.length) {
          const expand = tree.getByRole("button", {
            name: "展开" + name,
            exact: true,
          });
          await expand.click();
          await expect(
            tree.getByRole("button", { name: "收起" + name, exact: true }),
          ).toHaveAttribute("aria-expanded", "true");
        } else {
          const selected = tree.getByRole("button", { name, exact: true });
          const detail = page.waitForResponse(
            (r) => new URL(r.url()).pathname === root + "/teams/" + id,
          );
          await selected.click();
          const response = await detail;
          expect(response.status()).toBe(200);
          const body = await response.json();
          expect(body.node.path).toEqual(path);
          for (const prop of ["users", "memberCount"])
            expect(body).not.toHaveProperty(prop);
          if (role === "TEAMS") expect(body).not.toHaveProperty("userCount");
          await expect(tree).toHaveCount(0);
          await expect(
            panel.getByRole("heading", { name, exact: true }),
          ).toBeVisible();
        }
      }
      await expect(
        panel.getByText("组 · Group", { exact: true }),
      ).toBeVisible();
      const hidden = fixture("HIDDEN_SUBJECT");
      await expect(panel.getByText(hidden, { exact: true })).toHaveCount(0);
      for (const kind of ["link", "button"] as const)
        await expect(
          panel.getByRole(kind, { name: new RegExp(hidden) }),
        ).toHaveCount(0);
      const forbidden = await page.request.get(
        APP_ORIGIN + root + "/users/" + uuidList("HIDDEN_ID")[0],
        { maxRedirects: 0 },
      );
      expect([403, 404]).toContain(forbidden.status());
      expect(await forbidden.json()).not.toHaveProperty("user");
      if (role === "TEAMS") {
        await expect(
          panel.getByText("暂无可见成员", { exact: true }),
        ).toHaveCount(0);
        await expect(
          panel.getByRole("tab", { name: "用户", exact: true }),
        ).toHaveCount(0);
        await expect(panel.getByText(target, { exact: true })).toHaveCount(0);
        await expect(
          panel.getByRole("link", { name: new RegExp(target) }),
        ).toHaveCount(0);
        await expect(
          panel.getByRole("button", { name: new RegExp(target) }),
        ).toHaveCount(0);
        expect(reads.some((p) => p.includes("/users"))).toBe(false);
      } else {
        const person = panel.getByRole("button", { name: new RegExp(target) });
        const request = page.waitForResponse(
          (r) =>
            new URL(r.url()).pathname ===
            root + "/users/" + uuidList("SUBJECT_ID")[0],
        );
        await person.click();
        expect((await request).status()).toBe(200);
        await expect(
          panel.getByRole("dialog", { name: "成员详情" }),
        ).toBeVisible();
        await page.keyboard.press("Escape");
        await expect(person).toBeFocused();
      }
      expect(writes).toEqual([]);
    },
  );
}

async function direct(page: Page, section: "members" | "personas" = "members") {
  await page.evaluate((hash) => {
    location.hash = hash;
  }, section);
  const panel = page.getByRole("dialog", { name: "设置", exact: true });
  await expect(panel).toBeVisible();
  return panel;
}

async function shell(page: Page) {
  const res = await page.request.get(APP_ORIGIN + "/bff/v1/shell/session", {
    maxRedirects: 0,
  });
  expect(res.status()).toBe(200);
  const { user, currentDomain, currentPersona, isAdmin } = await res.json();
  return {
    tenant: user.tenant_id,
    actor: user.user_id,
    currentDomain,
    currentPersona,
    isAdmin,
  };
}

for (const width of [390, 1280])
  for (const role of ["BOTH", "USERS", "TEAMS", "NEITHER"] as const) {
    test(width + " " + role + " 直达无来源与键盘关闭", async ({ page }) => {
      await page.setViewportSize({ width, height: 820 });
      await login(page, fixture(role));
      const { reads, writes } = watch(page);
      const panel = await direct(page);
      if (role === "NEITHER") {
        await expect(panel.getByText("无权访问此分区")).toBeVisible();
        await expect(
          panel.getByRole("navigation", { name: "成员分类" }),
        ).toHaveCount(0);
        expect(reads).toEqual([]);
      } else {
        const first = role === "TEAMS" ? "团队" : "用户";
        await expectMemberCards(panel, role);
        await panel
          .getByRole("navigation", { name: "成员分类" })
          .getByRole("button", { name: first })
          .click();
        await expect(panel.getByRole("tab")).toHaveCount(0);
        if (role === "TEAMS")
          await expect(
            panel.getByRole("navigation", { name: "团队树" }),
          ).toBeVisible();
        else await expect(panel.getByRole("searchbox")).toBeVisible();
        expect(
          await panel.evaluate((el) => el.scrollWidth <= el.clientWidth),
        ).toBe(true);
        await page.keyboard.press("Escape");
        await expect(
          panel.getByRole("navigation", { name: "成员分类" }),
        ).toBeVisible();
      }
      await page.keyboard.press("Escape");
      await expect(panel).toHaveCount(0);
      expect(writes).toEqual([]);
    });
  }

test("重登后不恢复旧主体的成员与搜索", async ({ page }) => {
  await login(page, fixture("BOTH"));
  const first = await shell(page);
  const panel = await direct(page);
  const target = fixture("SUBJECT");
  await panel
    .getByRole("navigation", { name: "成员分类" })
    .getByRole("button", { name: "用户" })
    .click();
  await panel.getByRole("searchbox").fill(target);
  await expect(panel.getByText(target, { exact: true }).first()).toBeVisible();
  await panel.getByRole("button", { name: "关闭", exact: true }).click();
  await logout(page);
  await login(page, fixture("NEITHER"));
  expect((await shell(page)).actor).not.toBe(first.actor);
  const { reads } = watch(page);
  await direct(page);
  await expect(panel.getByText("无权访问此分区")).toBeVisible();
  await expect(panel.getByText(target, { exact: true })).toHaveCount(0);
  expect(reads).toEqual([]);
});

for (const role of ["SHELL_ADMIN", "OM_ADMIN"]) {
  test(role + " 独立管理资格与只读成员入口", async ({ page }) => {
    await login(page, fixture(role));
    expect((await shell(page)).isAdmin).toBe(role === "SHELL_ADMIN");
    const panel = await account(page, "设置");
    await expect(
      panel.getByRole("button", { name: "Persona 管理", exact: true }),
    ).toHaveCount(role === "OM_ADMIN" ? 1 : 0);
    const { reads, writes } = watch(page);
    if (role === "SHELL_ADMIN") {
      await expect(
        panel.getByRole("button", { name: "成员与团队", exact: true }),
      ).toHaveCount(0);
      await page.keyboard.press("Escape");
      await direct(page);
      await expect(panel.getByText("无权访问此分区")).toBeVisible();
      expect(reads).toEqual([]);
    } else {
      await panel
        .getByRole("button", { name: "成员与团队", exact: true })
        .click();
      await panel
        .getByRole("navigation", { name: "成员分类" })
        .getByRole("button", { name: "用户" })
        .click();
      await expect(
        panel.getByRole("heading", { name: "用户", exact: true }),
      ).toBeVisible();
      await expect(
        panel.getByRole("button", {
          name: /编辑成员|新增用户|同步用户|创建团队/,
        }),
      ).toHaveCount(0);
    }
    expect(writes).toEqual([]);
  });
}

async function openPath(page: Page, path: string[]) {
  const panel = await direct(page);
  await panel
    .getByRole("navigation", { name: "成员分类" })
    .getByRole("button", { name: "团队" })
    .click();
  const tree = panel.getByRole("navigation", { name: "团队树" });
  for (const [i, id] of path.entries()) {
    const prefix = path.slice(0, i + 1);
    const { node } = await read<{ node: MemberTeamNode }>(
      page,
      "/teams/" + id + "?path=" + prefix.join(","),
    );
    expect(node.path).toEqual(prefix);
    const label = node.team.displayName || node.team.name;
    const last = i === path.length - 1;
    const button = tree.getByRole("button", {
      name: last ? label : "展开" + label,
      exact: true,
    });
    await button.click();
    if (last)
      await expect(
        panel.getByRole("heading", { name: label, exact: true }),
      ).toBeVisible();
  }
  await expect(tree).toHaveCount(0);
  return panel;
}

test("046 直接成员与两条 047 入口共用详情，移除后仍继承，撤权后拒读", async ({
  page,
}) => {
  const windowMs = Number(process.env.CTX_E2E_047_CHANGE_MS);
  if (!Number.isSafeInteger(windowMs) || windowMs <= 0)
    throw Error("缺少批准的联验窗口");
  test.setTimeout(windowMs);
  await login(page, fixture("CHANGE_ADMIN"));
  const { writes } = watch(page);
  const id = uuidList("SUBJECT_ID")[0];
  const path = "/users/" + id;
  const persona = uuidList("OVERLAP")[0];
  const panel = await direct(page, "personas");
  await panel.locator('button[data-id="' + persona + '"]').click();
  const target = fixture("SUBJECT");
  async function open() {
    const button = panel.getByRole("button", { name: new RegExp(target) });
    const response = page.waitForResponse(
      (r) => new URL(r.url()).pathname === root + path,
    );
    await button.click();
    const res = await response;
    expect(res.status()).toBe(200);
    const body = (await res.json()) as MemberDetail;
    expect(body.user.id).toBe(id);
    const dialog = panel.getByRole("dialog", { name: "成员详情" });
    for (const name of ["直接分配", "团队继承"])
      await expect(dialog.getByText(name, { exact: true })).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(dialog).toHaveCount(0);
    await expect(button).toBeFocused();
    return body;
  }
  async function inDirectList() {
    const response = await page.request.get(
      APP_ORIGIN + "/bff/v1/personas/" + persona,
      { maxRedirects: 0 },
    );
    expect(response.status()).toBe(200);
    const detail =
      (await response.json()) as components["schemas"]["ManagedPersonaDetail"];
    expect(detail.id).toBe(persona);
    if (detail.directMembers === null || detail.directCount === null)
      throw Error("直接名单无法核实");
    expect(detail.directMembers).toHaveLength(detail.directCount);
    return detail.directMembers.some((member) => member.id === id);
  }
  expect(await inDirectList()).toBe(true);
  const before = await open();
  function overlap(detail: MemberDetail) {
    if (detail.personas.state !== "ready") throw Error("无法核实 Persona");
    const value = detail.personas.value;
    const inherited = value.inherited.find((x) => x.persona.id === persona);
    expect(inherited?.sources.map((s) => s.id)).toContain(
      uuidList("PATH_A").at(-1),
    );
    return value.direct.some((x) => x.id === persona);
  }
  expect(overlap(before)).toBe(true);
  await panel.getByRole("button", { name: "关闭", exact: true }).click();
  await direct(page);
  await panel
    .getByRole("navigation", { name: "成员分类" })
    .getByRole("button", { name: "用户" })
    .click();
  await panel.getByRole("searchbox").fill(target);
  expect(await open()).toEqual(before);
  await panel.getByRole("button", { name: "关闭", exact: true }).click();
  await openPath(page, uuidList("PATH_A"));
  expect(await open()).toEqual(before);
  console.info("047 夹具窗口一，独立授权人员仅移除重叠 Persona 的直接关系");
  await expect
    .poll(async () => overlap(await read<MemberDetail>(page, path)), {
      timeout: windowMs,
      intervals: [2000],
    })
    .toBe(false);
  expect(overlap(await open())).toBe(false);
  expect(await inDirectList()).toBe(false);
  console.info("047 夹具窗口二，独立授权人员撤销查看用户资格及 OM 管理授权");
  await expect
    .poll(
      async () => {
        const res = await page.request.get(APP_ORIGIN + root + path, {
          maxRedirects: 0,
        });
        expect([200, 403]).toContain(res.status());
        if (res.status() === 403)
          expect(await res.json()).not.toHaveProperty("user");
        return res.status();
      },
      { timeout: windowMs, intervals: [2000] },
    )
    .toBe(403);
  await page.reload();
  await expect(panel).toBeVisible();
  await expect(
    panel
      .getByRole("navigation", { name: "成员分类" })
      .getByRole("button", { name: "用户" }),
  ).toHaveCount(0);
  await panel
    .getByRole("navigation", { name: "成员分类" })
    .getByRole("button", { name: "团队" })
    .click();
  await expect(
    panel.getByRole("heading", { name: "组织", exact: true }),
  ).toBeVisible();
  await expect(panel.getByText(target, { exact: true })).toHaveCount(0);
  expect(writes).toEqual([]);
});

for (const role of ["ONE_PARENT", "NO_PARENT"]) {
  test(
    role + " 不提升不可见父路径下的组，不泄露用户或失效路径",
    async ({ page }) => {
      await login(page, fixture(role));
      const a = uuidList("PATH_A"),
        b = uuidList("PATH_B");
      const id = a.at(-1)!;
      expect(b.at(-1)).toBe(id);
      const panel =
        role === "ONE_PARENT" ? await openPath(page, a) : await direct(page);
      if (role === "NO_PARENT")
        await panel
          .getByRole("navigation", { name: "成员分类" })
          .getByRole("button", { name: "团队" })
          .click();
      const tree = panel.getByRole("navigation", { name: "团队树" });
      const roots = await all<MemberTeamNode>(page, "/teams", (n) => n.team.id);
      expect(roots.has(id)).toBe(false);
      for (const path of role === "ONE_PARENT" ? [b] : [a, b]) {
        const blocked = await page.request.get(
          APP_ORIGIN + root + "/teams/" + id + "?path=" + path.join(","),
          { maxRedirects: 0 },
        );
        expect(blocked.status()).toBe(404);
        expect(await blocked.json()).not.toHaveProperty("node");
      }
      if (role === "ONE_PARENT") {
        await panel
          .getByRole("navigation", { name: "成员路径" })
          .getByRole("button", { name: "组织", exact: true })
          .click();
        await expect(tree).toBeVisible();
      }
      const label = fixture("GROUP_LABEL");
      await expect(
        tree.getByRole("button", { name: label, exact: true }),
      ).toHaveCount(role === "ONE_PARENT" ? 1 : 0);
      const hidden = fixture("HIDDEN_SUBJECT");
      await expect(panel.getByText(hidden, { exact: true })).toHaveCount(0);
      for (const kind of ["link", "button"] as const)
        await expect(
          panel.getByRole(kind, { name: new RegExp(hidden) }),
        ).toHaveCount(0);
    },
  );
}

test("部门名单跨组去重、收起及多父路径选择", async ({ page }) => {
  await login(page, fixture("BOTH"));
  const dept = uuidList("DEPARTMENT_PATH");
  const panel = await openPath(page, dept);
  const expected = new Set(uuidList("DEPARTMENT_USERS"));
  expect(
    await all<MemberRow>(
      page,
      "/teams/" + dept.at(-1) + "/users?path=" + dept.join(","),
      (row) => row.user.id,
    ),
  ).toEqual(expected);
  await expect(
    panel.getByRole("button", { name: new RegExp(fixture("SUBJECT")) }),
  ).toHaveCount(1);
  await panel.getByRole("button", { name: "关闭", exact: true }).click();
  await direct(page);
  await panel
    .getByRole("navigation", { name: "成员分类" })
    .getByRole("button", { name: "团队" })
    .click();
  const tree = panel.getByRole("navigation", { name: "团队树" });
  const [a, b] = [uuidList("PATH_A"), uuidList("PATH_B")];
  expect(a.slice(-2)).toEqual(b.slice(-2));
  expect(a[0]).not.toBe(b[0]);
  expect(a.length).toBeGreaterThanOrEqual(3);
  async function expand(path: string[]) {
    for (const [index, id] of path.entries()) {
      const prefix = path.slice(0, index + 1);
      const { node } = await read<{ node: MemberTeamNode }>(
        page,
        "/teams/" + id + "?path=" + prefix.join(","),
      );
      const label = node.team.displayName || node.team.name;
      const branch = tree.locator('tr[data-path="' + prefix.join(",") + '"]');
      const button = branch.getByRole("button", { name: label, exact: true });
      if (index === path.length - 1) {
        const pending = page.waitForResponse(
          (r) => new URL(r.url()).pathname === root + "/teams/" + id,
        );
        await button.click();
        const result = await pending;
        expect(result.status()).toBe(200);
        expect((await result.json()).node.path).toEqual(path);
        await expect(
          panel.getByRole("heading", { name: label, exact: true }),
        ).toBeVisible();
        await expect(tree).toHaveCount(0);
        await panel
          .getByRole("navigation", { name: "成员路径" })
          .getByRole("button", { name: "组织", exact: true })
          .click();
        await expect(button).toBeFocused();
      } else {
        await branch
          .getByRole("button", { name: "展开" + label, exact: true })
          .click();
      }
    }
  }
  await expand(a);
  await expand(b);
  const shared = tree.getByRole("button", {
    name: fixture("GROUP_LABEL"),
    exact: true,
  });
  await expect(shared).toHaveCount(2);
  const { node } = await read<{ node: MemberTeamNode }>(
    page,
    "/teams/" + a[0] + "?path=" + a[0],
  );
  await tree
    .getByRole("button", {
      name: "收起" + (node.team.displayName || node.team.name),
      exact: true,
    })
    .click();
  await expect(shared).toHaveCount(1);
  await expect(shared).toBeVisible();
});

async function tables(page: Page, tab: "owned" | "following") {
  let priorPrefix: string | undefined;
  const keys = new Set<string>();
  for (let index = 1; index <= 400; index++) {
    const r = await page.request.post(APP_ORIGIN + "/bff/v1/my-data/search", {
      maxRedirects: 0,
      headers: { Origin: APP_ORIGIN },
      data: { tab, page: index, type: "table", priorPrefix },
    });
    expect(r.status()).toBe(200);
    const result = (await r.json()) as components["schemas"]["MyDataPage"];
    expect(result.issues).toEqual([]);
    for (const row of result.items) {
      expect(row.asset.entityType).toBe("table");
      expect(keys.has(row.asset.id)).toBe(false);
      keys.add(row.asset.id);
    }
    if (result.pageState === "end") {
      expect(result.overflow).toBe(false);
      return keys;
    }
    expect(result.pageState).toBe("next");
    expect(result.prefix).toBeTruthy();
    priorPrefix = result.prefix;
  }
  throw Error("超出可对账窗口");
}

for (const role of ["BOTH", "OM_ADMIN", "TEAMS"]) {
  test(
    role + " 只读组资产摘要、前后关系与同域 048 表对账",
    async ({ page }) => {
      await login(page, fixture(role));
      const scope = await shell(page);
      const path = uuidList("PATH_A");
      const group = path.at(-1)!;
      const route = "/teams/" + group;
      const query = "?path=" + path.join(",");
      const { writes } = watch(page);
      async function snapshot() {
        const team = await read(page, route + query);
        const assets = await all<MemberTeamAsset>(
          page,
          route + "/assets" + query,
          (x) => x.entityType + "/" + x.id,
        );
        if (role === "TEAMS") return { team, assets };
        const users = await all<MemberRow>(
          page,
          route + "/users" + query,
          (row) => row.user.id,
        );
        const person = await read<MemberDetail>(
          page,
          "/users/" + uuidList("SUBJECT_ID")[0],
        );
        expect(person.roles.state).toBe("ready");
        expect(person.personas.state).toBe("ready");
        const owned = await tables(page, "owned");
        const following = await tables(page, "following");
        const teamTables = [...assets]
          .filter((k) => k.startsWith("table/"))
          .map((k) => k.slice(6));
        expect(teamTables.length).toBeGreaterThan(0);
        expect(new Set(teamTables)).toEqual(
          new Set(uuidList(role + "_GROUP_TABLES")),
        );
        for (const id of teamTables) expect(owned.has(id)).toBe(true);
        expect(owned).toEqual(
          new Set([...teamTables, ...uuidList(role + "_OTHER_TABLES")]),
        );
        return { team, assets, users, person, owned, following };
      }
      const before = await snapshot();
      const { items } = await read<{ items: MemberTeamAsset[] }>(
        page,
        route + "/assets" + query,
      );
      const first = items[0];
      const summaryPath = route + "/assets/" + first.id;
      const initial = await read<MemberTeamAssetSummary>(
        page,
        summaryPath + query,
      );
      expect(initial.asset).toEqual(first);
      if (initial.teams.state !== "ready") throw Error("无法核实组归属");
      expect(initial.teams.value.map((t) => t.id)).toContain(group);
      const panel = await openPath(page, path);
      await panel.getByRole("tab", { name: "资产" }).click();
      await panel
        .getByRole("button")
        .filter({ hasText: first.fqn + " · " + first.entityType })
        .first()
        .click();
      const summary = panel.getByLabel("资产摘要");
      await expect(summary.getByText("负责团队")).toBeVisible();
      if (role === "TEAMS") {
        expect(initial).not.toHaveProperty("users");
        await expect(summary.getByText("个人负责人")).toHaveCount(0);
        await expect(
          summary.getByText(fixture("SUBJECT"), { exact: true }),
        ).toHaveCount(0);
      }
      await expect(
        panel.getByRole("button", {
          name: /编辑|分配|同步|关注|删除|添加|修改/,
        }),
      ).toHaveCount(0);
      await summary.getByRole("button", { name: "关闭摘要" }).click();
      expect(await read(page, summaryPath + query)).toEqual(initial);
      expect(await snapshot()).toEqual(before);
      expect(await shell(page)).toEqual(scope);
      expect(writes).toEqual([]);
    },
  );
}

for (const role of ["TEAM_CYCLE", "STALLED_CURSOR"]) {
  test(role + " 授权树异常停止并提示失败，不能伪空", async ({ page }) => {
    await login(page, fixture(role));
    const { reads, writes } = watch(page);
    const panel = await direct(page);
    await panel
      .getByRole("navigation", { name: "成员分类" })
      .getByRole("button", { name: "用户" })
      .click();
    await expect(
      panel.getByRole("button", { name: "返回成员分类" }),
    ).toBeVisible();
    const response = page.waitForResponse(
      (r) => new URL(r.url()).pathname === root + "/teams",
    );
    await panel.getByRole("button", { name: "返回成员分类" }).click();
    await panel
      .getByRole("navigation", { name: "成员分类" })
      .getByRole("button", { name: "团队" })
      .click();
    const result = await response;
    expect(result.status()).toBe(502);
    expect(await result.json()).not.toHaveProperty("items");
    const tree = panel.getByRole("navigation", { name: "团队树" });
    await expect(tree.getByRole("alert")).toContainText("加载失败");
    await expect(tree.getByRole("button", { name: "重试" })).toBeVisible();
    await expect(tree.getByText("暂无可见团队")).toHaveCount(0);
    expect(reads.filter((path) => path === root + "/teams")).toHaveLength(1);
    expect(writes).toEqual([]);
  });
}
