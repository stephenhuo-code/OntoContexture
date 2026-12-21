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
  type: "persona",
  nameCollision: false,
  displayName: null,
  description: null,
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
      current: { ...detail, id: user.id, name: "latest" },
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
  const Adapter = createPersonasAdapter(undefined, ["members"]);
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
it.each([
  { ...success, id: undefined },
  { ...success, type: "user" },
  { ...success, error: "failed" },
  { ...success, outcome: { status: "completed", jobId: "still-running" } },
  { ...success, outcome: { status: "completed", message: 123 } },
  { ...success, outcome: { status: "completed", pendingChangeCount: 2 } },
  { ...success, outcome: { status: "completed", changeRequestId: user.id } },
  {
    ...success,
    outcome: { status: "pending_approval", changeRequestId: false },
    verification: "deferred",
  },
  {
    ...success,
    outcome: { status: "in_progress", jobId: 42 },
    verification: "deferred",
  },
  { ...success, outcome: { status: "other" } },
  { ...success, verification: true },
])("refuses ambiguous mutation envelopes %o", async (reply) => {
  const fetch = serve(reply);
  await expect(
    personaClient(refresh, ["edit"]).write(edit, host().signal),
  ).rejects.toMatchObject({ status: 502 });
  expect(fetch).toHaveBeenCalledOnce();
});
it.each([401, 403])(
  "clears restricted fields after %i without replay",
  async (status) => {
    const fetch = serve(detail, Response.json({}, { status }));
    const Adapter = createPersonasAdapter(personaClient(refresh, ["edit"]));
    render(<Adapter {...host()} />);
    fireEvent.click(await screen.findByText("编辑"));
    fireEvent.change(screen.getByLabelText("描述"), {
      target: { value: "private" },
    });
    fireEvent.click(screen.getByText("保存"));
    await screen.findByRole("alert");
    expect(screen.queryByDisplayValue("private")).toBeNull();
    expect(screen.queryByDisplayValue("fixed")).toBeNull();
    expect(fetch).toHaveBeenCalledTimes(2);
  },
);
it.each([
  { baseline: " " },
  { baseline: 2 },
  { current: { ...detail, type: "user", id: user.id } },
  { current: { ...detail, id: user.id, nameCollision: "false" } },
])("never confirms unknown default state %o", async (bad) => {
  const fetch = serve(detail, {
    canChange: true,
    current: null,
    baseline: "v",
    ...bad,
  });
  const Adapter = createPersonasAdapter(personaClient(refresh, ["default"]));
  render(<Adapter {...host()} />);
  fireEvent.click(await screen.findByText("设为默认"));
  await screen.findByRole("alert");
  expect(screen.queryByText("确认")).toBeNull();
  expect(fetch).toHaveBeenCalledTimes(2);
});
it("resets the closed directory cursor and returns to fresh data after a verified creation", async () => {
  const props = host();
  const fetch = serve(
    { items: [], canCreate: true, canCreateWithMembers: false },
    success,
  );
  const Adapter = createPersonasAdapter(undefined, ["create"]);
  render(
    <Adapter
      {...props}
      target={{ section: "personas" }}
      restored={{ q: "old", cursors: ["old-cursor"] }}
    />,
  );
  await screen.findByText("未找到匹配的 Persona");
  fireEvent.click(screen.getByText("新建 Persona"));
  fireEvent.change(screen.getByLabelText("名称（必填）"), {
    target: { value: "new" },
  });
  fireEvent.click(screen.getByText("创建"));
  await waitFor(() =>
    expect(props.open).toHaveBeenCalledWith({
      section: "personas",
      personaId: id,
    }),
  );
  expect(props.remember).toHaveBeenCalledWith({ q: "old", cursors: [] });
  expect(refresh).toHaveBeenCalledWith(expect.any(AbortSignal));
  expect(fetch).toHaveBeenCalledTimes(2);
});
it("re-reads the detail on write denial without displaying the old default", async () => {
  const fetch = serve(
    detail,
    { canChange: true, current: null, baseline: "v" },
    Response.json({}, { status: 403 }),
    Response.json({}, { status: 403 }),
  );
  const Adapter = createPersonasAdapter(personaClient(refresh, ["default"]));
  render(<Adapter {...host()} />);
  fireEvent.click(await screen.findByText("设为默认"));
  fireEvent.click(await screen.findByText("确认"));
  expect(await screen.findByRole("alert")).toHaveTextContent("无权");
  fireEvent.click(screen.getByText("返回详情"));
  await screen.findByText("无权查看 Persona");
  expect(fetch).toHaveBeenCalledTimes(4);
});

