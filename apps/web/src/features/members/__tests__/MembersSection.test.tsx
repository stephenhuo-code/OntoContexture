import { act, fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi, afterEach } from "vitest";
import { MembersAdapter } from "../index";

afterEach(() => vi.unstubAllGlobals());
const props = {
  target: { section: "members" },
  epoch: 1,
  back: vi.fn(),
  openMember: vi.fn(),
  pushLayer: vi.fn(() => () => {}),
  remember: vi.fn(),
} as const;
it("denies unconfirmed tabs without fetching any directory", () => {
  const fetch = vi.fn();
  vi.stubGlobal("fetch", fetch);
  render(
    <MembersAdapter
      {...props}
      signal={new AbortController().signal}
      access={{ memberUsers: "denied", memberTeams: "unknown" }}
    />,
  );
  expect(screen.queryByRole("tab")).toBeNull();
  expect(screen.getByRole("alert")).toHaveTextContent("权限");
  expect(fetch).not.toHaveBeenCalled();
});
it("opens a category without prefetch and clears the previous tab, including on abort", async () => {
  const fetch = vi
    .fn()
    .mockImplementation(async () => Response.json({ items: [] }));
  vi.stubGlobal("fetch", fetch);
  const controller = new AbortController();
  render(
    <MembersAdapter
      {...props}
      signal={controller.signal}
      access={{ memberUsers: "visible", memberTeams: "visible" }}
    />,
  );
  expect(fetch).not.toHaveBeenCalled();
  expect(screen.getByRole("navigation", { name: "成员分类" })).toBeVisible();
  expect(screen.queryByText("预配")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "用户" }));
  const input = screen.getByRole("searchbox");
  fireEvent.change(input, { target: { value: "secret" } });
  expect(screen.queryByRole("tab")).toBeNull();
  expect(screen.getByRole("heading", { name: "用户" })).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "返回成员分类" }));
  expect(screen.getByRole("button", { name: "用户" })).toHaveFocus();
  fireEvent.click(screen.getByRole("button", { name: "团队" }));
  expect(screen.getByRole("heading", { name: "组织" })).toBeVisible();
  expect(
    screen.queryByRole("searchbox", { name: "搜索姓名或用户名" }),
  ).toBeNull();
  fireEvent.keyDown(screen.getByRole("searchbox"), { key: "Escape" });
  fireEvent.click(screen.getByRole("button", { name: "用户" }));
  expect(screen.getByRole("searchbox")).toHaveValue("");
  await act(async () => controller.abort());
  expect(screen.queryByRole("tab")).toBeNull();
});
it("never requests user data in team-only mode", async () => {
  const fetch = vi.fn().mockImplementation(async (request: Request) => {
    const team = { id: "a", type: "team", name: "甲组" };
    const node = {
      team,
      teamType: "Group",
      path: ["a"],
      hasVisibleChildren: false,
    };
    if (request.url.includes("/teams/a/assets"))
      return Response.json({ state: "unverified" });
    if (request.url.includes("/teams/a"))
      return Response.json({
        node,
        defaultRoles: { state: "ready", value: [] },
        defaultPersona: { state: "ready", value: null },
      });
    return Response.json({ items: [node] });
  });
  vi.stubGlobal("fetch", fetch);
  render(
    <MembersAdapter
      {...props}
      signal={new AbortController().signal}
      access={{ memberUsers: "denied", memberTeams: "visible" }}
    />,
  );
  expect(screen.queryByRole("button", { name: "用户" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "团队" }));
  expect(
    await screen.findByRole("table", { name: "团队列表" }),
  ).toHaveTextContent("Group");
  const search = screen.getByRole("searchbox", { name: "筛选已加载的团队" });
  fireEvent.change(search, { target: { value: "不存在" } });
  expect(screen.queryByRole("button", { name: "甲组" })).toBeNull();
  fireEvent.change(search, { target: { value: "甲" } });
  fireEvent.click(await screen.findByRole("button", { name: "甲组" }));
  expect(await screen.findByText("默认角色")).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "团队信息" })).toBeVisible();
  expect(screen.getByText("团队类型")).toBeVisible();
  expect(screen.getByText("组 · Group")).toBeVisible();
  expect(screen.getAllByText("未设置")).toHaveLength(2);
  expect(await screen.findByText("暂时无法核实团队资产")).toBeInTheDocument();
  expect(screen.queryByText(/^成员/, { selector: "h3" })).toBeNull();
  expect(fetch.mock.calls.some(([r]) => r.url.includes("/users"))).toBe(false);
});

it.each(["close", "escape"])(
  "unregisters before asking the host to go back (%s)",
  async (mode) => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          Response.json({ code: "auth.om_forbidden" }, { status: 403 }),
        ),
    );
    let layer: (() => void) | undefined;
    const returned = vi.fn();
    render(
      <MembersAdapter
        {...props}
        target={{ section: "members", userId: "u" }}
        signal={new AbortController().signal}
        access={{ memberUsers: "visible", memberTeams: "denied" }}
        back={() => {
          if (!layer) returned();
        }}
        pushLayer={(fn) => {
          layer = fn;
          return () => {
            layer = undefined;
          };
        }}
      />,
    );
    await screen.findByRole("alert");
    expect(layer).toBeDefined();
    if (mode === "close")
      fireEvent.click(screen.getByLabelText("关闭成员详情"));
    else act(() => layer?.());
    expect(returned).toHaveBeenCalledTimes(1);
  },
);
it("restores search under fresh permissions without persisting results", async () => {
  const fetch = vi.fn().mockImplementation(async () =>
    Response.json({
      items: [{ user: { id: "u", type: "user", name: "alice" } }],
    }),
  );
  vi.stubGlobal("fetch", fetch);
  let state: unknown;
  const view = render(
    <MembersAdapter
      {...props}
      access={{ memberUsers: "visible", memberTeams: "visible" }}
      signal={new AbortController().signal}
      remember={(s) => {
        state = s;
      }}
    />,
  );
  fireEvent.click(screen.getByRole("button", { name: "用户" }));
  fireEvent.change(screen.getByRole("searchbox"), { target: { value: "ali" } });
  fireEvent.click(await screen.findByRole("button", { name: /alice/ }));
  view.unmount();
  render(
    <MembersAdapter
      {...props}
      epoch={3}
      access={{ memberUsers: "visible", memberTeams: "visible" }}
      signal={new AbortController().signal}
      restored={state}
    />,
  );
  expect(screen.getByRole("searchbox")).toHaveValue("ali");
  expect(JSON.stringify(state)).not.toContain("alice");
  await screen.findByRole("button", { name: /alice/ });
});
