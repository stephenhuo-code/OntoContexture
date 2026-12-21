// 042 US2：用户菜单内容与交互（FR-028、FR-029）
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { QE, SQE } from "./shell-fixtures";
import { openShell, stubShellApi } from "./shell-test-utils";

afterEach(() => vi.unstubAllGlobals());

it.each([
  [false, ["域范围", "当前 Persona", "退出"]],
  [true, ["域范围", "当前 Persona", "设置", "退出"]],
])(
  "菜单依次为资料区、域范围、当前 Persona、设置（仅管理员 %s）、退出",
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
    for (const text of ["真实工程师", "AI 工程师", "local"])
      expect(within(profile).getByText(text)).toBeVisible();
    expect(profile).not.toHaveTextContent(/subject-1|用户 *ID|租户[：:]/);
    const domain = within(menu).getByRole("menuitem", { name: "域范围" });
    expect(within(domain).getByText("域范围")).toBeVisible();
    expect(within(domain).getByText("全部领域")).toBeVisible();
    expect(domain).toHaveAccessibleDescription("全部领域");
    expect(profile.querySelectorAll('svg[aria-hidden="true"]')).toHaveLength(1);
    expect(profile.querySelector('[data-icon="chevron"]')).toBeNull();
    expect(
      within(menu)
        .getAllByRole("menuitem")
        .map((m) => m.textContent?.replace(/(域范围|当前 Persona).*/, "$1")),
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

it.each(["", "subject-1", "42ecbb9c-9cdf-4079-aed0-c6ce87aa5121"])(
  "无可展示姓名时菜单不泄露主体标识 %s",
  async (display_name) => {
    stubShellApi({
      user: {
        tenant_id: "test-org",
        user_id: "subject-1",
        display_name,
        roles: ["business-user"],
      },
    });
    await openShell();
    await userEvent.click(screen.getByLabelText(/当前账号：/));
    const menu = screen.getByRole("menu", { name: "资料" });
    expect(menu).not.toHaveTextContent(/subject-1|42ecbb9c/);
    expect(within(menu).getByText("业务用户")).toBeVisible();
    expect(within(menu).getByText("test-org")).toBeVisible();
  },
);

it("一级栏展开和收起时，账号按钮与资料头共用装饰头像", async () => {
  stubShellApi();
  await openShell("/home", true);
  for (const rail of [false, true]) {
    if (rail)
      await userEvent.click(screen.getByRole("button", { name: "收起侧栏" }));
    const trigger = screen.getByLabelText(/当前账号：/);
    const portrait = trigger.querySelector('svg[aria-hidden="true"]');
    expect(portrait).toBeVisible();
    await userEvent.click(trigger);
    const profile = screen.getByRole("group", { name: "资料" });
    expect(profile.querySelector("svg")?.innerHTML).toEqual(
      portrait?.innerHTML,
    );
    await userEvent.keyboard("{Escape}");
    expect(trigger).toHaveFocus();
  }
});
