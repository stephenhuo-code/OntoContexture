import { afterEach, expect, it, vi } from "vitest";
import { loadPage, loadPersona, verificationMessage } from "../api";

afterEach(() => vi.unstubAllGlobals());
it("requests only the same-origin management page, passing opaque cursors unchanged", async () => {
  const page = { items: [], canCreate: false, canCreateWithMembers: false };
  const fetch = vi.fn(async (_: Request) => Response.json(page));
  vi.stubGlobal("fetch", fetch);
  await expect(
    loadPage("产品", "x+/=", new AbortController().signal),
  ).resolves.toEqual(page);
  const req = fetch.mock.calls[0][0];
  const url = new URL(req.url);
  expect(url.pathname).toBe("/bff/v1/personas");
  expect(url.searchParams.get("after")).toBe("x+/=");
  expect(url.searchParams.get("q")).toBe("产品");
  expect(req.credentials).toBe("same-origin");
  expect(req.cache).toBe("no-store");
});
it("discards a late body even if fetch ignored abort", async () => {
  const ctrl = new AbortController();
  vi.stubGlobal("fetch", async () => {
    ctrl.abort();
    return Response.json({ id: "old" });
  });
  await expect(loadPersona("old", ctrl.signal)).rejects.toMatchObject({
    name: "AbortError",
  });
});
it("preserves HTTP status and trace, never invents empty data", async () => {
  vi.stubGlobal("fetch", async () =>
    Response.json(
      { code: "auth.om_forbidden", message: "拒绝", trace_id: "t" },
      { status: 403 },
    ),
  );
  await expect(
    loadPage("", undefined, new AbortController().signal),
  ).rejects.toMatchObject({ status: 403, error: { trace_id: "t" } });
});
it("only confirms a completed and verified mutation", () => {
  expect(verificationMessage("completed", "verified")).toBe("已生效");
  expect(verificationMessage("completed", "unverified")).toContain("核实");
  expect(verificationMessage("pending_approval", "deferred")).toContain("审批");
  expect(verificationMessage("in_progress", "deferred")).toContain("处理中");
});

it("never reports verification when the server returns an unknown status", () => {
  const { status } = JSON.parse('{"status":"other"}');
  expect(verificationMessage(status, "verified")).toContain("未核实");
});

it.each([
  { items: null },
  {
    items: [
      { id: "p", name: "A" },
      { id: "p", name: "A" },
    ],
  },
  { items: [], next: "stuck" },
  { items: [], next: "" },
])(
  "rejects incomplete management pages and a non-advancing cursor",
  async (partial) => {
    vi.stubGlobal("fetch", async () =>
      Response.json({
        canCreate: false,
        canCreateWithMembers: false,
        ...partial,
      }),
    );
    await expect(
      loadPage("", "stuck", new AbortController().signal),
    ).rejects.toMatchObject({ status: 502 });
  },
);

it("fails closed for non-boolean grants without discarding readable metadata", async () => {
  vi.stubGlobal("fetch", async () =>
    Response.json({ items: [], canCreate: "false", canCreateWithMembers: 1 }),
  );
  expect(await loadPage("", undefined, new AbortController().signal)).toEqual({
    items: [],
    canCreate: false,
    canCreateWithMembers: false,
  });
});

it.each([
  undefined,
  {},
  [{ type: "team", id: "a", name: "wrong" }],
  [{ type: "user", id: "a", name: "alice" }],
])(
  "does not expose a partial or invalid member list",
  async (directMembers) => {
    vi.stubGlobal("fetch", async () =>
      Response.json({
        id: "p",
        name: "fixed",
        directCount: 2,
        directMembers,
        canEdit: "false",
        canManageMembers: true,
        baseline: "old",
      }),
    );
    expect(await loadPersona("p", new AbortController().signal)).toMatchObject({
      id: "p",
      name: "fixed",
      canEdit: false,
      canManageMembers: false,
      directMembers: null,
      directCount: null,
    });
  },
);

it("rejects a different target and hides conflicting names for one user id", async () => {
  const persona = {
    id: "p",
    name: "fixed",
    baseline: "v",
    canManageMembers: true,
    directCount: 2,
    directMembers: ["alice", "other"].map((name) => ({
      type: "user",
      id: "u",
      name,
    })),
  };
  vi.stubGlobal("fetch", async () => Response.json(persona));
  await expect(
    loadPersona("another", new AbortController().signal),
  ).rejects.toMatchObject({ status: 502 });
  await expect(
    loadPersona("p", new AbortController().signal),
  ).resolves.toMatchObject({
    directMembers: null,
    directCount: null,
    canManageMembers: false,
  });
});
