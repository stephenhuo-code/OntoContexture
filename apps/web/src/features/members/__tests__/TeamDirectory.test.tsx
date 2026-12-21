import { invalidateMemberDetails } from "../index";
import { MembersAdapter } from "../MembersSection";
import { afterEach, expect, it, vi } from "vitest";
import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { TeamDirectory } from "../TeamDirectory";
afterEach(() => vi.unstubAllGlobals());
function node(...path: string[]) {
  const id = path.at(-1)!;
  return {
    team: { name: "团队" + id, id, type: "team" },
    teamType: "Department",
    path,
    hasVisibleChildren: id !== "c",
  };
}
function fixture() {
  const calls: URL[] = [];
  vi.stubGlobal("fetch", async (req: Request) => {
    const url = new URL(req.url);
    calls.push(url);
    if (url.pathname.endsWith("/organization")) return Response.json({});
    const p = url.searchParams;
    const parent = p.get("parentPath");
    if (url.pathname.endsWith("/teams"))
      return Response.json(
        parent
          ? { items: [node(parent, "c")] }
          : p.has("after")
            ? { items: [node("b")] }
            : { items: [node("a")], next: "two" },
      );
    if (url.pathname.endsWith("/b"))
      return Response.json({
        node: node("b"),
        defaultRoles: { state: "ready", value: [] },
      });
    if (url.pathname.endsWith("/c"))
      return Response.json({
        node: node(p.get("path")?.split(",")[0] ?? "a", "c"),
        defaultRoles: { state: "ready", value: [] },
      });
    if (url.pathname.endsWith("/users"))
      return Response.json(
        p.has("after")
          ? { items: [{ user: { id: "2", name: "乙用户" } }] }
          : { items: [{ user: { id: "1", name: "甲用户" } }], next: "next" },
      );
    throw Error("unexpected");
  });
  return calls;
}
async function click(name: string) {
  fireEvent.click(await screen.findByRole("button", { name }));
}
it("keeps expansions separate for a shared child and pages its visible users on the selected path", async () => {
  const calls = fixture(),
    open = vi.fn();
  render(<TeamDirectory users openMember={open} />);
  await click("展开团队a");
  await click("加载更多团队");
  await click("展开团队b");
  await waitFor(() => expect(screen.getAllByText("团队c")).toHaveLength(2));
  await click("收起团队a");
  await click("团队c");
  await click("下一页");
  fireEvent.click(await screen.findByText("乙用户"));
  expect(open).toHaveBeenCalledWith("2");
  await click("上一页");
  expect(await screen.findByText("甲用户")).toBeVisible();
  expect(
    calls
      .filter((u) => u.pathname.endsWith("/users"))
      .map((u) => u.searchParams.get("path")),
  ).toEqual(["b,c", "b,c", "b,c"]);
});
it("locates an ID using its authorized path without reading users for team-only access", async () => {
  const calls = fixture();
  render(
    <TeamDirectory users={false} initialTeamId="c" openMember={vi.fn()} />,
  );
  expect(await screen.findByRole("heading", { name: "团队c" })).toBeVisible();
  expect(screen.queryByRole("navigation", { name: "团队树" })).toBeNull();
  expect(await screen.findByText("未设置")).toBeVisible();
  expect(screen.getByText("部门 · Department")).toBeVisible();
  expect(calls.some((u) => u.pathname.endsWith("/users"))).toBe(false);
  expect(calls.some((u) => u.searchParams.get("path") === "a,c")).toBe(true);
});

