import { URL } from "node:url";
import console from "node:console";
import { chromium, expect } from "@playwright/test";
import { shellSession } from "../../apps/web/src/__tests__/shell-fixtures.ts";
import {
  directory,
  root,
  response,
} from "../../specs/047-members/ui-fixtures/data.mjs";

const origin = "https://members-cross.invalid";
const browser = await chromium.launch();
try {
  for (const width of [390, 1280]) {
    const context = await browser.newContext({
      offline: true,
      serviceWorkers: "block",
      viewport: { width, height: 820 },
    });
    const data = directory();
    const group = data[root + "/teams"].items[0].team;
    const member = data[root + "/users"].items.find((row) => row.isAdmin).user;
    const persona = {
      type: "persona",
      id: "00000000-0000-4000-8000-000000000046",
      name: "offline-046",
      systemDefault: false,
      nameCollision: false,
      directCount: 1,
    };
    const session = shellSession({
      isAdmin: true,
      loginInstance: "a".repeat(64),
    });
    data["/bff/v1/shell/session"] = session;
    data["/bff/v1/me"] = session.user;
    data["/bff/v1/settings/access"].personas = "visible";
    data["/bff/v1/settings/profile"] = {
      core: {
        status: "ready",
        preferredName: "离线核对",
        canEditDescription: false,
      },
      affiliations: { status: "ready", teams: [group], domains: [] },
      personalDefault: { status: "ready", persona: null },
    };
    data["/bff/v1/personas"] = {
      items: [persona],
      canCreate: false,
      canCreateWithMembers: false,
    };
    data["/bff/v1/personas/" + persona.id] = {
      ...persona,
      directMembers: [member],
      canEdit: false,
      canManageMembers: false,
    };
    data[root + "/users/" + member.id].personas.value.direct = [
      {
        type: "persona",
        name: persona.name,
        id: persona.id,
        disambiguate: false,
      },
    ];
    const blocked = [];
    await context.route("**/*", (route) => {
      const request = route.request(),
        url = new URL(request.url()),
        path = url.pathname;
      if (url.origin !== origin || request.method() !== "GET") {
        blocked.push(path);
        return route.abort();
      }
      if (path === "/home")
        return route.fulfill({ path: "apps/web/dist/index.html" });
      if (/^\/static\/[\w.-]+\.(css|js)$/.test(path))
        return route.fulfill({ path: "apps/web/dist" + path });
      return Object.hasOwn(data, path)
        ? route.fulfill({ json: response(data, url) })
        : route.fulfill({ status: 404, json: { code: "test.unmatched" } });
    });
    const page = await context.newPage();
    page.setDefaultTimeout(5000);
    const panel = page.getByRole("dialog", { name: "设置", exact: true });
    const button = (name) => panel.getByRole("button", { name });
    const esc = () => page.keyboard.press("Escape");
    for (const source of ["profile", "personas", "members"]) {
      await page.goto(origin + "/home?from=" + source + "#" + source);
      if (source === "profile") {
        await button(group.name).click();
        await expect(
          panel.getByRole("table", { name: "团队用户" }),
        ).toBeVisible();
        await expect(
          panel.getByRole("navigation", { name: "团队树" }),
        ).toHaveCount(0);
        await expect(
          panel.getByRole("heading", { name: group.name, exact: true }),
        ).toBeVisible();
        await expect(
          panel
            .getByRole("navigation", { name: "成员路径" })
            .locator('[aria-current="page"]'),
        ).toHaveText(group.name);
      }
      if (source === "personas") await button(/offline-046/).click();
      if (source === "members") {
        await button("管理员").click();
        await expect(
          panel.getByRole("table", { name: "管理员列表" }),
        ).not.toContainText("林澄");
      }
      const entry = button(/offline-047/);
      if (source === "profile") {
        const name = panel
          .getByRole("table", { name: "团队用户" })
          .getByText(member.name, { exact: true });
        await expect(name).toBeVisible();
        // 在点击或自动横向滚动之前核对姓名首尾及所有裁剪边界。
        const visible = await name.evaluate((el) => {
          const range = el.ownerDocument.createRange();
          range.selectNodeContents(el);
          const rects = Array.from(range.getClientRects());
          for (let parent = el; parent; parent = parent.parentElement) {
            const style = el.ownerDocument.defaultView.getComputedStyle(parent);
            if (style.overflowX === "visible") continue;
            const box = parent.getBoundingClientRect();
            const left = box.left + parent.clientLeft;
            if (
              rects.some(
                (r) =>
                  r.left < left - 1 || r.right > left + parent.clientWidth + 1,
              )
            )
              return false;
          }
          return (
            rects.length > 0 &&
            rects.every(
              (r) =>
                r.left >= 0 &&
                r.right <= el.ownerDocument.documentElement.clientWidth,
            )
          );
        });
        expect(visible, "团队用户姓名被遮挡或截断").toBe(true);
        if (width === 1280) {
          const rows = await panel
            .locator(
              'article[aria-label="团队信息"] > dl > div:not(.members-description)',
            )
            .evaluateAll((cards) => {
              const counts = new Map();
              for (const card of cards) {
                const top = Math.round(card.getBoundingClientRect().top);
                counts.set(top, (counts.get(top) ?? 0) + 1);
              }
              return [...counts.values()];
            });
          expect(rows).toEqual([4, 4]);
          console.log(width, "概览卡行布局", rows);
        } else {
          const table = panel.getByRole("table", { name: "团队用户" });
          await expect(table.getByRole("columnheader")).toHaveText([
            "名称",
            "电子邮箱",
            "角色",
          ]);
          await expect(table.getByRole("cell").last()).toContainText(
            "数据审核",
          );
          const edges = await table.evaluate((el) => {
            const scroller = el.closest('[role="tabpanel"]');
            const initial = scroller.scrollLeft;
            const bounds = scroller.getBoundingClientRect();
            const left = bounds.left + scroller.clientLeft;
            const right = left + scroller.clientWidth;
            const fits = (side) =>
              Array.from(el.rows).every((row) => {
                const cell =
                  side === "first"
                    ? row.cells[0]
                    : row.cells[row.cells.length - 1];
                const box = cell.getBoundingClientRect();
                return (
                  box.left >= Math.max(left, 0) - 1 &&
                  box.right <=
                    Math.min(
                      right,
                      el.ownerDocument.documentElement.clientWidth,
                    ) +
                      1 &&
                  cell.scrollWidth <= cell.clientWidth + 1
                );
              });
            const first = fits("first");
            scroller.scrollLeft = scroller.scrollWidth;
            const end = scroller.scrollLeft;
            const last = fits("last");
            scroller.scrollLeft = initial;
            return { initial, first, end, last };
          });
          console.log(width, "团队用户表边界", edges);
          expect(edges).toMatchObject({ initial: 0, first: true, last: true });
          expect(edges.end).toBeGreaterThan(0);
        }
      }
      await entry.click();
      const detail = panel.getByRole("dialog", { name: "成员详情" });
      for (const text of [
        "offline profile",
        "admin047@example.invalid",
        "质量域",
        "offline-046",
      ])
        await expect(detail).toContainText(text);
      await esc();
      await expect(detail).toHaveCount(0);
      await expect(entry).toBeFocused();
      if (source === "profile") {
        await expect(panel.getByRole("tab", { name: "用户" })).toHaveAttribute(
          "aria-selected",
          "true",
        );
        await esc();
        await expect(button(group.name)).toBeFocused();
      }
      console.log(width, source, "成员概览及返回通过");
    }
    await page.goto(origin + "/home?from=team#members");
    const cards = panel.getByRole("navigation", { name: "成员分类" });
    const teamCard = cards.getByRole("button", { name: "团队", exact: true });
    await teamCard.click();
    const tree = panel.getByRole("navigation", { name: "团队树" });
    const filter = tree.getByRole("searchbox");
    const dept = data[root + "/teams"].items[1].team;
    const parent = tree.getByRole("button", { name: dept.name, exact: true });
    const nested = tree
      .locator('tr[data-path="' + [dept.id, group.id].join(",") + '"]')
      .getByRole("button", { name: group.name, exact: true });
    const trail = panel.getByRole("navigation", { name: "成员路径" });
    const crumb = (name) => trail.getByRole("button", { name, exact: true });
    await tree.getByRole("button", { name: "展开" + dept.name }).click();
    await expect(nested).toBeVisible();
    await expect(
      tree.getByRole("button", { name: group.name, exact: true }),
    ).toHaveCount(2);
    await filter.fill("group");
    await nested.click();
    await expect(tree).toHaveCount(0);
    await expect(trail).toHaveCount(1);
    await expect(trail.getByRole("button")).toHaveText([
      "成员与团队",
      "组织",
      dept.name,
    ]);
    await expect(trail.locator('[aria-current="page"]')).toHaveText(group.name);
    await expect(crumb(group.name)).toHaveCount(0);
    await crumb("组织").click();
    await expect(filter).toHaveValue("group");
    await expect(nested).toBeFocused();
    await expect(nested).toBeInViewport();
    await nested.click();
    await crumb(dept.name).click();
    await expect(
      panel.getByRole("heading", { name: dept.name, exact: true }),
    ).toBeFocused();
    await expect(trail.getByRole("button")).toHaveText(["成员与团队", "组织"]);
    await expect(panel.getByRole("tab", { name: "资产" })).toHaveCount(0);
    await esc();
    await expect(parent).toBeFocused();
    await expect(filter).toHaveValue("group");
    await expect(nested).toBeVisible();
    await nested.click();
    await crumb("成员与团队").click();
    await expect(teamCard).toBeFocused();
    console.log(width, "多路径、祖先、组织和分类返回通过");
    expect(blocked).toEqual([]);
    await context.close();
  }
} finally {
  await browser.close();
}
