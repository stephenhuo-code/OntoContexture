import { expect, test } from "@playwright/test";
import {
  suite,
  directory,
  detail,
  again,
  button,
  catalog,
  root,
} from "./helpers/personas";
suite();
test("拒绝创建和资料修改", async ({ page }) => {
  const panel = await directory(page, "readonly");
  await expect(button(panel, "新建 Persona")).toBeDisabled();
  const p = await detail(page, panel, "t046-a");
  expect(p.canEdit).toBe(false);
  await expect(button(panel, "编辑")).toBeDisabled();
});
test.describe("核准资料写入", () => {
  suite(true);
  test("名称边界、已有名称、取消不写", async ({ page }) => {
    const panel = await directory(page, "editor");
    const before = await catalog(page);
    const posts: string[] = [];
    page.on("request", (r) => {
      if (r.method() === "POST" && new URL(r.url()).pathname === root)
        posts.push(r.method());
    });
    await button(panel, "新建 Persona").click();
    const form = page.getByRole("dialog", { name: "新建 Persona" });
    const name = form.getByLabel("名称（必填）");
    for (const invalid of [" ", "a::b", 'a"', "a>", "a\tb", "x".repeat(129)]) {
      await name.fill(invalid);
      await button(form, "创建").click();
      await expect(form.getByRole("alert")).toBeVisible();
    }
    await name.fill("t046-a");
    await form.getByLabel("显示名称").fill("x".repeat(129));
    await button(form, "创建").click();
    await expect(form.getByRole("alert")).toBeVisible();
    expect(posts).toEqual([]);
    await form.getByLabel("显示名称").fill("");
    await button(form, "创建").click();
    await expect(form.getByText(/名称已被占用/)).toBeVisible();
    expect(posts).toEqual(["POST"]);
    await button(form, "取消").click();
    expect(await catalog(page)).toEqual(before);
  });
  for (const withMember of [false, true])
    test("创建后重读和单字段编辑 " + withMember, async ({ page }) => {
      const panel = await directory(page, withMember ? "creator" : "editor");
      const key = withMember ? "t046-with-member" : "t046-" + "z".repeat(123);
      expect(await catalog(page, key)).toHaveLength(0);
      await button(panel, "新建 Persona").click();
      const form = page.getByRole("dialog", { name: "新建 Persona" });
      await form.getByLabel("名称（必填）").fill(key);
      if (withMember) {
        await form.getByRole("searchbox").fill("t046-direct");
        await form.getByRole("checkbox", { name: /t046-direct/ }).check();
      } else await expect(form.getByRole("searchbox")).toHaveCount(0);
      await button(form, "创建").click();
      const initial = await again(page, panel, key);
      expect(initial.directMembers?.map((p) => p.name)).toEqual(
        withMember ? ["t046-direct"] : [],
      );
      expect(initial.systemDefault).toBe(false);
      for (const field of ["显示名称", "描述"]) {
        await button(panel, "编辑").click();
        const edit = page.getByRole("dialog", { name: "编辑 Persona" });
        await expect(edit.getByLabel("名称", { exact: true })).toHaveAttribute(
          "readonly",
          "",
        );
        await edit.getByLabel(field).fill("x".repeat(128));
        await button(edit, "保存").click();
        await expect(edit).toBeHidden();
        const p = await again(page, panel, key);
        expect(p.displayName).toBe("x".repeat(128));
        expect(p.description ?? "").toBe(
          field === "描述" ? "x".repeat(128) : "",
        );
        expect(p.directMembers).toEqual(initial.directMembers);
        expect(p.systemDefault).toBe(initial.systemDefault);
      }
      await button(panel, "编辑").click();
      const edit = page.getByRole("dialog", { name: "编辑 Persona" });
      await edit.getByLabel("描述").fill("取消修改");
      await button(edit, "取消").click();
      expect((await again(page, panel, key)).description).toBe("x".repeat(128));
    });
});
