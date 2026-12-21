import { expect, test, type Page } from "@playwright/test";
import type { MemberDetail } from "../../packages/ts-api/src/index";
import {
  suite,
  directory,
  detail,
  button,
  label,
  again,
} from "./helpers/personas";
import { account } from "./helpers/settings";
suite();
async function inspect(page: Page, id: string) {
  const dialog = page.getByRole("dialog", { name: "成员详情" });
  const response = page.waitForResponse(
    (r) => new URL(r.url()).pathname === "/bff/v1/members/users/" + id,
  );
  await page.getByRole("button", { name: /t046-overlap/ }).click();
  const r = await response;
  expect(r.status()).toBe(200);
  const data: MemberDetail = await r.json();
  expect(data.user.id).toBe(id);
  await expect(
    dialog.getByText("@t046-overlap", { exact: true }),
  ).toBeVisible();
  await expect(dialog.getByText("t046-hidden")).toHaveCount(0);
  expect(JSON.stringify(data)).not.toContain("t046-hidden");
  await expect(
    dialog.getByRole("button", { name: /分配|编辑|删除|管理|同步|关注/ }),
  ).toHaveCount(0);
  await expect(dialog.getByText("团队继承", { exact: true })).toBeVisible();
  return { data, text: await dialog.innerText() };
}
test("046 和 047 引用同一成员详情并保持只读", async ({ page }) => {
  const panel = await directory(page);
  const p = await detail(page, panel, "t046-a");
  expect(p.directMembers?.map((u) => u.name).sort()).toEqual([
    "t046-direct",
    "t046-overlap",
  ]);
  expect(p.directCount).toBe(2);
  const id = p.directMembers!.find((u) => u.name === "t046-overlap")!.id;
  const first = await inspect(page, id);
  for (const value of [
    "重叠用户",
    "专用简介",
    "直接角色",
    "继承角色",
    "t046-role-a",
    "t046-role-b",
    "直接分配",
    label("a"),
    "t046-team",
  ])
    expect(first.text).toContain(value);
  await button(page, "关闭成员详情").click();
  await expect(
    page.getByRole("button", { name: /t046-overlap/ }),
  ).toBeFocused();
  await button(panel, "关闭").click();
  await expect(panel).toBeHidden();
  const settings = await account(page, "设置");
  await button(settings, "成员与团队").click();
  await button(
    settings.getByRole("navigation", { name: "成员分类" }),
    "用户",
  ).click();

  await settings
    .getByRole("searchbox", { name: "搜索姓名或用户名" })
    .fill("t046-overlap");
  expect(await inspect(page, id)).toEqual(first);
  await button(page, "关闭成员详情").click();
  await button(settings, "返回成员分类").click();
  await button(
    settings.getByRole("navigation", { name: "成员分类" }),
    "团队",
  ).click();
  await button(settings, "t046-team").click();
  await expect(
    settings.getByText("默认 Persona", { exact: true }).locator(".."),
  ).toContainText(label("a"));
  await settings.getByRole("button", { name: /t046-asset/ }).click();
  await expect(settings.getByLabel("资产摘要")).toContainText("t046-asset");
  await expect(
    settings.getByRole("heading", { name: "成员", exact: true }),
  ).toBeVisible();
  await expect(
    settings.getByRole("button", { name: /编辑|管理成员|新增|删除|分配|同步/ }),
  ).toHaveCount(0);
});
test.describe("核准直接成员写入", () => {
  suite(true);
  test("跨页选择与重叠移除后重读", async ({ page }) => {
    const panel = await directory(page, "roster");
    await detail(page, panel, "t046-a");
    await button(panel, "管理成员").click();
    const form = page.getByRole("dialog", { name: "管理直接成员" });
    await expect(form.getByText(/团队继承仍然有效/)).toBeVisible();
    await form.getByRole("checkbox", { name: /t046-overlap/ }).uncheck();
    await button(form, "下一页").click();
    await form.getByRole("checkbox", { name: /t046-neither/ }).check();
    await button(form, "上一页").click();
    await expect(
      form.getByRole("checkbox", { name: /t046-overlap/ }),
    ).not.toBeChecked();
    await button(form, "保存").click();
    await expect(form).toBeHidden();
    const saved = await again(page, panel, "t046-a");
    expect(saved.directMembers?.map((u) => u.name).sort()).toEqual([
      "t046-direct",
      "t046-neither",
    ]);
    expect(saved.directCount).toBe(2);
    await button(panel, "关闭").click();
    await expect(panel).toBeHidden();
    const settings = await account(page, "设置");
    await button(settings, "成员与团队").click();
    await button(
      settings.getByRole("navigation", { name: "成员分类" }),
      "用户",
    ).click();
    await settings
      .getByRole("searchbox", { name: "搜索姓名或用户名" })
      .fill("t046-overlap");
    await settings.getByRole("button", { name: /t046-overlap/ }).click();
    const dialog = page.getByRole("dialog", { name: "成员详情" });
    await expect(dialog.getByText("团队继承").locator("..")).toContainText(
      label("a"),
    );
    await expect(dialog.getByText("直接分配").locator("..")).not.toContainText(
      label("a"),
    );
  });
});

test.describe("双管理员使用原始名单", () => {
  suite(true);
  for (const first of ["add", "remove"])
    test("先 " + first + " 后核对并重选", async ({ page, browser }) => {
      const other = await browser.newPage();
      try {
        const left = await directory(page, "first");
        const right = await directory(other, "second");
        const before = await detail(page, left, "t046-a");
        const second = await detail(other, right, "t046-a");
        expect(second.directMembers).toEqual(before.directMembers);
        async function choose(panel: typeof left, add: boolean) {
          await button(panel, "管理成员").click();
          const form = panel.getByRole("dialog", { name: "管理直接成员" });
          const target = add ? "t046-neither" : "t046-overlap";
          await form.getByRole("searchbox").fill(target);
          const choice = form.getByRole("checkbox", {
            name: new RegExp(target),
          });
          await expect(choice).toBeChecked({ checked: !add });
          await choice.setChecked(add);
          return form;
        }
        const add = first === "add";
        const winner = await choose(left, add);
        const stale = await choose(right, !add);
        await button(winner, "保存").click();
        await expect(winner).toBeHidden();
        const response = other.waitForResponse(
          (r) =>
            r.request().method() === "PATCH" &&
            r.url().endsWith("/direct-members"),
        );
        await button(stale, "保存").click();
        expect((await response).status()).toBe(409);
        await expect(stale.getByRole("alert")).toContainText("名单已变");
        await expect(button(stale, "保存")).toBeDisabled();
        const partial = (await again(page, left, "t046-a")).directMembers
          ?.map((p) => p.name)
          .sort();
        expect(partial).toEqual(
          add
            ? ["t046-direct", "t046-neither", "t046-overlap"]
            : ["t046-direct"],
        );
        await button(stale, "重新加载").click();
        const fresh = await choose(right, !add);
        await button(fresh, "保存").click();
        await expect(fresh).toBeHidden();
        expect(
          (await again(other, right, "t046-a")).directMembers
            ?.map((p) => p.name)
            .sort(),
        ).toEqual(["t046-direct", "t046-neither"]);
      } finally {
        await other.close();
      }
    });
});
