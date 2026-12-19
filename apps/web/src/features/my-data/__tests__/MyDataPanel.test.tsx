import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { MyDataPanel } from "../MyDataPanel";

const scope = {
  session: "a",
  tenant: "t",
  user: "u",
  persona: null,
  domain: "销售",
  membership: "m",
  authorization: "v",
  epoch: 1,
};
const item = {
  name: "sales",
  displayName: "订单",
  asset: {
    id: "81bea60c-4599-49a5-a861-b04804327274",
    entityType: "table",
    fqn: "svc.db.sales",
  },
  follow: "absent",
};
const page = {
  items: [item],
  issues: [],
  overflow: false,
  more: false,
  pageState: "end",
};
function setup() {
  const stats = vi.fn(() => ({ table: 1, total: null, database: 0 }));
  const query = vi.fn(async (_body: unknown) => page);
  vi.stubGlobal("fetch", async (req: Request) => {
    const path = new URL(req.url).pathname;
    if (path.endsWith("/stats")) return Response.json(stats());
    if (path.endsWith("/summary"))
      return Response.json({
        item,
        owners: [],
        domains: [],
        unavailable: [],
        description: "交易明细",
        canChangeFollow: false,
      });
    if (path.endsWith("/search"))
      return Response.json(await query(await req.json()));
    throw new Error("unexpected write");
  });
  const host = new AbortController();
  const props = {
    scope,
    signal: host.signal,
    pickDomain: vi.fn(),
    applyDomain: vi.fn(),
  };
  const result = render(<MyDataPanel {...props} />);
  return { stats, query, props, ...result };
}
afterEach(() => vi.unstubAllGlobals());
it("keeps independent statistics while changing local search and clears invalid input", async () => {
  const { stats, query } = setup();
  expect(await screen.findByText("交易明细")).toBeInTheDocument();
  expect(screen.getByText(/暂时无法核实/)).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "已关注" })).toBeNull();
  const box = screen.getByRole("searchbox");
  fireEvent.change(box, { target: { value: "  " + "界".repeat(200) + " " } });
  await waitFor(() =>
    expect(query).toHaveBeenCalledWith(
      expect.objectContaining({ keyword: "界".repeat(200) }),
    ),
  );
  fireEvent.change(box, { target: { value: "界".repeat(201) } });
  expect(screen.getByText(/最多 200/)).toBeInTheDocument();
  expect(screen.queryByText("交易明细")).toBeNull();
  expect(stats).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByRole("tab", { name: "关注" }));
  expect(screen.queryByText("拥有的资产")).toBeNull();
  expect(box).toHaveValue("");
  await waitFor(() =>
    expect(query).toHaveBeenCalledWith({ tab: "following", page: 1 }),
  );
});
it("does not retain prior identity during a new load", async () => {
  const { props, rerender } = setup();
  await screen.findByText("交易明细");
  vi.stubGlobal("fetch", () => new Promise(() => {}));
  rerender(<MyDataPanel {...props} scope={{ ...scope, user: "new" }} />);
  expect(screen.queryByText("交易明细")).toBeNull();
});
it("handles interruptions separately from empty results", async () => {
  const { query } = setup();
  await screen.findByText("交易明细");
  query.mockResolvedValueOnce({
    ...page,
    items: [],
    pageState: "interrupted",
    stopReason: "drift",
  } as typeof page);
  fireEvent.change(screen.getByRole("combobox"), { target: { value: "tag" } });
  expect(await screen.findByText(/重新检索/)).toBeInTheDocument();
  expect(screen.queryByText("暂无记录")).toBeNull();
  expect(screen.getByText(/单独搜索分类标签/)).toBeInTheDocument();
});

