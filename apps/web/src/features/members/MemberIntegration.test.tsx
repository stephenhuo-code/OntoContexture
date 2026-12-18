import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { openShell, stubShellApi } from "../../__tests__/shell-test-utils";
import { directChanges, refreshMembers } from "../personas/directMembers";
import {
  MembersAdapter,
  MemberDetailDialog,
  invalidateMemberDetails,
} from "./index";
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
  const row = await screen.findByRole("button", { name: /demo-member/ });
  expect(screen.getAllByRole("heading", { name: "成员与团队" })).toHaveLength(
    1,
  );
  await userEvent.click(row);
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
  await screen.findByText(user.name);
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
  await screen.findByText(user.name);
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
  expect(await screen.findByText(user.name)).toBeVisible();
});
