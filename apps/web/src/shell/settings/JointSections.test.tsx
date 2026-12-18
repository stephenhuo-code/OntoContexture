import { fireEvent, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, it, expect, vi } from "vitest";
import { openShell, stubShellApi } from "../../__tests__/shell-test-utils";
import {
  shellSession,
  QE,
  SQE,
  DEFAULT_NAV,
} from "../../__tests__/shell-fixtures";

afterEach(() => {
  vi.unstubAllGlobals();
  history.replaceState(null, "", "/");
});

const session = { isAdmin: true, loginInstance: "a".repeat(64) };
const user = {
  type: "user",
  id: "33333333-3333-4333-8333-333333333333",
  name: "member-test",
};
const persona = {
  type: "persona",
  id: SQE.id,
  displayName: SQE.name,
  name: SQE.fqn,
  systemDefault: false,
  directCount: 1,
  nameCollision: false,
};

async function detail() {
  history.replaceState(null, "", "#personas");
  const calls = stubShellApi(session, {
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
      body: { items: [persona], canCreate: false, canCreateWithMembers: false },
    }),
    ["GET /bff/v1/personas/" + SQE.id]: () => ({
      body: { ...persona, directMembers: [user] },
    }),
    ["GET /bff/v1/members/users/" + user.id]: () => ({
      body: {
        user,
        description: "本人有权读取的成员简介",
        roles: { state: "denied" },
        teams: { state: "denied" },
        personas: { state: "denied" },
      },
    }),
    "GET /bff/v1/shell/personas": () => ({ body: { personas: [QE, SQE] } }),
    ["GET /bff/v1/shell/navigation/" + SQE.id]: () => ({
      body: { ...DEFAULT_NAV, raw: [] },
    }),
  });
  await openShell();
  await userEvent.click(
    await screen.findByText(SQE.fqn, {}, { timeout: 8000 }),
  );
  await screen.findByText(user.name);
  return calls;
}

it("046 直接成员按 UUID 打开 047，Esc 仅返回并重新读取来源详情", async () => {
  const calls = await detail();
  await userEvent.click(screen.getByText(user.name));
  await screen.findByText("本人有权读取的成员简介", {}, { timeout: 8000 });
  await userEvent.keyboard("{Escape}");
  await screen.findByText("定制导航");
  expect(
    calls.filter((c) => c.path === "/bff/v1/personas/" + SQE.id),
  ).toHaveLength(2);
  expect(location.hash).toBe("#personas");
});

it("046 预选目标而非首项，取消 042 编辑返回原详情", async () => {
  await detail();
  await userEvent.click(screen.getByText("定制导航"));
  await screen.findByText("使用默认导航");
  expect(screen.getByRole("combobox", { name: "Persona" })).toHaveValue(SQE.id);
  await userEvent.click(screen.getByText("取消"));
  await screen.findByText("定制导航");
});

it("现代会话复核失败时不再用上次的管理员身份打开导航", async () => {
  history.replaceState(null, "", "#navigation");
  let reads = 0;
  const calls = stubShellApi(session, {
    "GET /bff/v1/shell/session": () =>
      ++reads === 1
        ? { body: shellSession(session) }
        : { status: 503, body: {} },
    "GET /bff/v1/shell/personas": () => ({ body: { personas: [QE] } }),
  });
  await openShell();
  await screen.findByText(/无法核实权限/);
  expect(calls.some((c) => c.path === "/bff/v1/shell/personas")).toBe(false);
});

it("同账号重新登录后丢弃 047 子层及 046 返回记录", async () => {
  await detail();
  await userEvent.click(screen.getByText(user.name));
  await screen.findByText("本人有权读取的成员简介", {}, { timeout: 8000 });
  session.loginInstance = "b".repeat(64);
  try {
    fireEvent.focus(window);
    await waitFor(() => expect(location.hash).toBe(""));
    expect(screen.queryByText("本人有权读取的成员简介")).toBeNull();
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByText("定制导航")).toBeNull();
  } finally {
    session.loginInstance = "a".repeat(64);
  }
});
