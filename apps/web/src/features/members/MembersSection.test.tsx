import { act, fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi, afterEach } from "vitest";
import { MembersAdapter } from "./index";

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
it("prefers users and clears the previous tab, including on abort", async () => {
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
  const input = screen.getByRole("searchbox");
  fireEvent.change(input, { target: { value: "secret" } });
  fireEvent.click(screen.getByRole("tab", { name: "团队" }));
  expect(screen.queryByRole("searchbox")).toBeNull();
  fireEvent.click(screen.getByRole("tab", { name: "用户" }));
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
  fireEvent.click(await screen.findByRole("button", { name: "甲组" }));
  expect(await screen.findByText("默认角色")).toBeInTheDocument();
  expect(await screen.findByText("暂时无法核实团队资产")).toBeInTheDocument();
  expect(screen.queryByText(/^成员/, { selector: "h3" })).toBeNull();
  expect(fetch.mock.calls.some(([r]) => r.url.includes("/users"))).toBe(false);
});
