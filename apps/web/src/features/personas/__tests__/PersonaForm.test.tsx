import { MemoryRouter } from "react-router";
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ApiFailure } from "../../../api";
import { createPersonasAdapter, PersonasAdapter } from "../PersonasSection";
import { MemberDetailDialog } from "../../members";

const access = vi.hoisted(() => ({ memberUsers: "visible" }));
vi.mock("../../../shell/settings/SettingsHost", () => ({
  useCapabilities: () => access,
}));
vi.mock("../../../shell/ShellSessionProvider", () => ({
  useShellSession: () => ({ session: { isAdmin: false } }),
}));
const a = { id: "a", name: "alice", type: "user" };
const b = { id: "b", name: "bob", type: "user" };
const detail = {
  id: "p",
  name: "Fixed",
  displayName: "职能",
  description: "<img>",
  canEdit: true,
  baseline: "v",
  canManageMembers: true,
  directMembers: [a],
  directCount: 1,
};
const ok = {
  outcome: { status: "completed" },
  verification: "verified",
  id: "p",
};
function setup(personaId?: string) {
  const write = vi.fn().mockResolvedValue(ok);
  const refresh = vi.fn().mockResolvedValue(undefined);
  const Adapter = createPersonasAdapter({ write, refresh });
  const ctrl = new AbortController();
  const host = {
    target: { section: "personas", personaId },
    epoch: 5,
    signal: ctrl.signal,
    open: vi.fn(),
    back: vi.fn(),
    openMember: vi.fn(),
    remember: vi.fn(),
    pushLayer: vi.fn(() => vi.fn()),
  };
  return { Adapter, host, ctrl, write, refresh };
}
function respond(...values: unknown[]) {
  const fetch = vi.fn(async () => Response.json(values.shift()));
  vi.stubGlobal("fetch", fetch);
  return fetch;
}
const page = { items: [], canCreate: true, canCreateWithMembers: false };
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  access.memberUsers = "visible";
});
it("keeps the production entry closed even if capability flags are forged", async () => {
  respond(page);
  const { host } = setup();
  render(<PersonasAdapter {...host} />);
  await screen.findByText("暂无 Persona");
  expect(screen.getByText("新建 Persona")).toBeDisabled();
});
it("validates names, keeps conflicts editable and opens only the verified ID", async () => {
  const { Adapter, host, write } = setup();
  write.mockRejectedValueOnce(new ApiFailure(409));
  respond(page);
  render(<Adapter {...host} />);
  await screen.findByText("暂无 Persona");
  fireEvent.click(screen.getByText("新建 Persona"));
  expect(screen.queryByText("直接成员（可选）")).toBeNull();
  const name = screen.getByLabelText("名称（必填）");
  for (const value of [" ", "a::b", 'a"', "a>", "a\tb", "x".repeat(129)]) {
    fireEvent.change(name, { target: { value } });
    fireEvent.click(screen.getByText("创建"));
    expect(screen.getByRole("alert")).toBeVisible();
  }
  expect(write).not.toHaveBeenCalled();
  fireEvent.change(name, { target: { value: " new " } });
  fireEvent.click(screen.getByText("创建"));
  await screen.findByText(/名称已被占用/);
  expect(name).toHaveValue(" new ");
  expect(host.open).not.toHaveBeenCalled();
  fireEvent.change(name, { target: { value: " next " } });
  fireEvent.click(screen.getByText("创建"));
  await waitFor(() =>
    expect(host.open).toHaveBeenCalledWith({
      section: "personas",
      personaId: "p",
    }),
  );
  expect(write.mock.calls[1][0]).toEqual({
    kind: "create",
    body: { name: "next" },
  });
});
it("keeps the fixed name, clears fields explicitly and locks unverified results", async () => {
  const { Adapter, host, write } = setup("p");
  respond(detail);
  write.mockResolvedValue({ ...ok, verification: "unverified" });
  render(<Adapter {...host} />);
  fireEvent.click(await screen.findByText("编辑"));
  expect(screen.getByLabelText("名称")).toHaveAttribute("readonly");
  expect(screen.getByLabelText("描述")).toHaveValue("<img>");
  for (const label of ["显示名称", "描述"])
    fireEvent.change(screen.getByLabelText(label), { target: { value: "" } });
  fireEvent.click(screen.getByText("保存"));
  fireEvent.click(screen.getByText("保存"));
  await screen.findByText(/结果未核实/);
  expect(write).toHaveBeenCalledTimes(1);
  expect(write.mock.calls[0][0]).toEqual({
    kind: "edit",
    id: "p",
    body: { baseline: "v", description: null, displayName: null },
  });
  expect(screen.getByText("保存")).toBeDisabled();
});
it("uses the real candidate list, preserves cross-page edits and blocks stale replay", async () => {
  const { Adapter, host, write } = setup("p");
  write.mockRejectedValueOnce(new ApiFailure(409));
  respond(
    detail,
    { items: [{ user: a }], next: "opaque" },
    { items: [{ user: b }] },
    { ...detail, directMembers: [b] },
  );
  render(<Adapter {...host} />);
  fireEvent.click(await screen.findByText("管理成员"));
  expect(screen.getByText(/团队继承仍然有效/)).toBeVisible();
  fireEvent.click(await screen.findByRole("checkbox", { name: /alice/ }));
  fireEvent.click(screen.getByText("下一页"));
  fireEvent.click(await screen.findByRole("checkbox", { name: /bob/ }));
  fireEvent.click(screen.getByText("保存"));
  await screen.findByText(/名单已变/);
  expect(write.mock.calls[0][0]).toEqual({
    kind: "members",
    id: "p",
    body: {
      baseline: "v",
      add: [{ id: "b", type: "user" }],
      remove: [{ id: "a", type: "user" }],
    },
  });
  expect(screen.getByText("保存")).toBeDisabled();
  fireEvent.click(screen.getByText("重新加载"));
  await screen.findByText("bob");
  expect(write).toHaveBeenCalledTimes(1);
});
it("invalidates an active 047 detail and reloads the 046 projection after verified removal", async () => {
  const { Adapter, host, write, refresh } = setup("p");
  const ready = (value: unknown) => ({ state: "ready", value });
  const member = (name: string) => ({
    user: a,
    teams: ready([]),
    roles: ready({ direct: [], inherited: [] }),
    personas: ready({ direct: [{ id: "p", name }], inherited: [] }),
  });
  respond(
    detail,
    { items: [{ user: a }] },
    member("旧分配"),
    member("新分配"),
    { ...detail, directCount: 0, directMembers: [] },
  );
  render(<Adapter {...host} />);
  fireEvent.click(await screen.findByText("管理成员"));
  fireEvent.click(await screen.findByRole("checkbox"));
  render(<MemberDetailDialog epoch={5} userId="a" onClose={vi.fn()} />);
  await screen.findByText("旧分配");
  fireEvent.click(screen.getByText("保存"));
  await screen.findByText("新分配");
  await screen.findByText("暂无直接成员");
  expect(refresh).toHaveBeenCalledOnce();
  expect(write).toHaveBeenCalledOnce();
});
it("does not expose member names or choices after losing visibility", async () => {
  access.memberUsers = "unknown";
  const { Adapter, host } = setup("p");
  respond(detail);
  render(<Adapter {...host} />);
  await screen.findByText("管理成员");
  expect(screen.getByText("管理成员")).toBeDisabled();
  expect(screen.queryByText("alice")).toBeNull();
});
it("cancels the active layer without a mutation", async () => {
  const { Adapter, host, write } = setup("p");
  respond(detail);
  render(<Adapter {...host} />);
  fireEvent.click(await screen.findByText("编辑"));
  await screen.findByLabelText("描述");
  act(() => {
    const dismiss = host.pushLayer.mock.calls.at(-1) as unknown as [() => void];
    dismiss[0]();
  });
  expect(screen.queryByLabelText("描述")).toBeNull();
  expect(write).not.toHaveBeenCalled();
});