it.each([
  { type: "user" },
  { type: undefined },
  { name: 42 },
  { description: { value: "secret" } },
  { nameCollision: "false" },
  { systemDefault: "false" },
])(
  "rejects malformed management targets before activating write controls %o",
  async (bad) => {
    const fetch = serve({ ...detail, ...bad });
    const Adapter = createPersonasAdapter(undefined, [
      "edit",
      "members",
      "default",
    ]);
    render(<Adapter {...host()} />);
    await screen.findByText("未加载完整，请重试");
    expect(screen.queryByText("编辑")).toBeNull();
    expect(fetch).toHaveBeenCalledOnce();
  },
);
it.each([false, undefined, "true"])(
  "never sends PUT when the latest permission is %o",
  async (canChange) => {
    const fetch = serve(detail, { canChange, current: null, baseline: "v1" });
    const Adapter = createPersonasAdapter(undefined, ["default"]);
    render(<Adapter {...host()} />);
    fireEvent.click(await screen.findByText("设为默认"));
    await screen.findByRole("alert");
    expect(screen.queryByText("确认")).toBeNull();
    expect(fetch.mock.calls.map(([r]) => r.method)).toEqual(["GET", "GET"]);
  },
);
it("requires confirmation of a replacement with the latest baseline and refreshes only after verification", async () => {
  const previous = { ...detail, id: user.id, name: "other" };
  const fetch = serve(
    detail,
    { canChange: true, current: null, baseline: "v1" },
    Response.json({}, { status: 409 }),
    { canChange: true, current: previous, baseline: "v2" },
    success,
    { ...detail, systemDefault: true },
  );
  const Adapter = createPersonasAdapter(undefined, ["default"]);
  render(<Adapter {...host()} />);
  fireEvent.click(await screen.findByText("设为默认"));
  fireEvent.click(await screen.findByText("确认"));
  await screen.findByText(/最新系统默认：other/);
  expect(refresh).not.toHaveBeenCalled();
  expect(fetch).toHaveBeenCalledTimes(4);
  fireEvent.click(screen.getByText("确认"));
  await screen.findByText("取消默认");
  expect(refresh).toHaveBeenCalledOnce();
  expect(await fetch.mock.calls[4][0].json()).toEqual({
    expectedId: user.id,
    targetId: id,
    baseline: "v2",
  });
});
it("releases the host layer before opening the verified new Persona", async () => {
  const props = host();
  let active = 0;
  const pushLayer = () => {
    active++;
    return () => {
      active--;
    };
  };
  const open = vi.fn(() => {
    if (active === 0) props.open();
  });
  serve({ items: [], canCreate: true, canCreateWithMembers: false }, success);
  const Adapter = createPersonasAdapter(undefined, ["create"]);
  render(
    <Adapter
      {...props}
      target={{ section: "personas" }}
      pushLayer={pushLayer}
      open={open}
    />,
  );
  await screen.findByText("暂无 Persona");
  fireEvent.click(screen.getByText("新建 Persona"));
  expect(active).toBe(1);
  fireEvent.change(screen.getByLabelText("名称（必填）"), {
    target: { value: "new" },
  });
  fireEvent.click(screen.getByText("创建"));
  await waitFor(() => expect(open).toHaveBeenCalledOnce());
  expect(props.open).toHaveBeenCalledOnce();
  expect(active).toBe(0);
});
