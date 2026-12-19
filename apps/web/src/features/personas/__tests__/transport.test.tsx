import { MemoryRouter } from "react-router";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { personaClient } from "../api";
import { createPersonasAdapter, PersonasAdapter } from "../PersonasSection";
import {
  MemberCandidateList,
  MemberDirectory,
  MemberDetailDialog,
} from "../../members";

vi.mock("../../../shell/settings/SettingsHost", () => ({
  useCapabilities: () => ({ memberUsers: "visible" }),
}));
vi.mock("../../../shell/ShellSessionProvider", () => ({
  useShellSession: () => ({ session: { isAdmin: false } }),
}));
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
const id = "274df593-e8d2-4e05-a75e-6d7c4d2c1c03";
const user = {
  id: "374df593-e8d2-4e05-a75e-6d7c4d2c1c03",
  name: "alice",
  type: "user" as const,
};
const detail = {
  id,
  name: "fixed",
  systemDefault: false,
  baseline: "v1",
  canEdit: true,
  canManageMembers: true,
  directMembers: [user],
  directCount: 1,
};
const success = {
  id,
  outcome: { status: "completed" },
  verification: "verified",
};
const root = "/bff/v1/personas";
const refresh = vi.fn(async () => {});
function host() {
  refresh.mockClear();
  return {
    target: { section: "personas", personaId: id },
    epoch: 5,
    signal: new AbortController().signal,
    open: vi.fn(),
    back: vi.fn(),
    remember: vi.fn(),
    openMember: vi.fn(),
    refreshPersonas: refresh,
  };
}
function serve(...responses: unknown[]) {
  const fetch = vi.fn(async (_: Request) => {
    const data = responses.shift();
    return data instanceof Response ? data : Response.json(data);
  });
  vi.stubGlobal("fetch", fetch);
  return fetch;
}
const edit = {
  kind: "edit" as const,
  id,
  body: { baseline: "v1", description: null },
};
const create = { kind: "create" as const, body: { name: "new" } };
const members = {
  kind: "members" as const,
  id,
  body: { baseline: "v1", add: [], remove: [{ id: user.id, type: user.type }] },
};
const change = { baseline: "v1", expectedId: null, targetId: id };
it("blocks all transport without path approval, including a forged readable detail", async () => {
  const fetch = serve(detail);
  const props = host();
  render(<PersonasAdapter {...props} />);
  expect(await screen.findByText("编辑")).toBeDisabled();
  expect(screen.getByText("管理成员")).toBeDisabled();
  expect(screen.getByText("设为默认")).toBeDisabled();
  const client = personaClient(refresh, []);
  for (const command of [create, edit, members])
    await expect(client.write(command, props.signal)).rejects.toMatchObject({
      status: 503,
    });
  await expect(
    client.changeDefault(change, props.signal),
  ).rejects.toMatchObject({ status: 503 });
  expect(fetch).toHaveBeenCalledOnce();
});
it("binds each approved command to same-origin generated methods, never forwards baseline as a header", async () => {
  const fetch = serve(success, success, success, success, success);
  const { signal } = host();
  const client = personaClient(refresh, [
    "create",
    "edit",
    "members",
    "default",
  ]);
  const withMembers = {
    ...create,
    body: { ...create.body, directMembers: members.body.remove },
  };
  await expect(client.write(withMembers, signal)).rejects.toMatchObject({
    status: 503,
  });
  await personaClient(refresh, ["create", "createWithMembers"]).write(
    withMembers,
    signal,
  );
  for (const command of [create, edit, members])
    await client.write(command, signal);
  await client.changeDefault(change, signal);
  expect(
    await Promise.all(
      fetch.mock.calls.map(async ([r]) => [
        r.credentials,
        r.headers.get("if-match"),
        r.method,
        new URL(r.url).pathname,
        await r.json(),
      ]),
    ),
  ).toEqual([
    ["same-origin", null, "POST", root, withMembers.body],
    ["same-origin", null, "POST", root, create.body],
    ["same-origin", null, "PATCH", root + "/" + id, edit.body],
    [
      "same-origin",
      null,
      "PATCH",
      root + "/" + id + "/direct-members",
      members.body,
    ],
    ["same-origin", null, "PUT", root + "/system-default", change],
  ]);
});
it("rejects mismatched results, impossible statuses and late bodies without replay", async () => {
  const ctrl = new AbortController();
  const client = personaClient(refresh, ["edit"]);
  const fetch = serve(
    { ...success, id: user.id },
    { ...success, outcome: { status: "pending_approval" } },
    { ...success, verification: "deferred" },
    Response.json(success, { status: 202 }),
    success,
  );
  for (let i = 0; i < 4; i++)
    await expect(client.write(edit, ctrl.signal)).rejects.toMatchObject({
      status: 502,
    });
  const pending = client.write(edit, ctrl.signal);
  ctrl.abort();
  await expect(pending).rejects.toMatchObject({ name: "AbortError" });
  await expect(client.write(edit, ctrl.signal)).rejects.toMatchObject({
    name: "AbortError",
  });
  expect(fetch).toHaveBeenCalledTimes(5);
});
it.each([
  [
    {
      outcome: { status: "pending_approval", changeRequestId: id },
      verification: "deferred",
    },
    "修改已提交，等待审批",
  ],
  [
    {
      outcome: { status: "in_progress", jobId: "task" },
      verification: "deferred",
    },
    "正在后台处理",
  ],
  [{ ...success, verification: "unverified" }, "结果未核实"],
  [
    Response.json(
      { code: "om.conditional_write_unavailable", message: "disabled" },
      { status: 503 },
    ),
    "安全写入",
  ],
  [Response.json({}, { status: 504 }), "结果未核实"],
] as const)(
  "keeps feedback for %o without refreshing or replaying",
  async (reply, message) => {
    const fetch = serve(detail, reply);
    const Adapter = createPersonasAdapter(personaClient(refresh, ["edit"]));
    render(
      <MemoryRouter>
        <Adapter {...host()} />
      </MemoryRouter>,
    );
    fireEvent.click(await screen.findByText("编辑"));
    fireEvent.change(screen.getByLabelText("描述"), {
      target: { value: "new" },
    });
    fireEvent.click(screen.getByText("保存"));
    await screen.findByText(new RegExp(message));
    expect(screen.getByText("保存")).toBeDisabled();
    expect(refresh).not.toHaveBeenCalled();
    expect(fetch).toHaveBeenCalledTimes(2);
  },
);
it("re-reads current default after a stale cancellation without converting it into a set", async () => {
  const fetch = serve(
    { ...detail, systemDefault: true },
    { current: detail, baseline: "v1", canChange: true },
    Response.json({}, { status: 409 }),
    {
      current: { id: user.id, name: "latest" },
      baseline: "v2",
      canChange: true,
    },
  );
  const Adapter = createPersonasAdapter(personaClient(refresh, ["default"]));
  render(
    <MemoryRouter>
      <Adapter {...host()} />
    </MemoryRouter>,
  );
  expect(await screen.findByText("编辑")).toBeDisabled();
  fireEvent.click(screen.getByText("取消默认"));
  fireEvent.click(await screen.findByText("确认"));
  await screen.findByText(/最新系统默认：latest/);
  expect(screen.queryByText("确认")).toBeNull();
  expect(await fetch.mock.calls[2][0].json()).toEqual({
    baseline: "v1",
    expectedId: id,
    targetId: null,
  });
  expect(fetch).toHaveBeenCalledTimes(4);
  expect(refresh).not.toHaveBeenCalled();
});
it("refreshes live 047 lists, candidate and detail, holdings and 046 after verified removal", async () => {
  let removed = false;
  const ready = (value: unknown) => ({ state: "ready", value });
  const fetch = vi.fn(async (r: Request) => {
    const path = new URL(r.url).pathname;
    if (r.method === "PATCH") {
      removed = true;
      return Response.json(success);
    }
    if (path === root + "/" + id)
      return Response.json(
        removed ? { ...detail, directMembers: [], directCount: 0 } : detail,
      );
    if (path.endsWith(user.id))
      return Response.json({
        user,
        teams: ready([]),
        roles: ready({ direct: [], inherited: [] }),
        personas: ready({
          direct: [{ id, name: removed ? "最新引用" : "旧引用" }],
          inherited: [],
        }),
      });
    return Response.json({
      items: [{ user: { ...user, name: removed ? "latest" : "before" } }],
    });
  });
  vi.stubGlobal("fetch", fetch);
  const Adapter = createPersonasAdapter(personaClient(refresh, ["members"]));
  const props = host();
  render(<Adapter {...props} />);
  fireEvent.click(await screen.findByText("管理成员"));
  fireEvent.click(await screen.findByRole("checkbox"));
  render(
    <>
      <MemberDirectory epoch={5} openMember={vi.fn()} />
      <MemberCandidateList epoch={5} selected={[]} onChange={vi.fn()} />
      <MemberDetailDialog epoch={5} userId={user.id} onClose={vi.fn()} />
    </>,
  );
  await screen.findByText("旧引用");
  await waitFor(() => expect(screen.getAllByText("before")).toHaveLength(3));
  fireEvent.click(screen.getByText("保存"));
  await screen.findByText("暂无直接成员");
  expect(screen.getAllByText("latest")).toHaveLength(2);
  expect(screen.getByText("最新引用")).toBeVisible();
  expect(refresh).toHaveBeenCalledOnce();
  expect(fetch.mock.calls.filter(([r]) => r.method === "PATCH")).toHaveLength(
    1,
  );
});