it("retains selected create users when eligibility is lost and restores on recheck", async () => {
  const { Adapter, host, write } = setup();
  respond(
    { ...page, canCreateWithMembers: true },
    { items: [{ user: a }] },
    { items: [{ user: a }] },
  );
  const view = render(<Adapter {...host} />);
  await screen.findByText("暂无 Persona");
  fireEvent.click(screen.getByText("新建 Persona"));
  fireEvent.change(screen.getByLabelText("名称（必填）"), {
    target: { value: "A" },
  });
  fireEvent.click(await screen.findByRole("checkbox"));
  access.memberUsers = "denied";
  view.rerender(<Adapter {...host} />);
  expect(screen.getByText("创建")).toBeDisabled();
  expect(screen.queryByText("alice")).toBeNull();
  access.memberUsers = "visible";
  view.rerender(<Adapter {...host} />);
  expect(await screen.findByRole("checkbox")).toBeChecked();
  fireEvent.click(screen.getByText("创建"));
  await waitFor(() => expect(host.open).toHaveBeenCalledOnce());
  expect(write.mock.calls[0][0].body.directMembers).toEqual([
    { id: "a", type: "user" },
  ]);
});
it("discards a late verified result after changing identity", async () => {
  const { Adapter, host, ctrl, write, refresh } = setup("p");
  let resolve!: (value: typeof ok) => void;
  write.mockReturnValueOnce(
    new Promise((r) => {
      resolve = r;
    }),
  );
  respond(detail);
  render(<Adapter {...host} />);
  fireEvent.click(await screen.findByText("编辑"));
  fireEvent.change(screen.getByLabelText("显示名称"), {
    target: { value: "new" },
  });
  fireEvent.click(screen.getByText("保存"));
  act(() => ctrl.abort());
  await act(async () => resolve(ok));
  expect(refresh).not.toHaveBeenCalled();
  expect(screen.queryByText("编辑 Persona")).toBeNull();
});
it("rejects duplicate member IDs as an incomplete baseline", async () => {
  const { Adapter, host } = setup("p");
  respond({ ...detail, directMembers: [a, a], directCount: 2 });
  render(<Adapter {...host} restored="a" />);
  await screen.findAllByText("alice");
  expect(screen.getByText("管理成员")).toBeDisabled();
});