it("discards older matches and normalizes blank keywords before combining type", async () => {
  const { query } = setup();
  await screen.findByText("交易明细");
  const input = screen.getByRole("searchbox");
  fireEvent.change(input, { target: { value: "   " } });
  fireEvent.change(screen.getByRole("combobox"), {
    target: { value: "table" },
  });
  await waitFor(() =>
    expect(query).toHaveBeenCalledWith({
      tab: "owned",
      page: 1,
      type: "table",
    }),
  );
  let finish: (value: typeof page) => void = () => {};
  query.mockImplementationOnce(
    () =>
      new Promise<typeof page>((resolve) => {
        finish = resolve;
      }),
  );
  fireEvent.change(input, { target: { value: " old " } });
  await waitFor(() =>
    expect(query).toHaveBeenCalledWith({
      tab: "owned",
      page: 1,
      type: "table",
      keyword: "old",
    }),
  );
  fireEvent.change(input, { target: { value: " new " } });
  await waitFor(() =>
    expect(query).toHaveBeenCalledWith({
      tab: "owned",
      page: 1,
      type: "table",
      keyword: "new",
    }),
  );
  await screen.findByText("交易明细");
  finish({ ...page, items: [] });
  await waitFor(() => expect(screen.getByText("交易明细")).toBeInTheDocument());
  expect(screen.queryByText("无匹配结果")).toBeNull();
});

it.each(["ok", "timeout", "malformed", "denied", "approval"])(
  "使用正式关注路径，核对时绝不重发 %s",
  async (mode) => {
    const requests: Request[] = [];
    let following = false;
    vi.stubGlobal("fetch", async (r: Request) => {
      const path = new URL(r.url).pathname;
      if (path.endsWith("/stats"))
        return Response.json({ total: 1, table: 1, database: 0 });
      if (path.endsWith("/search")) return Response.json(page);
      if (path.endsWith("/summary"))
        return Response.json({
          item,
          owners: [],
          domains: [],
          unavailable: [],
          canChangeFollow: true,
        });
      requests.push(r);
      if (r.method === "GET")
        return Response.json({ following, indexStatus: "synced" });
      if (mode === "denied")
        return Response.json(
          { code: "mydata.denied", message: "拒绝", trace_id: "trace" },
          { status: 403 },
        );
      if (mode === "approval")
        return Response.json({
          outcome: { status: "in_progress" },
          relation: { following: false, indexStatus: "synced" },
        });
      following = r.method === "PUT";
      if (mode === "timeout") throw new Error("unconfirmed");
      if (mode === "malformed")
        return Response.json({ outcome: { status: "completed" } });
      return Response.json({
        outcome: { status: "completed" },
        relation: { following, indexStatus: "lagging" },
      });
    });
    render(
      <MyDataPanel
        scope={scope}
        signal={new AbortController().signal}
        pickDomain={vi.fn()}
        applyDomain={vi.fn()}
      />,
    );
    await screen.findByText("资产信息");
    fireEvent.click(screen.getByRole("button", { name: "关注" }));
    if (mode === "denied") {
      await screen.findByText("无权查看当前内容");
      expect(screen.queryByText("资产信息")).toBeNull();
    } else {
      const check = await screen.findByRole("button", { name: "重新核对" });
      if (mode === "timeout" || mode === "malformed")
        expect(screen.getByText("关注结果待核对")).toBeVisible();
      fireEvent.click(check);
      await waitFor(() =>
        expect(requests.map((r) => r.method)).toEqual(["PUT", "GET"]),
      );
      if (mode === "approval") {
        expect(screen.queryByRole("button", { name: "关注" })).toBeNull();
      } else {
        fireEvent.click(
          await screen.findByRole("button", { name: "取消关注" }),
        );
        await waitFor(() =>
          expect(requests.map((r) => r.method)).toEqual([
            "PUT",
            "GET",
            "DELETE",
          ]),
        );
      }
    }
    expect(requests[0].method).toBe("PUT");
    for (const r of requests) {
      expect(new URL(r.url).pathname).toBe(
        "/bff/v1/my-data/tables/" + item.asset.id + "/follow",
      );
      expect(new URL(r.url).search).toBe("");
      expect(r.body).toBeNull();
      expect(r.headers.has("X-My-Data-Recheck")).toBe(false);
    }
  },
);
