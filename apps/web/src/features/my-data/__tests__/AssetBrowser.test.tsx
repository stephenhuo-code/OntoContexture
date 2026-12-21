import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { assetsSection } from "../section";
import type { Search } from "../api";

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

it("筛选保留仍有效的选择，失效才回到首项，统计不重取", async () => {
  const other = {
    ...item,
    name: "成本",
    asset: {
      ...item.asset,
      id: "00000000-0000-4000-a000-000000000002",
      fqn: "s.d.b",
    },
  };
  const stats = vi.fn(() => Response.json(count));
  vi.stubGlobal("fetch", async (req: Request) => {
    if (req.url.endsWith("stats")) return stats();
    const body = await req.json();
    if (req.url.endsWith("summary")) {
      const selected = body.asset.id === other.asset.id ? other : item;
      return Response.json({
        ...brief,
        item: selected,
        description: selected.name + "摘要",
      });
    }
    return Response.json({
      ...end,
      items: body.keyword === "收入" ? [item] : [item, other],
    });
  });
  mount();
  await screen.findByText("收入摘要");
  fireEvent.click(screen.getByText("成本"));
  await screen.findByText("成本摘要");
  fireEvent.change(screen.getByRole("combobox"), {
    target: { value: "table" },
  });
  await screen.findByText("成本摘要");
  fireEvent.change(screen.getByRole("searchbox"), {
    target: { value: "收入" },
  });
  await screen.findByText("收入摘要");
  expect(screen.queryByText("成本摘要")).toBeNull();
  expect(stats).toHaveBeenCalledTimes(1);
});

it("摘要同 ID 但类型或全名不一致时清空并提示重查", async () => {
  vi.stubGlobal("fetch", async (req: Request) => {
    if (req.url.endsWith("stats")) return Response.json(count);
    if (req.url.endsWith("summary"))
      return Response.json({
        ...brief,
        item: { ...item, asset: { ...item.asset, fqn: "renamed" } },
      });
    return Response.json(end);
  });
  mount();
  await screen.findByText("资产已变更");
  expect(screen.queryByText("财务部")).toBeNull();
  expect(screen.getByText("重新检索")).toBeEnabled();
});

it("中断保留旧页并能重启首页，无能力与空集分开提示", async () => {
  const queries: Search[] = [];
  vi.stubGlobal("fetch", async (req: Request) => {
    if (req.url.endsWith("stats")) return Response.json(count);
    if (req.url.endsWith("summary")) return Response.json(brief);
    const q: Search = await req.json();
    queries.push(q);
    if (q.page === 2)
      return Response.json({
        ...end,
        items: [],
        pageState: "interrupted",
        stopReason: "drift",
        overflow: null,
      });
    if (q.type === "tag")
      return Response.json({
        ...end,
        items: [],
        issues: [{ type: "tag", reason: "unsupported" }],
      });
    return Response.json({ ...end, more: true, pageState: "next", prefix });
  });
  mount();
  await screen.findByText("财务部");
  fireEvent.click(screen.getByText("下一页"));
  await screen.findByText(/结果顺序已变化/);
  expect(screen.getByText("财务部")).toBeVisible();
  fireEvent.click(screen.getByText("重新检索"));
  await screen.findByText("财务部");
  expect(queries.at(-1)).toEqual({ tab: "owned", page: 1 });
  fireEvent.click(screen.getByRole("tab", { name: "关注" }));
  fireEvent.change(screen.getByRole("combobox"), { target: { value: "tag" } });
  await screen.findByText(/不支持读取关注关系/);
  expect(screen.queryByText("无匹配结果")).toBeNull();
});

it("未配置可重试，重试期间显示加载，失权清除内容", async () => {
  let attempts = 0;
  vi.stubGlobal("fetch", async (req: Request) => {
    if (req.url.endsWith("stats")) return Response.json(count);
    if (!attempts++)
      return Response.json(
        { code: "mydata.unconfigured", message: "尚未配置" },
        { status: 503 },
      );
    return error(403);
  });
  mount();
  expect(screen.getByText("加载中…")).toBeInTheDocument();
  await screen.findByText(/我的数据与关注尚未配置/);
  fireEvent.click(screen.getByRole("button", { name: "重试" }));
  await screen.findByText("无权查看当前内容");
  expect(screen.queryByRole("searchbox")).toBeNull();
  expect(screen.queryByText("10001")).toBeNull();
});

it("范围证据不足时明确提示并可重读，不误报无结果", async () => {
  let reads = 0;
  vi.stubGlobal("fetch", async (req: Request) => {
    if (req.url.endsWith("stats")) return Response.json(count);
    if (req.url.endsWith("summary")) return Response.json(brief);
    return ++reads === 1
      ? Response.json(
          { code: "mydata.unverified", message: "不透传" },
          { status: 503 },
        )
      : Response.json(end);
  });
  mount();
  await screen.findByText("暂时无法核实资产范围");
  expect(screen.queryByText(/无匹配|不透传/)).toBeNull();
  fireEvent.click(screen.getByText("重试"));
  await screen.findByText("财务部");
  expect(reads).toBe(2);
});

it("关注混合范围已核实为空时同时说明不支持的类型", async () => {
  vi.stubGlobal("fetch", async (req: Request) => {
    if (req.url.endsWith("stats")) return Response.json(count);
    if (req.url.endsWith("summary")) return Response.json(brief);
    const q = (await req.json()) as Search;
    if (q.tab === "owned") return Response.json(end);
    return Response.json({
      ...end,
      items: [],
      issues: [{ type: "tag", reason: "unsupported" }],
    });
  });
  mount();
  await screen.findByText("财务部");
  fireEvent.click(screen.getByRole("tab", { name: "关注" }));
  await screen.findByText(/不支持读取关注关系/);
  expect(screen.getByText("暂无记录")).toBeInTheDocument();
});
