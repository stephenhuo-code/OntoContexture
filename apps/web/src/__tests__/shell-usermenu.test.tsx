// 042 US2：用户菜单内容与交互（FR-028、FR-029）
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { QE, SQE } from "./shell-fixtures";
import { openShell, stubShellApi } from "./shell-test-utils";

afterEach(() => vi.unstubAllGlobals());

it.each([
  [false, ["当前领域", "当前 Persona", "退出"]],
  [true, ["当前领域", "当前 Persona", "设置", "退出"]],
])(
  "菜单依次为资料区、当前领域、当前 Persona、设置（仅管理员 %s）、退出",
  async (isAdmin, rows) => {
    stubShellApi({
      isAdmin,
      personas: [QE, SQE],
      currentPersona: { state: "selected", persona: QE },
    });
    await openShell();
    await userEvent.click(screen.getByLabelText(/当前账号：/));
    const menu = screen.getByRole("menu", { name: /真实工程师/ });
    const profile = within(menu).getByRole("group", { name: "资料" });
    for (const text of [
      "真实工程师",
      "AI 工程师",
      "用户 ID：subject-1",
      "租户：local",
    ])
      expect(profile).toHaveTextContent(text);
    expect(
      within(menu)
        .getAllByRole("menuitem")
        .map((m) => m.textContent?.replace(/(当前领域|当前 Persona).*/, "$1")),
    ).toEqual(rows);
    expect(menu).not.toHaveTextContent(
      /Classic|AI 模式|我的数据|帮助|语言|外观/,
    );
  },
);

it("键盘操作：方向键移动，Enter 打开子菜单，Esc 逐级关闭", async () => {
  stubShellApi({
    personas: [QE, SQE],
    currentPersona: { state: "selected", persona: QE },
  });
  await openShell();
  screen.getByLabelText(/当前账号：/).focus();
  await userEvent.keyboard("{Enter}");
  const menu = screen.getByRole("menu", { name: /真实工程师/ });
  expect(within(menu).getAllByRole("menuitem")[0]).toHaveFocus();
  await userEvent.keyboard("{ArrowDown}");
  expect(
    within(menu).getByRole("menuitem", { name: /当前 Persona/ }),
  ).toHaveFocus();
  await userEvent.keyboard("{Enter}");
  const sub = screen.getByRole("menu", { name: "切换 Persona" });
  expect(within(sub).getAllByRole("menuitemradio")[0]).toHaveFocus();
  await userEvent.keyboard("{Escape}");
  expect(
    screen.queryByRole("menu", { name: "切换 Persona" }),
  ).not.toBeInTheDocument();
  expect(screen.getByRole("menu", { name: /真实工程师/ })).toBeVisible();
  await userEvent.keyboard("{Escape}");
  expect(
    screen.queryByRole("menu", { name: /真实工程师/ }),
  ).not.toBeInTheDocument();
  expect(screen.getByLabelText(/当前账号：/)).toHaveFocus();
});

it("点击菜单外部关闭", async () => {
  stubShellApi();
  await openShell();
  await userEvent.click(screen.getByLabelText(/当前账号：/));
  await userEvent.click(screen.getByRole("main"));
  expect(
    screen.queryByRole("menu", { name: /真实工程师/ }),
  ).not.toBeInTheDocument();
});

it("打开“更多”时点击用户卡片直接打开用户菜单", async () => {
  stubShellApi({
    navigation: {
      source: "persona",
      items: [
        { type: "module", id: "home" },
        { type: "more", children: ["govern"] },
      ],
    },
  });
  await openShell();
  await userEvent.click(screen.getByRole("button", { name: "更多" }));
  expect(screen.getByRole("menu", { name: "更多" })).toBeVisible();
  await userEvent.click(screen.getByLabelText(/当前账号：/));
  expect(screen.queryByRole("menu", { name: "更多" })).not.toBeInTheDocument();
  expect(screen.getByRole("menu", { name: /真实工程师/ })).toBeVisible();
});
