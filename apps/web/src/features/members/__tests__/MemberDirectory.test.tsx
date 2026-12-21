import { directChanges, refreshMembers } from "../../personas";
import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import {
  MemberCandidateList,
  MemberDetailDialog,
  invalidateMemberDetails,
  MemberDirectory,
} from "../index";

const a = {
  id: "00000000-0000-4000-8000-000000000001",
  type: "user" as const,
  name: "alice",
  displayName: "甲",
};
const b = { ...a, id: "00000000-0000-4000-8000-000000000002", name: "bob" };
const page = (user: typeof a, next?: string) =>
  Response.json({ items: [{ user, teams: [] }], next });
const fail = () =>
  Response.json(
    { code: "members.access_unknown", message: "untrusted" },
    { status: 503 },
  );
afterEach(() => vi.unstubAllGlobals());
it("preserves earlier selections by ID and drafts on failure", async () => {
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(page(a, "next"))
    .mockResolvedValueOnce(page(b))
    .mockResolvedValueOnce(fail());
  vi.stubGlobal("fetch", fetch);
  const change = vi.fn();
  render(<MemberCandidateList selected={[a]} onChange={change} />);
  expect(await screen.findByRole("checkbox", { name: /alice/ })).toBeChecked();
  fireEvent.click(screen.getByText("下一页"));
  fireEvent.click(await screen.findByRole("checkbox", { name: /bob/ }));
  expect(change).toHaveBeenCalledWith([a, b]);
  expect(fetch.mock.calls[1][0].url).toContain("after=next");
  fireEvent.change(screen.getByRole("searchbox"), { target: { value: "x" } });
  expect(await screen.findByRole("alert")).toHaveTextContent("权限");
  expect(change).toHaveBeenCalledTimes(1);
});
it("waits for composition, ignores stale responses and opens by uuid", async () => {
  let resolve!: (v: Response) => void;
  const fetch = vi
    .fn()
    .mockReturnValueOnce(new Promise<Response>((r) => (resolve = r)))
    .mockResolvedValueOnce(page(b));
  vi.stubGlobal("fetch", fetch);
  const open = vi.fn();
  render(<MemberDirectory openMember={open} />);
  const input = screen.getByRole("searchbox");
  fireEvent.compositionStart(input);
  fireEvent.change(input, { target: { value: " 甲 " } });
  expect(fetch).toHaveBeenCalledTimes(1);
  fireEvent.compositionEnd(input);
  fireEvent.click(await screen.findByRole("button", { name: /bob/ }));
  expect(open).toHaveBeenCalledWith(b.id);
  await act(async () => resolve(page(a)));
  expect(screen.queryByText("alice")).not.toBeInTheDocument();
});
const ready = (value: unknown) => ({ state: "ready", value });
const persona = {
  id: "p",
  name: "fixed",
  displayName: "同名",
  type: "persona",
  disambiguate: true,
};
function detail(direct: boolean) {
  return Response.json({
    user: a,
    teams: ready([]),
    roles: ready({ direct: [], inherited: [] }),
    personas: ready({
      direct: direct ? [persona] : [],
      inherited: [
        { persona, sources: [{ type: "team", name: "组一", id: "g" }] },
      ],
    }),
  });
}
it("invalidates only this epoch and rereads after removal without losing inherited sources", async () => {
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(detail(true))
    .mockResolvedValueOnce(detail(false))
    .mockResolvedValueOnce(fail());
  vi.stubGlobal("fetch", fetch);
  render(<MemberDetailDialog epoch={2} userId={a.id} onClose={vi.fn()} />);
  expect(await screen.findAllByText(/同名.*fixed/)).toHaveLength(2);
  await act(() => invalidateMemberDetails(1, [a.id]));
  expect(fetch).toHaveBeenCalledTimes(1);
  await act(() => invalidateMemberDetails(2, [a.id]));
  await waitFor(() =>
    expect(screen.getAllByText(/同名.*fixed/)).toHaveLength(1),
  );
  expect(screen.getByText(/组一/)).toBeInTheDocument();
  await act(() => invalidateMemberDetails(2));
  expect(await screen.findByRole("alert")).toBeInTheDocument();
  expect(screen.queryByText(/fixed/)).not.toBeInTheDocument();
});
it("distinguishes a personal denial and restarts an invalidated search", async () => {
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(page(a, "x"))
    .mockResolvedValueOnce(
      Response.json(
        { code: "authz.denied", message: "private" },
        { status: 403 },
      ),
    )
    .mockResolvedValueOnce(page(a));
  vi.stubGlobal("fetch", fetch);
  render(<MemberDirectory openMember={vi.fn()} />);
  fireEvent.click(await screen.findByText("下一页"));
  expect(await screen.findByRole("alert")).toHaveTextContent("访问受限");
  expect(screen.queryByText("alice")).toBeNull();
  fireEvent.click(screen.getByText("重试"));
  expect(await screen.findByText("alice")).toBeVisible();
  expect(new URL(fetch.mock.calls[2][0].url).searchParams.has("after")).toBe(
    false,
  );
});
it("removes only the selected identity and preserves the other page", async () => {
  const onChange = vi.fn();
  vi.stubGlobal("fetch", vi.fn().mockResolvedValueOnce(page(a)));
  render(<MemberCandidateList selected={[a, b]} onChange={onChange} />);
  fireEvent.click(await screen.findByRole("checkbox"));
  expect(onChange).toHaveBeenCalledWith([b]);
});

