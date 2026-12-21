import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { openShell, stubShellApi } from "../../../__tests__/shell-test-utils";
import { directChanges, refreshMembers } from "../../personas";
import {
  MembersAdapter,
  MemberDetailDialog,
  invalidateMemberDetails,
} from "../index";
const user = {
  type: "user" as const,
  id: "00000000-0000-4000-8000-000000000001",
  name: "demo-member",
};
const group = {
  type: "team",
  id: "00000000-0000-4000-8000-000000000002",
  name: "共享组",
};
const persona = {
  id: "p",
  type: "persona",
  name: "base",
  displayName: "同名",
  disambiguate: true,
};
const ready = (value: unknown) => ({ state: "ready", value });
function detail(direct: boolean) {
  return {
    user,
    teams: ready([group]),
    roles: ready({ direct: [], inherited: [] }),
    personas: ready({
      direct: direct ? [persona] : [],
      inherited: [{ persona, sources: [group] }],
    }),
  };
}
const access = {
  personal: "visible",
  members: "visible",
  memberUsers: "visible",
  memberTeams: "visible",
} as const;
afterEach(() => {
  vi.unstubAllGlobals();
  history.replaceState(null, "", "/");
  sessionStorage.clear();
});
it("renders inside the 045 host, uses its only title and restores the selected member on Escape", async () => {
  history.replaceState(null, "", "#members");
  const calls = stubShellApi(
    { loginInstance: "a".repeat(64) },
    {
      "GET /bff/v1/settings/access": () => ({ body: access }),
      "GET /bff/v1/members/users": () => ({ body: { items: [{ user }] } }),
      ["GET /bff/v1/members/users/" + user.id]: () => ({ body: detail(true) }),
    },
  );
  await openShell();
  await userEvent.click(await screen.findByRole("button", { name: "用户" }));
  expect(await screen.findByRole("table", { name: "用户列表" })).toBeVisible();
  const row = await screen.findByRole("button", { name: /demo-member/ });
  expect(screen.getAllByRole("heading", { name: "用户" })).toHaveLength(1);
  await userEvent.click(row);
  expect(await screen.findByRole("heading", { name: "概览" })).toBeVisible();
  expect(screen.getByText("@demo-member")).toBeVisible();
  expect(screen.getByText("首选名称")).toBeVisible();
  expect(await screen.findAllByText("同名（base）")).toHaveLength(2);
  await userEvent.keyboard("{Escape}");
  await waitFor(() =>
    expect(screen.getByRole("button", { name: /demo-member/ })).toHaveFocus(),
  );
  expect(
    calls.filter((c) => c.path.includes("/members/")).map((c) => c.method),
  ).toEqual(["GET", "GET", "GET"]);
});
it("uses 046's verified diff, ignores the old reply and refreshes closed references on reopen", async () => {
  let release!: (r: Response) => void;
  const fetch = vi
    .fn()
    .mockReturnValueOnce(new Promise<Response>((r) => (release = r)))
    .mockResolvedValueOnce(Response.json(detail(false)))
    .mockResolvedValueOnce(Response.json(detail(false)));
  vi.stubGlobal("fetch", fetch);
  const dialog = (
    <MemberDetailDialog epoch={7} userId={user.id} onClose={vi.fn()} />
  );
  const view = render(dialog);
  const diff = directChanges([user], []);
  await act(() =>
    refreshMembers(invalidateMemberDetails, 7, diff, "unverified"),
  );
  expect(fetch).toHaveBeenCalledTimes(1);
  await act(() => refreshMembers(invalidateMemberDetails, 7, diff, "verified"));
  expect(fetch.mock.calls[0][0].signal.aborted).toBe(true);
  await act(async () => release(Response.json(detail(true))));
  expect(screen.getAllByText("同名（base）")).toHaveLength(1);
  expect(screen.getByText(/· 共享组/)).toBeVisible();
  view.unmount();
  await refreshMembers(invalidateMemberDetails, 7, null, "verified");
  expect(fetch).toHaveBeenCalledTimes(2);
  render(dialog);
  expect(await screen.findAllByText("同名（base）")).toHaveLength(1);
  expect(fetch).toHaveBeenCalledTimes(3);
});
const host = {
  epoch: 1,
  openMember: vi.fn(),
  back: vi.fn(),
  pushLayer: () => () => {},
  target: { section: "members" },
  access,
};
it("rejects ambiguous deep links without an OM request", () => {
  const fetch = vi.fn();
  vi.stubGlobal("fetch", fetch);
  render(
    <MembersAdapter
      {...host}
      signal={new AbortController().signal}
      remember={vi.fn()}
      target={{ ...host.target, userId: user.id, initialTeamId: group.id }}
    />,
  );
  expect(fetch).not.toHaveBeenCalled();
  expect(screen.getByRole("alert")).toBeVisible();
});
it("drops sensitive search history on authority loss, without calling it an empty result", async () => {
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(Response.json({ items: [{ user }] }))
    .mockResolvedValueOnce(
      Response.json(
        { code: "members.access_unknown", message: "private" },
        { status: 503 },
      ),
    )
    .mockResolvedValueOnce(Response.json({ items: [] }));
  vi.stubGlobal("fetch", fetch);
  const remember = vi.fn();
  render(
    <MembersAdapter
      {...host}
      signal={new AbortController().signal}
      remember={remember}
    />,
  );
  fireEvent.click(screen.getByRole("button", { name: "用户" }));
  await screen.findByRole("button", { name: /demo-member/ });
  fireEvent.change(screen.getByRole("searchbox"), {
    target: { value: "sensitive" },
  });
  expect(await screen.findByRole("alert")).toHaveTextContent("权限");
  expect(screen.queryByText(user.name)).toBeNull();
  expect(remember).toHaveBeenLastCalledWith(undefined);
  expect(screen.queryByDisplayValue("sensitive")).toBeNull();
  fireEvent.click(screen.getByText("重试"));
  expect(await screen.findByText("暂无可见成员")).toBeVisible();
  expect(new URL(fetch.mock.calls[2][0].url).search).toBe("");
});

