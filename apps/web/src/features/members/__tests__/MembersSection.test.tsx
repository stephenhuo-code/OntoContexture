import { within, act, fireEvent, render, screen } from "@testing-library/react";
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
  expect(screen.getByRole("heading", { name: "甲组" })).toBeVisible();
  expect(screen.queryByRole("tab", { name: "用户" })).toBeNull();
  expect(screen.getByRole("tab", { name: "资产" })).toHaveAttribute(
    "aria-selected",
    "true",
  );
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

const user = { id: "u", name: "alice", displayName: "艾丽", type: "user" };
const ready = (value: unknown) => ({ state: "ready", value });
const visible = { memberUsers: "visible", memberTeams: "visible" } as const;
const signal = new AbortController().signal;
it("keeps the OM admin filter through search, paging and return but omits it for all users", async () => {
  const calls: URL[] = [];
  vi.stubGlobal("fetch", async (req: Request) => {
    const url = new URL(req.url);
    calls.push(url);
    return Response.json({
      items: [
        {
          user,
          isAdmin: true,
          contactEmail: "a@example.org",
          teams: [],
          roles: ready({
            direct: [{ name: "审核" }],
            inherited: [{ name: "浏览" }],
          }),
        },
      ],
      next: "two",
    });
  });
  let restored: unknown;
  const view = render(
    <MembersAdapter
      {...props}
      signal={signal}
      access={visible}
      remember={(v) => {
        restored = v;
      }}
    />,
  );
  expect(
    screen.getAllByRole("button").map((b) => b.getAttribute("aria-label")),
  ).toEqual(["团队", "用户", "管理员"]);
  fireEvent.click(screen.getByRole("button", { name: "管理员" }));
  fireEvent.change(screen.getByRole("searchbox"), { target: { value: "ali" } });
  fireEvent.click(await screen.findByText("下一页"));
  const table = await screen.findByRole("table", { name: "管理员列表" });
  expect(
    within(table)
      .getAllByRole("columnheader")
      .map((c) => c.textContent),
  ).toEqual(["姓名", "电子邮箱", "团队", "角色"]);
  for (const text of ["a@example.org", "审核", "浏览", "无", "alice", "艾丽"])
    expect(table).toHaveTextContent(text);
  fireEvent.click(screen.getByRole("button", { name: /alice/ }));
  view.unmount();
  render(
    <MembersAdapter
      {...props}
      signal={signal}
      access={visible}
      restored={restored}
    />,
  );
  expect(await screen.findByRole("button", { name: /alice/ })).toHaveFocus();
  expect(calls.every((c) => c.searchParams.get("adminsOnly") === "true")).toBe(
    true,
  );
  expect(calls.at(-1)?.searchParams.get("after")).toBe("two");
  expect(calls.at(-1)?.searchParams.get("q")).toBe("ali");
  fireEvent.click(screen.getByText(/返回成员分类/));
  expect(screen.getByRole("button", { name: "管理员" })).toHaveFocus();
  fireEvent.click(screen.getByRole("button", { name: "用户" }));
  await screen.findByRole("table", { name: "用户列表" });
  expect(calls.at(-1)?.search).toBe("");
});
it("distinguishes omitted, denied and empty list fields", async () => {
  vi.stubGlobal("fetch", async () =>
    Response.json({
      items: [
        { user, roles: { state: "denied" } },
        {
          user: { ...user, id: "b" },
          contactEmail: "",
          teams: [],
          roles: ready({ direct: [], inherited: [] }),
        },
      ],
    }),
  );
  render(<MembersAdapter {...props} signal={signal} access={visible} />);
  fireEvent.click(screen.getByRole("button", { name: "用户" }));
  const rows = within(await screen.findByRole("table")).getAllByRole("row");
  expect(rows[1]).toHaveTextContent("未核实未核实访问受限");
  expect(rows[2]).toHaveTextContent("无无无");
});
it("shows contact, confirmed admin flag, domains and personal default independently", async () => {
  vi.stubGlobal("fetch", async () =>
    Response.json({
      user,
      contactEmail: "contact@example.org",
      isAdmin: false,
      domains: ready([{ name: "制造" }]),
      defaultPersona: ready({ name: "ops", displayName: "运营" }),
      roles: { state: "denied" },
      teams: ready([]),
      personas: ready({ direct: [], inherited: [] }),
    }),
  );
  render(
    <MembersAdapter
      {...props}
      signal={signal}
      access={visible}
      target={{ section: "members", userId: "u" }}
    />,
  );
  await screen.findByText("contact@example.org");
  expect(screen.getByText("可能来自系统默认")).toBeVisible();
  for (const text of [
    "管理员否",
    "所属领域制造",
    "默认 Persona运营",
    "角色访问受限",
  ])
    expect(screen.getByRole("dialog")).toHaveTextContent(text);
});
it.each([true, false])(
  "protects organization, team owners and verified counts with users=%s",
  async (users) => {
    const node = {
      team: { name: "甲组", id: "a", type: "team" },
      path: ["a"],
      teamType: "Group",
      description: "组说明",
      childCount: 0,
      userCount: 237,
      assetCount: 0,
      hasVisibleChildren: false,
    };
    const meta = {
      email: "org@example.org",
      description: "组织说明",
      owners: [user, { type: "team", name: "运营组" }],
      domains: [],
      subscription: "订阅值",
      userCount: 237,
    };
    vi.stubGlobal("fetch", async (req: Request) => {
      const path = new URL(req.url).pathname;
      if (path.endsWith("/organization"))
        return Response.json({ ...meta, name: "总公司" });
      if (path.endsWith("/teams"))
        return Response.json({
          items: [
            node,
            {
              ...node,
              team: { id: "b", name: "乙部门" },
              path: ["b"],
              teamType: "Department",
              childCount: undefined,
              assetCount: undefined,
            },
          ],
        });
      if (path.endsWith("/a"))
        return Response.json({
          ...meta,
          node,
          description: "团队说明",
          defaultRoles: ready([]),
        });
      if (path.endsWith("/assets"))
        return Response.json({ state: "unverified" });
      return Response.json({ items: [] });
    });
    render(
      <MembersAdapter
        {...props}
        signal={signal}
        access={{ ...visible, memberUsers: users ? "visible" : "denied" }}
      />,
    );
    expect(!!screen.queryByRole("button", { name: "管理员" })).toBe(users);
    fireEvent.click(screen.getByRole("button", { name: "团队" }));
    await screen.findByText("总公司");
    const overview = screen.getByRole("region", { name: "组织概览" });
    for (const text of [
      "组织说明",
      "运营组",
      "org@example.org",
      "订阅值",
      "域无",
    ])
      expect(overview).toHaveTextContent(text);
    const table = await screen.findByRole("table");
    expect(table).toHaveTextContent(
      users ? "Group02370组说明" : "Group00组说明",
    );
    expect(table).toHaveTextContent("Department未核实");
    fireEvent.click(screen.getByRole("button", { name: "甲组" }));
    await screen.findByText("团队说明");
    expect(screen.queryByRole("region", { name: "组织概览" })).toBeNull();
    expect(screen.queryByRole("table", { name: "团队列表" })).toBeNull();
    for (const el of [overview, screen.getByRole("article")]) {
      expect(el.textContent?.includes("艾丽")).toBe(users);
      expect(el.textContent?.includes("237")).toBe(users);
    }
    expect(overview.textContent?.includes("可见用户数")).toBe(users);
    expect(table.textContent?.includes("237")).toBe(users);
  },
);
