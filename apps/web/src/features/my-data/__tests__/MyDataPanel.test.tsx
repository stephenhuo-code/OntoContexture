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
