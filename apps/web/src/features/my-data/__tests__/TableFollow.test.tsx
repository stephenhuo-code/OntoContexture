import { ApiFailure } from "../../../api";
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

it("已确认取消后旧关系即使显示同步也不能恢复行或解锁", async () => {
  const { changeOwned, read } = view(true);
  changeOwned.mockResolvedValueOnce({
    ...saved,
    relation: { following: false, indexStatus: "lagging" },
  });
  fireEvent.click(await button("取消关注"));
  await screen.findByText("暂无记录");
  fireEvent.click(await button("重新核对"));
  await waitFor(() => expect(read).toHaveBeenCalledTimes(1));
  expect(screen.queryByText("资产信息")).toBeNull();
  expect(screen.getByText("关注变更已保存，列表同步中")).toBeInTheDocument();
  read.mockResolvedValueOnce({ following: false, indexStatus: "synced" });
  fireEvent.click(await button("重新核对"));
  await waitFor(() => expect(screen.queryByText(/列表同步中/)).toBeNull());
  expect(changeOwned).toHaveBeenCalledTimes(1);
});

it("待核对期间失去端口时清除提示和旧星标", async () => {
  const { replace, read } = view();
  fireEvent.click(await button("关注"));
  await screen.findByText(/列表同步中/);
  replace("u", false);
  await screen.findByText("资产信息");
  expect(screen.queryByLabelText("已关注")).toBeNull();
  expect(screen.queryByText(/列表同步中|重新核对/)).toBeNull();
  expect(read).not.toHaveBeenCalled();
});

it("审批处理中仅读回旧关系不允许再次提交", async () => {
  const { changeOwned, read } = view();
  changeOwned.mockResolvedValueOnce({
    ...saved,
    outcome: { status: "pending_approval" },
  });
  read.mockResolvedValueOnce({ following: false, indexStatus: "synced" });
  fireEvent.click(await button("关注"));
  await screen.findByText(/等待审批/);
  fireEvent.click(await button("重新核对"));
  await waitFor(() => expect(read).toHaveBeenCalledTimes(1));
  expect(screen.queryByRole("button", { name: "关注" })).toBeNull();
  expect(screen.getByText(/等待审批/)).toBeInTheDocument();
  expect(changeOwned).toHaveBeenCalledTimes(1);
});

it("取消后页最后一行时保留关键词并从首页重读，丢弃旧前缀", async () => {
  const { changeOwned } = view(true);
  await button("取消关注");
  const queries: unknown[] = [];
  const first = {
    ...target,
    id: "00000000-0000-4000-a000-000000000002",
    fqn: "x.other",
  };
  const prefix = "a".repeat(64);
  let removed = false;
  vi.stubGlobal("fetch", async (req: Request) => {
    const body = await req.json();
    const asset = (body.search ?? body).page === 1 ? first : target;
    const item = { asset, name: asset.fqn, follow: "following" };
    if (req.url.endsWith("summary"))
      return Response.json({
        item,
        owners: [],
        domains: [],
        unavailable: [],
        canChangeFollow: true,
      });
    queries.push(body);
    const more = body.page === 1 && !removed;
    return Response.json({
      items: [item],
      issues: [],
      more,
      overflow: false,
      pageState: more ? "next" : "end",
      ...(more ? { prefix } : {}),
    });
  });
  changeOwned.mockImplementationOnce(async () => {
    removed = true;
    return { ...saved, relation: { following: false, indexStatus: "synced" } };
  });
  fireEvent.change(screen.getByRole("searchbox"), { target: { value: "x" } });
  fireEvent.click(await button("下一页"));
  await screen.findByText("第 2 页");
  fireEvent.click(await button("取消关注"));
  await screen.findByText("已取消关注");
  await waitFor(() => expect(queries).toHaveLength(3));
  expect(queries[2]).toEqual({ tab: "following", keyword: "x", page: 1 });
  expect((await screen.findByRole("article")).textContent).toContain("x.other");
  expect(changeOwned).toHaveBeenCalledTimes(1);
});

it.each([409, 422])("明确失败 %s 后先重读，不能直接重发", async (status) => {
  const { changeOwned, read } = view();
  changeOwned.mockRejectedValueOnce(new ApiFailure(status));
  fireEvent.click(await button("关注"));
  await screen.findByText(/关注变更失败/);
  expect(screen.queryByLabelText("已关注")).toBeNull();
  expect(screen.queryByRole("button", { name: "关注" })).toBeNull();
  read.mockResolvedValueOnce({ following: false, indexStatus: "synced" });
  fireEvent.click(await button("重新核对"));
  expect(await button("关注")).toBeEnabled();
  expect(changeOwned).toHaveBeenCalledTimes(1);
});

