import { afterEach, vi } from "vitest";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { openShell, stubShellApi } from "../../../__tests__/shell-test-utils";
import { DEFAULT_NAV, QE, SQE } from "../../../__tests__/shell-fixtures";
import { it, expect } from "vitest";
import {
  anyVisible,
  draftFrom,
  itemsFrom,
} from "../../../shell/PersonaNavEditor";
import { navigationTarget } from "../navigation";

it("matches an explicit target by UUID across the complete catalog, never by name or first position", () => {
  const rows = Array.from({ length: 201 }, (_, i) => ({
    id: String(i),
    name: "重复",
  }));
  expect(navigationTarget(rows, "200", "0")).toBe("200");
  expect(navigationTarget(rows.slice(0, 200), "200", "0")).toBeUndefined();
  expect(navigationTarget(undefined, "200", "0")).toBeUndefined();
  expect(navigationTarget(rows, undefined, "100")).toBe("100");
  expect(navigationTarget(rows, undefined, "gone")).toBe("0");
  expect(navigationTarget([], undefined, "0")).toBeUndefined();
});
it("excludes hidden, empty and unknown modules, preserves order when moving to More", () => {
  const draft = draftFrom(undefined);
  const saved = itemsFrom(draft);
  const row = draft.top.shift()!;
  draft.more.push(row);
  draft.top.forEach((item) => {
    item.hidden = true;
  });
  draft.moreHidden = true;
  expect(anyVisible(draft)).toBe(false);
  draft.moreHidden = false;
  expect(anyVisible(draft)).toBe(true);
  const moved = itemsFrom(draft);
  expect(moved.find((i) => i.id === "more")?.children?.[0].id).toBe(row.id);
  expect(itemsFrom(draftFrom(undefined))).toEqual(saved);
  draft.more = [];
  expect(anyVisible(draft)).toBe(false);
  expect(
    anyVisible(
      draftFrom([
        ...itemsFrom(draft),
        { id: "foreign", title: "foreign", pageId: "foreign", isHidden: false },
        { ...saved[0], isHidden: true },
      ]),
    ),
  ).toBe(false);
});

afterEach(() => {
  vi.unstubAllGlobals();
  history.replaceState(null, "", "/");
});
const management = {
  type: "persona",
  id: SQE.id,
  name: SQE.fqn,
  displayName: "同名",
  nameCollision: true,
  directCount: 1,
  systemDefault: false,
};
const user = {
  type: "user",
  id: "33333333-3333-4333-8333-333333333333",
  name: "staff",
};
async function openManagement(mode: "last" | "gone" | "failed" | "member") {
  history.replaceState(null, "", "#personas");
  const options = Array.from({ length: 201 }, (_, i) => {
    const p =
      i === 0
        ? QE
        : i === 200
          ? SQE
          : { id: "entry-" + i, name: "entry-" + i, fqn: "entry-" + i };
    return {
      ...p,
      name: i === 0 || i === 200 ? "同名" : p.name,
      fixedName: p.fqn,
      disambiguate: i === 0 || i === 200,
    };
  });
  const ready = (value: unknown) => ({ state: "ready", value });
  const calls = stubShellApi(
    { isAdmin: true, loginInstance: "a".repeat(64) },
    {
      "GET /bff/v1/settings/access": () => ({
        body: {
          personal: "visible",
          personas: "visible",
          navigation: "visible",
          members: "visible",
          memberUsers: "visible",
          memberTeams: "denied",
        },
      }),
      "GET /bff/v1/personas": () => ({
        body: {
          items: [management],
          canCreate: false,
          canCreateWithMembers: false,
        },
      }),
      [`GET /bff/v1/personas/${SQE.id}`]: () => ({
        body: {
          ...management,
          directMembers: [user],
          canEdit: false,
          canManageMembers: false,
        },
      }),
      [`GET /bff/v1/members/users/${user.id}`]: () => ({
        body: {
          user,
          description: "共享简介",
          teams: ready([]),
          roles: ready({ direct: [], inherited: [] }),
          personas: ready({
            direct: [{ ...management, disambiguate: true }],
            inherited: [],
          }),
        },
      }),
      "GET /bff/v1/shell/personas": () =>
        mode === "failed"
          ? {
              status: 502,
              body: { code: "persona.incomplete", message: "列表未加载完整" },
            }
          : {
              body: {
                personas: mode === "gone" ? options.slice(0, -1) : options,
              },
            },
      [`GET /bff/v1/shell/navigation/${SQE.id}`]: () => ({
        body: { ...DEFAULT_NAV, raw: [] },
      }),
    },
  );
  await openShell();
  const timeout = mode === "member" ? 6000 : 4000;
  fireEvent.click(await screen.findByText(SQE.fqn, {}, { timeout }));
  fireEvent.click(
    mode === "member"
      ? await screen.findByRole("button", { name: /staff/ }, { timeout: 4000 })
      : await screen.findByText("定制导航"),
  );
  return calls;
}
it("routes to the same 047 detail, then restores the originating member", async () => {
  const calls = await openManagement("member");
  await screen.findByText("共享简介", {}, { timeout: 4000 });
  expect(screen.getByText("同名（" + SQE.fqn + "）")).toBeVisible();
  fireEvent.click(screen.getByLabelText("关闭成员详情"));
  // 关闭 047 后，宿主需要重新挂载 046 并按成员 ID 恢复焦点。
  await waitFor(
    () => {
      expect(screen.queryByLabelText("关闭成员详情")).toBeNull();
      expect(screen.getByRole("button", { name: /staff/ })).toHaveFocus();
    },
    { timeout: 4000 },
  );
  expect(calls.every((c) => c.method === "GET")).toBe(true);
}, 15000);
it.each(["gone", "failed"] as const)(
  "never reads the first document when scoped navigation is %s",
  async (mode) => {
    const calls = await openManagement(mode);
    if (mode === "gone") await screen.findByText("还没有 Persona");
    else await screen.findByRole("alert");
    expect(
      calls.some((c) => c.path.startsWith("/bff/v1/shell/navigation/")),
    ).toBe(false);
  },
);
it("preselects the last duplicate and exercises the registered editor without saving", async () => {
  const calls = await openManagement("last");
  await screen.findByText("使用默认导航");
  const dialog = within(screen.getByRole("dialog", { name: "设置" }));
  const picker = dialog.getByRole("combobox", { name: "Persona" });
  expect(picker).toHaveValue(SQE.id);
  expect(
    within(picker).getByRole("option", { name: "同名（" + SQE.fqn + "）" }),
  ).toBeInTheDocument();
  const top = within(dialog.getByRole("list", { name: "一级导航" }));
  fireEvent.click(top.getByRole("button", { name: "移入“更多” 治理" }));
  fireEvent.click(dialog.getByRole("button", { name: "移回一级 治理" }));
  expect(top.getAllByRole("listitem").at(-1)).toHaveAttribute(
    "data-item",
    "govern",
  );
  for (const label of ["首页", "探索", "连接", "治理", "上下文中心"])
    fireEvent.click(top.getByRole("button", { name: "隐藏 " + label }));
  expect(dialog.getByText("至少保留一个可见的导航项")).toBeVisible();
  expect(dialog.getByRole("button", { name: "保存" })).toBeDisabled();
  fireEvent.click(dialog.getByText("恢复默认"));
  expect(dialog.queryByText("至少保留一个可见的导航项")).toBeNull();
  fireEvent.click(dialog.getByText("取消"));
  await screen.findByText("定制导航");
  expect(calls.every((c) => c.method === "GET")).toBe(true);
}, 12000);
