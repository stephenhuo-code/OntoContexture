import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { assetsSection } from "./section";
import type { Search } from "./api";

const Panel = assetsSection.component;
function mount() {
  const props = {
    scope: {
      session: "a",
      tenant: "b",
      user: "c",
      persona: null,
      domain: "销售",
      epoch: 1,
      membership: "d",
      authorization: "e",
    },
    signal: new AbortController().signal,
    pickDomain: vi.fn(async () => "客户"),
    applyDomain: vi.fn(async () => {
      throw new Error("保存失败");
    }),
  };
  render(<Panel {...props} />);
  return props;
}
const item = {
  asset: {
    id: "00000000-0000-4000-a000-000000000001",
    entityType: "table",
    fqn: "s.d.a",
  },
  name: "收入",
  follow: "following",
};
const end = {
  pageState: "end",
  items: [item],
  issues: [],
  more: false,
  overflow: false,
};
const brief = {
  item,
  owners: [{ id: "1", type: "team", displayName: "财务部" }],
  domains: [],
  canChangeFollow: false,
  unavailable: [],
};
const count = { total: 10001, table: 10001, database: 0 };
const prefix = "c".repeat(64);
const error = (status: number) =>
  Response.json({ message: "error", code: "mydata.read_failed" }, { status });
afterEach(() => vi.unstubAllGlobals());
it("keeps verified rows on later failures, retries the same prefix and navigates back", async () => {
  let attempts = 0;
  vi.stubGlobal("fetch", async (req: Request) => {
    if (req.url.endsWith("stats")) return Response.json(count);
    if (req.url.endsWith("summary")) return Response.json(brief);
    const q = (await req.json()) as Search;
    if (q.page === 2 && q.priorPrefix === prefix) {
      attempts++;
      return attempts === 1 ? error(502) : Response.json(end);
    }
    return Response.json({
      ...end,
      more: true,
      pageState: "next",
      prefix,
      overflow: true,
    });
  });
  const props = mount();
  expect(await screen.findByText("财务部")).toBeInTheDocument();
  fireEvent.click(screen.getByText("下一页"));
  expect(await screen.findByText(/加载失败/)).toBeInTheDocument();
  expect(screen.getByText("财务部")).toBeInTheDocument();
  expect(screen.getByText(/10,000/)).toBeInTheDocument();
  fireEvent.click(screen.getByText("重试"));
  await screen.findByText("第 2 页");
  fireEvent.click(screen.getByText("销售"));
  await screen.findByText("保存失败");
  expect(props.applyDomain).toHaveBeenCalledWith("客户", { tab: "owned" });
  expect(screen.getByText("第 2 页")).toBeInTheDocument();
  fireEvent.click(screen.getByText("上一页"));
  await screen.findByText("第 1 页");
});
it("clears no-match filters and handles independent detail failure", async () => {
  let failed = false;
  vi.stubGlobal("fetch", async (req: Request) => {
    if (req.url.endsWith("stats")) return Response.json(count);
    if (req.url.endsWith("summary")) {
      if (!failed) {
        failed = true;
        return error(502);
      }
      return Response.json(brief);
    }
    return Response.json({
      ...end,
      items: ((await req.json()) as Search).keyword ? [] : [item],
    });
  });
  mount();
  fireEvent.click(await screen.findByText("重试摘要"));
  expect(await screen.findByText("暂无描述")).toBeInTheDocument();
  fireEvent.change(screen.getByRole("searchbox"), { target: { value: "x" } });
  fireEvent.click(await screen.findByText("清除筛选"));
  expect(await screen.findByText("财务部")).toBeInTheDocument();
});
it("revokes the whole panel if a stats retry loses access", async () => {
  let read = false;
  vi.stubGlobal("fetch", async (req: Request) => {
    if (req.url.endsWith("stats")) {
      if (read) return error(403);
      read = true;
      return error(502);
    }
    return Response.json(req.url.endsWith("summary") ? brief : end);
  });
  mount();
  await screen.findByText("财务部");
  fireEvent.click(screen.getByText("重试统计"));
  await waitFor(() =>
    expect(screen.getByRole("alert")).toHaveTextContent("无权"),
  );
  expect(screen.queryByText("财务部")).toBeNull();
});
