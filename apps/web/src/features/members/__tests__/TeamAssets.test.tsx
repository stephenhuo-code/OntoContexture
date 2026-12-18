import { afterEach, expect, it, vi } from "vitest";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { TeamAssets } from "../TeamAssets";
afterEach(() => vi.unstubAllGlobals());
it("keeps unknown separate from empty and rechecks when the domain changes", async () => {
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(Response.json({ state: "unverified" }))
    .mockResolvedValueOnce(Response.json({ state: "ready", items: [] }))
    .mockResolvedValueOnce(
      Response.json({
        state: "ready",
        items: [{ name: "表一", fqn: "db.t", id: "x", entityType: "table" }],
      }),
    );
  vi.stubGlobal("fetch", fetch);
  const node = {
    team: { id: "g", name: "G", type: "team" as const },
    teamType: "Group" as const,
    path: ["p", "g"],
    hasVisibleChildren: false,
  };
  const { rerender } = render(
    <TeamAssets users={false} node={node} domainFqn="D" />,
  );
  expect(await screen.findByText("暂时无法核实团队资产")).toBeInTheDocument();
  expect(new URL(fetch.mock.calls[0][0].url).searchParams.get("path")).toBe(
    "p,g",
  );
  fireEvent.click(screen.getByText("重试"));
  expect(await screen.findByText("当前范围内暂无可见资产")).toBeInTheDocument();
  rerender(<TeamAssets users={false} node={node} domainFqn="D2" />);
  expect(await screen.findByText("表一")).toBeInTheDocument();
  expect(screen.queryByText("关注")).toBeNull();
});

const group = {
  team: { type: "team" as const, id: "g", name: "G" },
  path: ["g"],
  teamType: "Group" as const,
  hasVisibleChildren: false,
};
const asset = { id: "id1", name: "受控表", entityType: "table", fqn: "db.x" };
it("hides personal owners and drops earlier pages and summary if access is revoked", async () => {
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(
      Response.json({ state: "ready", items: [asset], next: "next" }),
    )
    .mockResolvedValueOnce(
      Response.json({
        asset,
        users: { state: "ready", value: [{ name: "不可见" }] },
        teams: { state: "denied" },
        domains: { state: "failed" },
      }),
    )
    .mockResolvedValueOnce(
      Response.json({
        asset,
        teams: { state: "ready", value: [] },
        domains: { state: "ready", value: [{ name: "领域名" }] },
      }),
    )
    .mockResolvedValueOnce(
      Response.json(
        { code: "auth.om_forbidden", message: "denied" },
        { status: 403 },
      ),
    )
    .mockResolvedValueOnce(Response.json({ state: "ready", items: [] }));
  vi.stubGlobal("fetch", fetch);
  const { rerender } = render(
    <TeamAssets node={{ ...group, teamType: "Department" }} users={false} />,
  );
  expect(fetch).not.toHaveBeenCalled();
  rerender(<TeamAssets node={group} users={false} />);
  fireEvent.click(await screen.findByText("受控表"));
  expect(await screen.findByText("访问受限")).toBeVisible();
  expect(screen.queryByText("不可见")).toBeNull();
  fireEvent.click(screen.getByText("加载失败，重试"));
  expect(await screen.findByText("领域名")).toBeVisible();
  fireEvent.click(screen.getByText("加载更多资产"));
  expect(await screen.findByRole("alert")).toHaveTextContent("访问受限");
  expect(screen.queryAllByText("受控表")).toHaveLength(0);
  expect(screen.queryByText("领域名")).toBeNull();
  fireEvent.click(screen.getByText("重试"));
  expect(await screen.findByText("当前范围内暂无可见资产")).toBeVisible();
  expect(new URL(fetch.mock.calls[4][0].url).searchParams.has("after")).toBe(
    false,
  );
});

it("keeps granted pages after a transient fault and ignores late data after a domain change", async () => {
  let finish!: (r: Response) => void;
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(
      Response.json({ state: "ready", items: [asset], next: "more" }),
    )
    .mockResolvedValueOnce(
      Response.json(
        { code: "members.unavailable", message: "fault" },
        { status: 503 },
      ),
    )
    .mockReturnValueOnce(new Promise<Response>((r) => (finish = r)))
    .mockResolvedValueOnce(Response.json({ state: "ready", items: [] }));
  vi.stubGlobal("fetch", fetch);
  const view = render(<TeamAssets users node={group} domainFqn="A" />);
  fireEvent.click(await screen.findByText("加载更多资产"));
  expect(await screen.findByRole("alert")).toHaveTextContent("加载失败");
  expect(screen.getByText("受控表")).toBeVisible();
  fireEvent.click(screen.getByText("重试"));
  view.rerender(<TeamAssets users node={group} domainFqn="B" />);
  expect(await screen.findByText("当前范围内暂无可见资产")).toBeVisible();
  await act(async () =>
    finish(Response.json({ state: "ready", items: [asset] })),
  );
  expect(screen.queryByText("受控表")).toBeNull();
  expect(fetch.mock.calls[2][0].signal.aborted).toBe(true);
});