it("preserves direct selection on failed search and permits retry without replacing it", async () => {
  const { Adapter, host, write } = setup("p");
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(Response.json(detail))
    .mockResolvedValueOnce(Response.json({ items: [{ user: a }] }))
    .mockResolvedValueOnce(
      Response.json(
        { code: "members.access_unknown", message: "private" },
        { status: 503 },
      ),
    )
    .mockResolvedValueOnce(Response.json({ items: [{ user: a }] }));
  vi.stubGlobal("fetch", fetch);
  render(<Adapter {...host} />);
  fireEvent.click(await screen.findByText("管理成员"));
  fireEvent.click(await screen.findByRole("checkbox"));
  fireEvent.change(screen.getByRole("searchbox"), {
    target: { value: "alice" },
  });
  expect(await screen.findByRole("alert")).toHaveTextContent("权限");
  fireEvent.click(screen.getByText("重试"));
  expect(await screen.findByRole("checkbox")).not.toBeChecked();
  expect(write).not.toHaveBeenCalled();
});
it("handles rejected edits and post-write refresh failures without a retry write", async () => {
  const { Adapter, host, write, refresh } = setup("p");
  respond(detail, detail);
  write.mockRejectedValueOnce(new ApiFailure(403));
  refresh.mockRejectedValueOnce(new Error("unavailable"));
  render(<Adapter {...host} />);
  for (const issue of [/无权保存/, /刷新失败/]) {
    fireEvent.click(await screen.findByText("编辑"));
    fireEvent.change(screen.getByLabelText("显示名称"), {
      target: { value: "changed" },
    });
    fireEvent.click(screen.getByText("保存"));
    await screen.findByText(issue);
    expect(screen.getByText("保存")).toBeDisabled();
    if (write.mock.calls.length === 1)
      fireEvent.click(screen.getByText("重新加载"));
  }
  expect(write).toHaveBeenCalledTimes(2);
});

it("uses the fixed name as fallback and renders raw descriptions as text", async () => {
  const { Adapter, host } = setup("p");
  respond({
    ...detail,
    displayName: null,
    description: "<img src=x>",
    directCount: 0,
    directMembers: [],
  });
  const view = render(<Adapter {...host} />);
  expect(await screen.findByRole("heading", { name: "Fixed" })).toBeVisible();
  expect(screen.getByText("<img src=x>")).toBeVisible();
  expect(view.container.querySelector("img")).toBeNull();
  expect(screen.getByText("直接成员（0）")).toBeVisible();
});
it("requires base create permission even with a member capability", async () => {
  const { Adapter, host } = setup();
  const fetch = respond({
    ...page,
    canCreate: false,
    canCreateWithMembers: true,
  });
  render(<Adapter {...host} />);
  await screen.findByText("暂无 Persona");
  expect(screen.getByText("新建 Persona")).toBeDisabled();
  expect(fetch).toHaveBeenCalledOnce();
});