it("取消超时后真实关系已移除，即使原索引滞后也清除旧行并继续互斥", async () => {
  const { changeOwned, read } = view(true);
  changeOwned.mockRejectedValueOnce(new ApiFailure(504));
  fireEvent.click(await button("取消关注"));
  await screen.findByText("关注结果待核对");
  expect(screen.getByLabelText("已关注")).toBeInTheDocument();
  read.mockResolvedValueOnce({ following: false, indexStatus: "lagging" });
  const verify = await button("重新核对");
  fireEvent.click(verify);
  fireEvent.click(verify);
  await screen.findByText("暂无记录");
  expect(read).toHaveBeenCalledTimes(1);
  expect(screen.queryByText("资产信息")).toBeNull();
  expect(changeOwned).toHaveBeenCalledTimes(1);
  expect(await button("重新核对")).toBeEnabled();
  expect(screen.queryByText("已取消关注")).toBeNull();
});

it("两张表跨标签分别保留待核对反馈，不因第二次操作丢失第一张表", async () => {
  const { changeOwned, read } = view(true);
  const second = {
    ...target,
    id: "00000000-0000-4000-a000-000000000008",
    fqn: "other",
  };
  await button("取消关注");
  changeOwned.mockResolvedValue({
    ...saved,
    relation: { following: false, indexStatus: "lagging" },
  });
  fireEvent.click(await button("取消关注"));
  await screen.findByText("暂无记录");
  const item = { asset: second, name: "第二项", follow: "following" };
  vi.stubGlobal("fetch", async (req: Request) =>
    Response.json(
      req.url.endsWith("/summary")
        ? {
            item,
            owners: [],
            domains: [],
            unavailable: [],
            canChangeFollow: true,
          }
        : req.url.endsWith("/stats")
          ? { total: 1, table: 1, database: 0 }
          : {
              items: [item],
              issues: [],
              pageState: "end",
              more: false,
              overflow: false,
            },
    ),
  );
  fireEvent.change(screen.getByRole("searchbox"), {
    target: { value: "other" },
  });
  fireEvent.click(await button("取消关注"));
  await screen.findByText("无匹配结果");
  fireEvent.click(screen.getByRole("tab", { name: "我的数据" }));
  await screen.findByText("资产信息");
  const checks = screen.getAllByRole("button", { name: /重新核对/ });
  expect(checks).toHaveLength(2);
  read.mockResolvedValue({ following: false, indexStatus: "synced" });
  fireEvent.click(checks[0]);
  await waitFor(() =>
    expect(screen.getAllByRole("button", { name: /重新核对/ })).toHaveLength(1),
  );
  fireEvent.click(await button("重新核对"));
  await waitFor(() => expect(screen.queryByText(/列表同步中/)).toBeNull());
  expect(read.mock.calls.map(([key]) => key)).toEqual([id, second.id]);
  expect(changeOwned).toHaveBeenCalledTimes(2);
});

it("撤权时中止同范围在途读取，隐藏旧提示及统计", async () => {
  const { changeOwned, read } = view();
  changeOwned.mockRejectedValueOnce(new ApiFailure(504));
  fireEvent.click(await button("关注"));
  read.mockRejectedValueOnce(new ApiFailure(403));
  fireEvent.click(await button("重新核对"));
  await screen.findByText("无权查看当前内容");
  expect(screen.queryByText(/待核对|拥有的资产/)).toBeNull();
  expect(changeOwned).toHaveBeenCalledTimes(1);
  expect(read.mock.calls[0][1].aborted).toBe(true);
});

it("服务端撤下写能力后明确提示未配置，不把未发出的写入当作待核对", async () => {
  const { changeOwned, read } = view();
  changeOwned.mockRejectedValueOnce(
    new ApiFailure(503, {
      code: "mydata.unconfigured",
      message: "未配置",
      trace_id: "trace",
      details: {},
    }),
  );
  fireEvent.click(await button("关注"));
  await screen.findByText("我的数据与关注尚未配置");
  expect(screen.queryByRole("button", { name: "关注" })).toBeNull();
  expect(screen.queryByRole("button", { name: "重新核对" })).toBeNull();
  expect(screen.queryByLabelText("已关注")).toBeNull();
  expect(changeOwned).toHaveBeenCalledTimes(1);
  expect(read).not.toHaveBeenCalled();
});

it("确认后下一次结果未知时保留上一次已确认的星标和互斥", async () => {
  const { changeOwned, read } = view();
  changeOwned.mockResolvedValueOnce({
    ...saved,
    relation: { following: true, indexStatus: "synced" },
  });
  fireEvent.click(await button("关注"));
  await screen.findByText("已关注");
  changeOwned.mockRejectedValueOnce(new ApiFailure(504));
  fireEvent.click(await button("取消关注"));
  await screen.findByText("关注结果待核对");
  expect(screen.getByLabelText("已关注")).toBeInTheDocument();
  read.mockResolvedValueOnce({ following: false, indexStatus: "synced" });
  fireEvent.click(await button("重新核对"));
  expect(await button("关注")).toBeEnabled();
  expect(changeOwned).toHaveBeenCalledTimes(2);
});