it("opens the same read-only detail from 046 through the real host and restores the persona", async () => {
  const item = {
    ...persona,
    id: "00000000-0000-4000-8000-000000000003",
    systemDefault: false,
    nameCollision: true,
    directCount: 1,
  };
  history.replaceState(null, "", "#personas");
  const calls = stubShellApi(
    { loginInstance: "b".repeat(64) },
    {
      "GET /bff/v1/settings/access": () => ({
        body: { ...access, personas: "visible" },
      }),
      "GET /bff/v1/personas": () => ({
        body: { items: [item], canCreate: false, canCreateWithMembers: false },
      }),
      ["GET /bff/v1/personas/" + item.id]: () => ({
        body: { ...item, directMembers: [user] },
      }),
      ["GET /bff/v1/members/users/" + user.id]: () => ({ body: detail(true) }),
    },
  );
  await openShell();
  await userEvent.click(await screen.findByText("base"));
  await userEvent.click(await screen.findByText(user.name));
  expect(await screen.findAllByText("同名（base）")).toHaveLength(2);
  await userEvent.keyboard("{Escape}");
  expect(await screen.findByText("直接成员（1）")).toBeVisible();
  expect(
    calls
      .filter((c) => c.path.startsWith("/bff/v1/members/"))
      .map((c) => [c.method, c.path]),
  ).toEqual([["GET", "/bff/v1/members/users/" + user.id]]);
});
it("keeps the directory on a domain change and distinguishes search misses, clear, configuration and transient errors", async () => {
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(Response.json({ items: [{ user }] }))
    .mockResolvedValueOnce(Response.json({ items: [] }))
    .mockResolvedValueOnce(
      Response.json(
        { code: "members.not_configured", message: "private" },
        { status: 503 },
      ),
    )
    .mockResolvedValueOnce(
      Response.json(
        { code: "members.unavailable", message: "private" },
        { status: 503 },
      ),
    )
    .mockResolvedValueOnce(Response.json({ items: [{ user }] }));
  vi.stubGlobal("fetch", fetch);
  const props = {
    ...host,
    remember: vi.fn(),
    signal: new AbortController().signal,
  };
  const view = render(<MembersAdapter {...props} domainFqn="D" />);
  fireEvent.click(screen.getByRole("button", { name: "用户" }));
  await screen.findByRole("button", { name: /demo-member/ });
  view.rerender(<MembersAdapter {...props} domainFqn="D2" />);
  expect(fetch).toHaveBeenCalledTimes(1);
  const input = screen.getByRole("searchbox");
  fireEvent.change(input, { target: { value: "unknown" } });
  expect(await screen.findByText("没有匹配的成员")).toBeVisible();
  fireEvent.change(input, { target: { value: "" } });
  expect(await screen.findByRole("alert")).toHaveTextContent("联系管理员");
  fireEvent.click(screen.getByText("重试"));
  expect(await screen.findByRole("alert")).toHaveTextContent("加载失败");
  fireEvent.click(screen.getByText("重试"));
  expect(
    await screen.findByRole("button", { name: /demo-member/ }),
  ).toBeVisible();
});