it("drops stale candidates before waiting for 045 to refresh verified holdings", async () => {
  const { Adapter, host, refresh, write } = setup("p");
  let finish!: () => void;
  refresh.mockReturnValueOnce(
    new Promise<void>((resolve) => {
      finish = resolve;
    }),
  );
  respond(
    detail,
    { items: [{ user: a }] },
    { ...detail, directCount: 0, directMembers: [] },
  );
  render(<Adapter {...host} />);
  fireEvent.click(await screen.findByText("管理成员"));
  fireEvent.click(await screen.findByRole("checkbox"));
  fireEvent.click(screen.getByText("保存"));
  await waitFor(() => expect(refresh).toHaveBeenCalledOnce());
  expect(screen.queryByText("alice")).toBeNull();
  await act(async () => finish());
  await screen.findByText("暂无直接成员");
  expect(write).toHaveBeenCalledOnce();
});
it("rechecks default details and refreshes holdings only after confirmed success", async () => {
  const changeDefault = vi.fn().mockResolvedValue(ok);
  const { host, refresh, write } = setup("p");
  const Adapter = createPersonasAdapter({ write, refresh, changeDefault });
  respond(
    { ...detail, systemDefault: false },
    { current: null, baseline: "d", canChange: true },
    { ...detail, systemDefault: true },
  );
  render(<Adapter {...host} />);
  fireEvent.click(await screen.findByText("设为默认"));
  fireEvent.click(await screen.findByText("确认"));
  await screen.findByText("取消默认");
  expect(refresh).toHaveBeenCalledOnce();
  expect(changeDefault).toHaveBeenCalledOnce();
});
it("invalidates 047 member references when persona labels change", async () => {
  const { Adapter, host } = setup("p");
  const ready = (value: unknown) => ({ state: "ready", value });
  const data = (label: string) => ({
    user: b,
    teams: ready([]),
    roles: ready({ direct: [], inherited: [] }),
    personas: ready({
      direct: [
        { id: "p", name: "fixed", displayName: label, disambiguate: true },
      ],
      inherited: [],
    }),
  });
  respond(detail, data("原称"), data("新称"), {
    ...detail,
    displayName: "新称",
  });
  render(<Adapter {...host} />);
  fireEvent.click(await screen.findByText("编辑"));
  render(<MemberDetailDialog epoch={5} userId="b" onClose={vi.fn()} />);
  await screen.findByText("原称（fixed）");
  fireEvent.change(screen.getByLabelText("显示名称"), {
    target: { value: "新称" },
  });
  fireEvent.click(screen.getByText("保存"));
  await screen.findByText("新称（fixed）");
  expect(screen.queryByText("原称（fixed）")).toBeNull();
});

it.each([
  ["pending_approval", "修改已提交，等待审批"],
  ["in_progress", "正在后台处理"],
])("keeps %s inactive without replay", async (status, text) => {
  const { Adapter, host, write, refresh } = setup("p");
  respond(detail);
  write.mockResolvedValue({ outcome: { status }, verification: "deferred" });
  render(
    <MemoryRouter>
      <Adapter {...host} />
    </MemoryRouter>,
  );
  fireEvent.click(await screen.findByText("编辑"));
  fireEvent.change(screen.getByLabelText("描述"), {
    target: { value: "update" },
  });
  fireEvent.click(screen.getByText("保存"));
  await screen.findByText(text);
  expect(screen.getByText("保存")).toBeDisabled();
  expect(screen.queryByText("已生效")).toBeNull();
  expect(refresh).not.toHaveBeenCalled();
  expect(write).toHaveBeenCalledOnce();
});
it("permits correction of rejected input without discarding an authorized draft", async () => {
  const { Adapter, host, write } = setup("p");
  respond(detail);
  write.mockRejectedValueOnce(new ApiFailure(422));
  render(<Adapter {...host} />);
  fireEvent.click(await screen.findByText("编辑"));
  fireEvent.change(screen.getByLabelText("描述"), {
    target: { value: "update" },
  });
  fireEvent.click(screen.getByText("保存"));
  expect(await screen.findByRole("alert")).toHaveTextContent(/输入/);
  expect(screen.getByLabelText("描述")).toHaveValue("update");
  expect(screen.getByLabelText("描述")).toBeEnabled();
  expect(write).toHaveBeenCalledOnce();
});
it("does not remount stale candidates after an accepted change with failed holdings read", async () => {
  const { Adapter, host, refresh, write } = setup("p");
  refresh.mockRejectedValueOnce(new ApiFailure(503));
  const fetch = respond(
    detail,
    { items: [{ user: a }] },
    { ...detail, directCount: 0, directMembers: [] },
  );
  render(<Adapter {...host} />);
  fireEvent.click(await screen.findByText("管理成员"));
  fireEvent.click(await screen.findByRole("checkbox"));
  fireEvent.click(screen.getByText("保存"));
  await screen.findByText(/刷新失败/);
  expect(fetch).toHaveBeenCalledTimes(2);
  expect(screen.queryByRole("searchbox")).toBeNull();
  fireEvent.click(screen.getByText("重新加载"));
  await screen.findByText("暂无直接成员");
  expect(write).toHaveBeenCalledOnce();
});

