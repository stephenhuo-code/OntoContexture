import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, it, vi, expect } from "vitest";
import { MyDataPanel } from "../MyDataPanel";
import type { Summary } from "../api";

afterEach(() => vi.unstubAllGlobals());
const id = "988ced25-0491-4a72-a952-85bce49f7410";
const target = { entityType: "table", id, fqn: "x.table" } as const;
const saved = {
  outcome: { status: "completed" },
  relation: { following: true, indexStatus: "lagging" },
} as const;
function view(
  following = false,
  change = true,
  kind: "table" | "database" = "table",
) {
  const item: Summary["item"] = {
    name: "项目",
    asset: { ...target, entityType: kind },
    follow: following ? "following" : "absent",
  };
  const changeOwned = vi.fn().mockResolvedValue(saved);
  const read = vi
    .fn()
    .mockResolvedValue({ following: true, indexStatus: "synced" });
  const stats = vi.fn(() => ({ table: 1, total: 1, database: 0 }));
  const query = vi.fn(() => ({
    items: [item],
    pageState: "end",
    issues: [],
    more: false,
    overflow: false,
  }));
  vi.stubGlobal("fetch", async (r: Request) => {
    if (r.url.endsWith("/stats")) return Response.json(stats());
    if (r.url.endsWith("/search")) return Response.json(query());
    if (r.url.endsWith("/summary"))
      return Response.json({
        item,
        owners: [],
        domains: [],
        unavailable: [],
        canChangeFollow: change,
      });
    throw Error("unexpected call");
  });
  const props = {
    scope: {
      session: "s",
      user: "u",
      tenant: "t",
      domain: null,
      persona: null,
      membership: "m",
      authorization: "v",
      epoch: 1,
    },
    signal: new AbortController().signal,
    pickDomain: vi.fn(),
    applyDomain: vi.fn(),
    restored: { tab: following ? ("following" as const) : ("owned" as const) },
    followPort: { changeOwned, read },
  };
  const ui = (user: string, enabled = true) => (
    <MemoryRouter>
      <MyDataPanel
        {...props}
        scope={{ ...props.scope, user }}
        followPort={enabled ? props.followPort : undefined}
      />
    </MemoryRouter>
  );
  const result = render(ui("u"));
  return {
    changeOwned,
    read,
    query,
    stats,
    replace: (user: string, enabled = true) =>
      result.rerender(ui(user, enabled)),
  };
}
const button = (name: string) => screen.findByRole("button", { name });
it("同一表双击只提交一次，跨标签保留同步提示，失败仅重读，换人清除", async () => {
  const { changeOwned, read, stats, replace } = view();
  const action = await button("关注");
  fireEvent.click(action);
  fireEvent.click(action);
  await screen.findByText("关注变更已保存，列表同步中");
  expect(changeOwned).toHaveBeenCalledTimes(1);
  expect(screen.getByLabelText("已关注")).toBeInTheDocument();
  expect(stats).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByRole("tab", { name: "关注" }));
  read.mockRejectedValueOnce(Error());
  fireEvent.click(await button("重新核对"));
  await waitFor(() => expect(read).toHaveBeenCalledTimes(1));
  expect(screen.getByText("关注变更已保存，列表同步中")).toBeInTheDocument();
  fireEvent.click(await button("重新核对"));
  await waitFor(() => expect(screen.queryByText(/列表同步中/)).toBeNull());
  expect(changeOwned).toHaveBeenCalledTimes(1);
  replace("other", false);
  await screen.findByText("资产信息");
  expect(screen.queryByLabelText("已关注")).toBeNull();
  expect(screen.queryByRole("button", { name: "关注" })).toBeNull();
});
it("未知不重发，重读后恢复真实关系，审批不翻转", async () => {
  const { changeOwned, read } = view();
  changeOwned.mockRejectedValueOnce(Error());
  fireEvent.click(await button("关注"));
  await screen.findByText(/待核对/);
  expect(screen.queryByRole("button", { name: "关注" })).toBeNull();
  read.mockResolvedValueOnce({ following: false, indexStatus: "synced" });
  fireEvent.click(await button("重新核对"));
  changeOwned.mockResolvedValueOnce({
    ...saved,
    outcome: { status: "pending_approval" },
  });
  fireEvent.click(await button("关注"));
  await screen.findByText(/等待审批/);
  expect(screen.queryByLabelText("已关注")).toBeNull();
});
it("已确认取消最后一项时清空摘要并防止旧列表复活", async () => {
  const { changeOwned } = view(true);
  changeOwned.mockResolvedValue({
    ...saved,
    relation: { following: false, indexStatus: "lagging" },
  });
  fireEvent.click(await button("取消关注"));
  await screen.findByText("暂无记录");
  expect(screen.queryByText("资产信息")).toBeNull();
  expect(await button("重新核对")).toBeEnabled();
});
it.each([
  [false, "table"],
  [true, "database"],
] as const)("无变更能力或非表禁止取消 %s %s", async (change, kind) => {
  view(true, change, kind);
  await screen.findByText("资产信息");
  expect(screen.queryByRole("button", { name: "取消关注" })).toBeNull();
});

it("在途回执不能跨身份恢复旧资产或成功提示", async () => {
  const { changeOwned, replace } = view();
  let finish: (x: typeof saved) => void = () => {};
  changeOwned.mockReturnValueOnce(
    new Promise((resolve) => {
      finish = resolve;
    }),
  );
  fireEvent.click(await button("关注"));
  replace("next", false);
  finish(saved);
  await screen.findByText("资产信息");
  expect(screen.queryByText(/列表同步中/)).toBeNull();
  expect(screen.queryByLabelText("已关注")).toBeNull();
});
it("没有写端口时，刷新只按真实摘要重读", async () => {
  const { replace, read, query } = view(true);
  await button("取消关注");
  replace("next", false);
  await screen.findByText("资产信息");
  expect(screen.queryByRole("button", { name: "取消关注" })).toBeNull();
  expect(query).toHaveBeenCalledTimes(2);
  expect(read).not.toHaveBeenCalled();
});

it.each([
  {
    outcome: { status: "completed" },
    relation: { following: true, indexStatus: "invalid" },
  },
  {
    outcome: { status: "invalid" },
    relation: { following: true, indexStatus: "synced" },
  },
  {
    outcome: { status: "completed" },
    relation: { following: null, indexStatus: "unknown" },
  },
])("无效或不确定回执只允许核对 %#", async (receipt) => {
  const { changeOwned, read } = view();
  changeOwned.mockResolvedValueOnce(receipt);
  fireEvent.click(await button("关注"));
  await screen.findByText(/待核对/);
  expect(screen.queryByLabelText("已关注")).toBeNull();
  read.mockResolvedValueOnce({ indexStatus: "synced" });
  fireEvent.click(await button("重新核对"));
  await waitFor(() => expect(read).toHaveBeenCalledTimes(1));
  expect(screen.queryByRole("button", { name: "关注" })).toBeNull();
  expect(changeOwned).toHaveBeenCalledTimes(1);
});
