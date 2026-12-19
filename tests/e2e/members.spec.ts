// 仅在已授权的 047 隔离窗口运行。未预约不读取账号，不计入验收。
import { expect, test, type Page } from "@playwright/test";
import { login, APP_ORIGIN } from "./helpers/login";
import { account } from "./helpers/settings";
import type {
  MemberRow,
  MemberTeamNode,
  MemberTeamAsset,
  MemberTeamAssetSummary,
} from "../../packages/ts-api/src/index";
test.skip(process.env.CTX_E2E_047 !== "1", "047 隔离联验待预约");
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

for (const width of [390, 1280])
  for (const role of ["BOTH", "USERS", "TEAMS", "NEITHER"]) {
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
        expect(reads).toEqual([]);
      } else {
        await entry.click();
        const users = panel.getByRole("tab", { name: "用户" });
        const teams = panel.getByRole("tab", { name: "团队" });
        await expect(
          panel.getByRole("heading", { name: "成员与团队", exact: true }),
        ).toHaveCount(1);
        if (role === "TEAMS") {
          await expect(users).toHaveCount(0);
          await expect(teams).toHaveAttribute("aria-selected", "true");
          await expect(
            panel
              .getByRole("navigation", { name: "团队树" })
              .getByRole("button")
              .first(),
          ).toBeVisible();
          expect(reads.every((p) => !p.endsWith("/users"))).toBe(true);
        } else {
          await expect(users).toHaveAttribute("aria-selected", "true");
          await expect(teams).toHaveCount(role === "USERS" ? 0 : 1);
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
          const button = panel.getByText(target, { exact: true }).first();
          const detail = page.waitForResponse(
            (r) => new URL(r.url()).pathname === root + "/users/" + hit.user.id,
          );
          await button.click();
          expect((await detail).status()).toBe(200);
          const dialog = page.getByRole("dialog", { name: "成员详情" });
          await expect(dialog.getByText(target, { exact: true })).toBeVisible();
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
        expect(detail).not.toHaveProperty("userCount");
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
      const tab = panel.getByRole("tab", { name: "团队" });
      await tab.click();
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
          for (const prop of ["users", "userCount", "memberCount"])
            expect(body).not.toHaveProperty(prop);
          await expect(selected).toHaveAttribute("aria-current", "true");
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
          panel.getByRole("heading", { name: "成员", exact: true }),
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