it("rechecks the roster after access returns and discards late 047 candidates", async () => {
  const { Adapter, host, write } = setup("p");
  let finish!: (value: Response) => void;
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(Response.json(detail))
    .mockReturnValueOnce(
      new Promise<Response>((r) => {
        finish = r;
      }),
    )
    .mockImplementation(async (req: Request) =>
      Response.json(
        req.url.includes("/members/users")
          ? { items: [{ user: b }] }
          : { ...detail, directMembers: [b] },
      ),
    );
  vi.stubGlobal("fetch", fetch);
  const view = render(<Adapter {...host} />);
  fireEvent.click(await screen.findByText("管理成员"));
  await screen.findByRole("searchbox");
  access.memberUsers = "denied";
  view.rerender(<Adapter {...host} />);
  expect(screen.queryByRole("searchbox")).toBeNull();
  access.memberUsers = "visible";
  view.rerender(<Adapter {...host} />);
  await act(async () => finish(Response.json({ items: [{ user: a }] })));
  expect(screen.queryByText("alice")).toBeNull();
  expect(screen.queryByRole("searchbox")).toBeNull();
  await screen.findByText("bob");
  fireEvent.click(screen.getByText("管理成员"));
  expect(await screen.findByRole("checkbox", { name: /bob/ })).toBeChecked();
  expect(write).not.toHaveBeenCalled();
});

it("blocks real 047 loading and denial after a selection and rechecks the next open", async () => {
  const { Adapter, host, write } = setup("p");
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(Response.json(detail))
    .mockResolvedValueOnce(
      Response.json({ items: [{ user: a }], next: "more" }),
    )
    .mockResolvedValueOnce(
      Response.json(
        { code: "members.access_unknown", message: "private" },
        { status: 503 },
      ),
    )
    .mockResolvedValueOnce(Response.json({ items: [{ user: b }] }))
    .mockResolvedValueOnce(
      Response.json({ ...detail, directMembers: [], directCount: 0 }),
    )
    .mockResolvedValueOnce(Response.json({ items: [{ user: b }] }));
  vi.stubGlobal("fetch", fetch);
  render(<Adapter {...host} />);
  fireEvent.click(await screen.findByText("管理成员"));
  fireEvent.click(await screen.findByRole("checkbox"));
  fireEvent.click(screen.getByText("下一页"));
  expect(screen.getByText("保存")).toBeDisabled();
  await screen.findByRole("alert");
  fireEvent.submit(screen.getByRole("dialog"));
  expect(write).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("重试"));
  await screen.findByRole("checkbox", { name: /bob/ });
  fireEvent.click(screen.getByText("保存"));
  await screen.findByText("暂无直接成员");
  fireEvent.click(screen.getByText("管理成员"));
  expect(
    await screen.findByRole("checkbox", { name: /bob/ }),
  ).not.toBeChecked();
  expect(fetch).toHaveBeenCalledTimes(6);
  expect(write).toHaveBeenCalledOnce();
});

it("never reopens an incomplete roster as empty or renders an unverified total", async () => {
  const { Adapter, host, write } = setup("p");
  respond({ ...detail, directMembers: [a], directCount: 2 }, detail);
  render(<Adapter {...host} />);
  await screen.findByText("管理成员");
  expect(screen.queryByText("alice")).toBeNull();
  expect(screen.getByText("直接成员（暂不可用）")).toBeVisible();
  expect(screen.getByText("管理成员")).toBeDisabled();
  fireEvent.click(screen.getByText("重试"));
  await screen.findByText("alice");
  expect(screen.getByText("直接成员（1）")).toBeVisible();
  expect(write).not.toHaveBeenCalled();
});