it("replays loaded tree pages and the current member page on return without saving rows", async () => {
  fixture();
  const remember = vi.fn();
  const props = {
    remember,
    epoch: 2,
    target: { section: "members" },
    access: { memberUsers: "visible", memberTeams: "visible" },
    openMember: vi.fn(),
    back: vi.fn(),
    pushLayer: () => () => {},
    signal: new AbortController().signal,
  } as const;
  const { unmount } = render(<MembersAdapter {...props} />);
  fireEvent.click(screen.getByRole("button", { name: "团队" }));
  await click("加载更多团队");
  await click("展开团队b");
  fireEvent.change(screen.getByRole("searchbox"), {
    target: { value: "团队c" },
  });
  await click("团队c");
  await click("下一页");
  fireEvent.click(await screen.findByText("乙用户"));
  const restored = remember.mock.calls.at(-1)?.[0];
  expect(JSON.stringify(restored)).not.toContain("乙用户");
  unmount();
  render(<MembersAdapter {...props} epoch={3} restored={restored} />);
  expect(screen.queryByRole("searchbox")).toBeNull();
  expect(await screen.findByRole("heading", { name: "团队c" })).toBeVisible();
  expect(screen.queryByRole("navigation", { name: "团队树" })).toBeNull();
  expect(await screen.findByText("乙用户")).toBeVisible();
  expect(screen.getByText("乙用户").closest("button")).toHaveFocus();
  await click("组织");
  expect(screen.getByRole("searchbox")).toHaveValue("团队c");
  expect(await screen.findByRole("button", { name: "团队c" })).toHaveFocus();
  expect(screen.getByRole("button", { name: "收起团队b" })).toHaveAttribute(
    "aria-expanded",
    "true",
  );
});

it("removes a stale team selection if the exact path is no longer accessible", async () => {
  const save = vi.fn();
  vi.stubGlobal("fetch", async (request: Request) =>
    new URL(request.url).pathname.endsWith("/organization")
      ? Response.json({})
      : new URL(request.url).pathname.endsWith("/teams")
        ? Response.json({ items: [node("c")] })
        : Response.json(
            { message: "gone", code: "upstream.not_found" },
            { status: 404 },
          ),
  );
  render(<TeamDirectory save={save} users={false} openMember={vi.fn()} />);
  await click("团队c");
  expect(await screen.findByRole("alert")).toHaveTextContent("不可用");
  await waitFor(() =>
    expect(save.mock.calls.at(-1)?.[0].selection).toBeUndefined(),
  );
  expect(screen.getByRole("button", { name: "团队c" })).not.toHaveAttribute(
    "aria-current",
    "true",
  );
});
it("protects an open owner summary when membership access is withdrawn during pagination", async () => {
  const g = { ...node("c"), teamType: "Group", userCount: 237 };
  const asset = { id: "t", name: "组资产一", fqn: "db.t", entityType: "table" };
  const calls: string[] = [];
  vi.stubGlobal("fetch", async (request: Request) => {
    const u = new URL(request.url);
    calls.push(u.pathname);
    if (u.pathname.endsWith("/organization"))
      return Response.json({
        userCount: 237,
        owners: [{ name: "组织负责人", type: "user" }],
      });
    if (u.pathname.endsWith("/teams")) return Response.json({ items: [g] });
    if (u.pathname.endsWith("/c"))
      return Response.json({
        node: g,
        defaultRoles: { state: "unavailable" },
        defaultPersona: {
          state: "ready",
          value: { name: "key", displayName: "相同", disambiguate: true },
        },
      });
    if (u.pathname.endsWith("/users"))
      return u.searchParams.has("after")
        ? Response.json(
            { code: "auth.om_forbidden", message: "restricted" },
            { status: 403 },
          )
        : Response.json({
            items: [{ user: { id: "u", name: "组内用户" } }],
            next: "two",
          });
    if (u.pathname.endsWith("/assets"))
      return Response.json({ state: "ready", items: [asset] });
    return Response.json({
      asset,
      domains: { state: "denied" },
      teams: { state: "ready", value: [] },
      users: { state: "ready", value: [{ name: "个人负责人姓名" }] },
    });
  });
  render(<TeamDirectory users openMember={vi.fn()} />);
  await click("团队c");
  expect(await screen.findByText("相同（key）")).toBeVisible();
  expect(screen.getByText("加载失败，重试")).toBeVisible();
  expect(screen.getByRole("tab", { name: "用户" })).toHaveAttribute(
    "aria-selected",
    "true",
  );
  expect(screen.getByRole("table", { name: "团队用户" })).toBeVisible();
  expect(calls.some((path) => path.endsWith("/assets"))).toBe(false);
  fireEvent.click(screen.getByRole("tab", { name: "资产" }));
  const assetButton = (await screen.findByText("组资产一")).closest("button")!;
  fireEvent.click(assetButton);
  expect(await screen.findByText("个人负责人姓名")).toBeVisible();
  fireEvent.keyDown(screen.getByText("关闭摘要"), { key: "Escape" });
  expect(screen.queryByText("个人负责人姓名")).toBeNull();
  expect(assetButton).toHaveFocus();
  fireEvent.click(screen.getByRole("tab", { name: "用户" }));
  await click("下一页");
  expect(await screen.findByRole("alert")).toHaveTextContent("访问受限");
  await waitFor(() => expect(screen.queryByText("个人负责人姓名")).toBeNull());
  expect(screen.queryByText("组内用户")).toBeNull();
  expect(screen.queryByText("组织负责人")).toBeNull();
  expect(screen.queryAllByText("237")).toHaveLength(0);
  expect(screen.getByText("相同（key）")).toBeVisible();
  expect(calls.filter((p) => p.endsWith("/users"))).toHaveLength(3);
});
it("locates a team behind the first page without reading unrelated siblings", async () => {
  const calls: URL[] = [];
  vi.stubGlobal("fetch", async (req: Request) => {
    const url = new URL(req.url);
    calls.push(url);
    if (url.pathname.endsWith("/organization")) return Response.json({});
    const p = url.searchParams;
    if (url.pathname.endsWith("/c"))
      return Response.json({
        node: node("b", "c"),
        defaultRoles: { state: "ready", value: [] },
      });
    if (p.has("parentPath"))
      return Response.json({ items: [node("b", "c")], next: "extra-child" });
    return Response.json(
      p.has("after")
        ? { items: [node("b")], next: "extra-root" }
        : { items: [node("a")], next: "second" },
    );
  });
  render(
    <TeamDirectory initialTeamId="c" users={false} openMember={vi.fn()} />,
  );
  await screen.findByRole("heading", { name: "团队c" });
  await click("组织");
  expect(await screen.findByRole("button", { name: "团队c" })).toHaveFocus();
  expect(
    calls
      .filter((u) => u.searchParams.has("after"))
      .map((u) => u.searchParams.get("after")),
  ).toEqual(["second"]);
  expect(
    calls
      .filter((u) => u.searchParams.has("parentPath"))
      .map((u) => u.searchParams.get("parentPath")),
  ).toEqual(["b"]);
});

