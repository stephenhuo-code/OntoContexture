import { expect, test, type Page, type Locator } from "@playwright/test";
import type { components } from "../../../packages/ts-api/src/bff";
import { login } from "./login";
import { account } from "./settings";
type Schema = components["schemas"];
export const root = "/bff/v1/personas";
export const label = (key: string) => "同名（t046-" + key + "）";
export const button = (panel: Locator | Page, name: string) =>
  panel.getByRole("button", { name, exact: true });
export function suite(write = false) {
  if (!write) test.use({ trace: "off", screenshot: "off", video: "off" });
  if (!write)
    test.skip(process.env.CTX_E2E_046 !== "1", "仅预约的 046 全隔离夹具");
  if (write)
    test.skip(
      process.env.CTX_E2E_046_WRITE !== "1",
      "另需逐项写入核准与隔离恢复",
    );
}
export function user(role: string) {
  if (!/^[a-z0-9-]+$/.test(role)) throw Error("非法测试角色");
  return "t046-" + role;
}
export async function open(page: Page, role = "dual") {
  await login(page, user(role));
  const panel = await account(page, "设置");
  if (page.viewportSize()!.width < 500) await button(panel, "打开导航").click();
  return panel;
}
export async function directory(page: Page, role = "dual") {
  const panel = await open(page, role);
  await button(panel, "Persona 管理").click();
  await expect(
    panel.getByRole("searchbox", { name: "搜索 Persona" }),
  ).toBeVisible();
  return panel;
}
export async function read<T>(page: Page, path: string): Promise<T> {
  const response = await page.request.get(path, { maxRedirects: 0 });
  expect(response.status()).toBe(200);
  return response.json();
}
export async function catalog(page: Page, q = "") {
  const rows: Schema["ManagedPersona"][] = [];
  const query = new URLSearchParams({ q });
  const cursors = new Set<string>();
  for (;;) {
    const data = await read<Schema["ManagedPersonaPage"]>(
      page,
      root + "?" + query,
    );
    expect(data.canCreateWithMembers && !data.canCreate).toBe(false);
    rows.push(...data.items);
    if (data.next === undefined) break;
    expect(data.next).toBeTruthy();
    expect(cursors.has(data.next)).toBe(false);
    cursors.add(data.next);
    query.set("after", data.next);
  }
  expect(new Set(rows.map((r) => r.id)).size).toBe(rows.length);
  return rows;
}
export async function detail(page: Page, panel: Locator, key: string) {
  const list = (await catalog(page, key)).filter((p) => p.name === key);
  expect(list).toHaveLength(1);
  const path = root + "/" + list[0].id;
  await panel.getByRole("searchbox", { name: "搜索 Persona" }).fill(key);
  const response = page.waitForResponse(
    (r) => new URL(r.url()).pathname === path && r.request().method() === "GET",
  );
  await panel
    .getByRole("button")
    .filter({ hasText: key })
    .filter({ hasText: "直接成员 ·" })
    .click();
  const r = await response;
  expect(r.status()).toBe(200);
  const data: Schema["ManagedPersonaDetail"] = await r.json();
  expect(data.name).toBe(key);
  await expect(button(panel, "编辑")).toBeVisible();
  return data;
}
export async function again(page: Page, panel: Locator, key: string) {
  await button(panel, "全部 Persona").click();
  return detail(page, panel, key);
}