it("signals candidate readiness to the editor only for the current verified page", async () => {
  let resolve!: (response: Response) => void;
  const pending = new Promise<Response>((done) => {
    resolve = done;
  });
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(page(a, "next"))
    .mockReturnValueOnce(pending)
    .mockResolvedValueOnce(Response.json({ items: [] }));
  vi.stubGlobal("fetch", fetch);
  const ready = vi.fn();
  const change = vi.fn();
  const view = render(
    <MemberCandidateList
      selected={[a]}
      onChange={change}
      onReadyChange={ready}
    />,
  );
  await screen.findByRole("checkbox");
  expect(ready.mock.calls).toEqual([[false], [true]]);
  fireEvent.click(screen.getByRole("button", { name: "下一页" }));
  expect(ready).toHaveBeenLastCalledWith(false);
  await act(async () => resolve(fail()));
  expect(await screen.findByRole("alert")).toBeInTheDocument();
  expect(ready).toHaveBeenLastCalledWith(false);
  fireEvent.click(screen.getByRole("button", { name: "重试" }));
  await screen.findByText("暂无可见成员");
  expect(ready).toHaveBeenLastCalledWith(true);
  expect(change).not.toHaveBeenCalled();
  view.unmount();
  expect(ready).toHaveBeenLastCalledWith(false);
});

it("does not enable old candidates while reauthorizing a previous search", async () => {
  let finish!: (response: Response) => void;
  const pending = new Promise<Response>((done) => {
    finish = done;
  });
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValueOnce(page(a)).mockReturnValue(pending),
  );
  const ready = vi.fn();
  render(
    <MemberCandidateList
      selected={[]}
      onChange={vi.fn()}
      onReadyChange={ready}
    />,
  );
  await screen.findByRole("checkbox");
  const search = screen.getByRole("searchbox");
  fireEvent.change(search, { target: { value: "x" } });
  fireEvent.change(search, { target: { value: "" } });
  expect(ready).toHaveBeenLastCalledWith(false);
  expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
  await act(async () => finish(fail()));
  expect(await screen.findByRole("alert")).toBeInTheDocument();
});

it("an older detail reload cannot undo a subsequent denial", async () => {
  let finish!: (response: Response) => void;
  const pending = new Promise<Response>((done) => {
    finish = done;
  });
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(detail(true))
    .mockReturnValueOnce(pending)
    .mockResolvedValueOnce(fail());
  vi.stubGlobal("fetch", fetch);
  render(<MemberDetailDialog epoch={8} userId={a.id} onClose={vi.fn()} />);
  await screen.findAllByText(/fixed/);
  let first!: Promise<void>;
  act(() => {
    first = invalidateMemberDetails(8, [a.id]);
  });
  expect(screen.queryByText(/fixed/)).not.toBeInTheDocument();
  await act(() => invalidateMemberDetails(8));
  await act(async () => {
    finish(detail(true));
    await first;
  });
  expect(screen.getByRole("alert")).toBeInTheDocument();
  expect(screen.queryByText(/fixed/)).not.toBeInTheDocument();
  expect(fetch).toHaveBeenCalledTimes(3);
});

it("refreshes active lists for verified 046 changes and isolates late pages and epochs", async () => {
  let release!: (response: Response) => void;
  const fetch = vi
    .fn()
    .mockReturnValueOnce(new Promise<Response>((r) => (release = r)))
    .mockResolvedValueOnce(page(a))
    .mockResolvedValueOnce(page(a))
    .mockImplementation(async () => page(b));
  vi.stubGlobal("fetch", fetch);
  const ready = vi.fn();
  const host = new AbortController();
  render(
    <>
      <MemberDirectory
        epoch={8}
        initial={{ input: "alice", pages: ["cursor"] }}
        openMember={vi.fn()}
      />
      <MemberCandidateList
        epoch={8}
        signal={host.signal}
        selected={[b]}
        onChange={vi.fn()}
        onReadyChange={ready}
      />
      <MemberDirectory epoch={9} openMember={vi.fn()} />
    </>,
  );
  await waitFor(() => expect(ready).toHaveBeenLastCalledWith(true));
  const diff = directChanges([b], []);
  await act(() =>
    refreshMembers(invalidateMemberDetails, 8, diff, "unverified"),
  );
  expect(fetch).toHaveBeenCalledTimes(3);
  await act(() => refreshMembers(invalidateMemberDetails, 8, diff, "verified"));
  expect(fetch).toHaveBeenCalledTimes(5);
  expect(fetch.mock.calls[0][0].signal.aborted).toBe(true);
  expect(fetch.mock.calls[3][0].url).toEqual(fetch.mock.calls[0][0].url);
  await act(async () => release(page(a)));
  expect(screen.getAllByText("bob")).toHaveLength(2);
  expect(screen.getByRole("checkbox")).toBeChecked();
  act(() => host.abort());
  expect(ready).toHaveBeenLastCalledWith(false);
  expect(screen.queryByRole("checkbox")).toBeNull();
  await act(() => invalidateMemberDetails(8));
  expect(fetch).toHaveBeenCalledTimes(6);
});