it("refreshes only the active team roster preserving path and cursor", async () => {
  const calls = fixture();
  render(<TeamDirectory epoch={8} users openMember={vi.fn()} />);
  await click("展开团队a");
  await click("团队c");
  await click("下一页");
  await screen.findByText("乙用户");
  const previous = calls.slice();
  await act(() => invalidateMemberDetails(8, ["1"]));
  expect(calls.map(String)).toEqual([...previous, previous.at(-1)].map(String));
  expect(screen.getByText("乙用户")).toBeVisible();
});

it("navigates only through the selected visible parents and restores the list on Escape", async () => {
  const calls = fixture();
  render(<TeamDirectory users openMember={vi.fn()} />);
  await click("加载更多团队");
  await click("展开团队b");
  await click("团队c");
  expect(await screen.findByRole("heading", { name: "团队c" })).toHaveFocus();
  expect(screen.queryByRole("button", { name: "团队a" })).toBeNull();
  expect(screen.queryByRole("button", { name: "团队c" })).toBeNull();
  await click("团队b");
  expect(await screen.findByRole("heading", { name: "团队b" })).toHaveFocus();
  expect(
    calls.some(
      (url) =>
        url.pathname.endsWith("/b") && url.searchParams.get("path") === "b",
    ),
  ).toBe(true);
  fireEvent.keyDown(screen.getByRole("button", { name: "组织" }), {
    key: "Escape",
  });
  expect(await screen.findByRole("button", { name: "团队b" })).toHaveFocus();
});