it("enters from the settings menu and restores the same team after closing the shared detail", async () => {
  const node = {
    team: group,
    path: [group.id],
    teamType: "Group",
    hasVisibleChildren: false,
  };
  const calls = stubShellApi(
    { loginInstance: "c".repeat(64) },
    {
      "GET /bff/v1/settings/access": () => ({ body: access }),
      "GET /bff/v1/members/users": () => ({ body: { items: [{ user }] } }),
      "GET /bff/v1/members/organization": () => ({ body: {} }),
      "GET /bff/v1/members/teams": () => ({ body: { items: [node] } }),
      ["GET /bff/v1/members/teams/" + group.id]: () => ({
        body: { node, defaultRoles: ready([]), defaultPersona: ready(persona) },
      }),
      ["GET /bff/v1/members/teams/" + group.id + "/users"]: () => ({
        body: { items: [{ user }] },
      }),
      ["GET /bff/v1/members/teams/" + group.id + "/assets"]: () => ({
        body: { state: "unverified" },
      }),
      ["GET /bff/v1/members/users/" + user.id]: () => ({ body: detail(true) }),
    },
  );
  await openShell();
  await userEvent.click(screen.getByLabelText(/当前账号：/));
  await userEvent.click(await screen.findByRole("menuitem", { name: "设置" }));
  await userEvent.click(
    await screen.findByRole("button", { name: "成员与团队" }),
  );
  await userEvent.click(await screen.findByRole("button", { name: "团队" }));
  await userEvent.click(
    await screen.findByRole("button", { name: group.name }),
  );
  await userEvent.click(await screen.findByText(user.name));
  expect(await screen.findAllByText("同名（base）")).toHaveLength(2);
  await userEvent.click(screen.getByLabelText("关闭成员详情"));
  expect(
    await screen.findByRole("heading", { name: group.name }),
  ).toBeVisible();
  expect(screen.queryByRole("navigation", { name: "团队树" })).toBeNull();
  const trail = screen.getByRole("navigation", { name: "成员路径" });
  expect(trail.closest(".account-main > header")).toBeTruthy();
  expect(trail.querySelector('[aria-current="page"]')).toHaveTextContent(
    group.name,
  );
  await waitFor(() =>
    expect(screen.getByText(user.name).closest("button")).toHaveFocus(),
  );
  const org = screen.getByRole("button", { name: "组织" });
  org.focus();
  await userEvent.keyboard("{Escape}");
  expect(await screen.findByRole("button", { name: group.name })).toHaveFocus();
  await userEvent.click(screen.getByRole("button", { name: group.name }));
  await screen.findByRole("heading", { name: group.name });
  const home = screen
    .getByRole("navigation", { name: "成员路径" })
    .querySelector("button")!;
  expect(home).toHaveTextContent("成员与团队");
  await userEvent.click(home);
  expect(screen.getByRole("button", { name: "团队" })).toHaveFocus();
  expect(
    calls
      .filter((c) => c.path.includes("/members/"))
      .every((c) => c.method === "GET"),
  ).toBe(true);
});
it("prevents an old identity's reply and invalidation from updating the new epoch", async () => {
  let release!: (r: Response) => void;
  const fetch = vi
    .fn()
    .mockReturnValueOnce(new Promise<Response>((r) => (release = r)))
    .mockResolvedValueOnce(Response.json(detail(false)));
  vi.stubGlobal("fetch", fetch);
  const props = {
    ...host,
    remember: vi.fn(),
    target: { section: "members", userId: user.id },
  };
  const old = new AbortController();
  const view = render(
    <MembersAdapter {...props} epoch={10} signal={old.signal} />,
  );
  act(() => old.abort());
  expect(screen.queryByRole("dialog")).toBeNull();
  view.rerender(
    <MembersAdapter
      {...props}
      epoch={11}
      signal={new AbortController().signal}
    />,
  );
  expect(await screen.findAllByText("同名（base）")).toHaveLength(1);
  await act(async () => release(Response.json(detail(true))));
  await act(() => invalidateMemberDetails(10, [user.id]));
  expect(screen.getAllByText("同名（base）")).toHaveLength(1);
  expect(fetch).toHaveBeenCalledTimes(2);
});

it("046 editor waits for real 047 page reauthorization and keeps its draft", async () => {
  const { PersonaForm } = await import("../../personas/PersonaForm");
  const page = () => Response.json({ items: [{ user }], next: "second" });
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(page())
    .mockResolvedValueOnce(
      Response.json(
        { code: "members.access_unknown", message: "hidden" },
        { status: 503 },
      ),
    )
    .mockResolvedValueOnce(page());
  vi.stubGlobal("fetch", fetch);
  const write = vi.fn();
  render(
    <PersonaForm
      kind="members"
      persona={{
        id: persona.id,
        type: "persona",
        name: "base",
        displayName: null,
        nameCollision: false,
        description: null,
        systemDefault: false,
        baseline: "v",
        canManageMembers: true,
        canEdit: false,
        directMembers: [],
        directCount: 0,
      }}
      actions={{ write, refresh: vi.fn() }}
      canChoose
      signal={new AbortController().signal}
      epoch={1}
      cancel={vi.fn()}
      reload={vi.fn()}
      done={vi.fn()}
    />,
  );
  const save = screen.getByRole("button", { name: "保存" });
  expect(save).toBeDisabled();
  fireEvent.click(await screen.findByRole("checkbox", { name: /demo-member/ }));
  expect(save).toBeEnabled();
  fireEvent.click(screen.getByRole("button", { name: "下一页" }));
  expect(save).toBeDisabled();
  await screen.findByRole("alert");
  fireEvent.submit(screen.getByRole("dialog"));
  expect(write).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "重试" }));
  expect(
    await screen.findByRole("checkbox", { name: /demo-member/ }),
  ).toBeChecked();
  expect(save).toBeEnabled();
  expect(
    fetch.mock.calls.map(([r]) => new URL(r.url).searchParams.get("after")),
  ).toEqual([null, "second", null]);
});
