import { afterEach, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { TeamAssets } from "./TeamAssets";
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
