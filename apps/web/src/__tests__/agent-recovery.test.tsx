// T082：停止后保留已生成内容并标注「已停止生成」；进行中工具标为已取消；断线时提示重连并禁止发送（FR-010、FR-014）
import { act, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { hit, openAssets, page, stubAssets } from "./assets-fixtures";
import { SESSION, assistantItem, callItem, userItem } from "./agent-fixtures";

class FakeEventSource {
  static last: FakeEventSource | null = null;
  onmessage: (() => void) | null = null;
  onerror: (() => void) | null = null;
  onopen: (() => void) | null = null;
  constructor(public url: string) {
    FakeEventSource.last = this;
  }
  addEventListener() {}
  close() {}
}

beforeEach(() => vi.stubGlobal("EventSource", FakeEventSource));
afterEach(() => vi.unstubAllGlobals());

function stub(status: string) {
  return stubAssets([
    {
      path: "/bff/v1/assistant/sessions",
      body: { items: [{ ...SESSION, status }] },
    },
    {
      path: `/bff/v1/assistant/sessions/${SESSION.session_id}/items`,
      body: {
        items: [
          userItem("u1", "长问题"),
          assistantItem("a1", "已经生成的一部分"),
          callItem("c1", "data__mes_sql", { sql: "SELECT 1" }, "k1"),
        ],
      },
    },
    {
      method: "POST",
      path: `/bff/v1/assistant/sessions/${SESSION.session_id}/interrupt`,
      status: 202,
      body: {},
    },
    { method: "POST", path: "/bff/v1/assets/search", body: page([hit()]) },
    {
      method: "POST",
      path: "/bff/v1/assets/type-counts",
      body: { counts: [] },
    },
    {
      path: /\/bff\/v1\/assets\/summary\//,
      body: {
        ref: hit().ref,
        name: "work_order",
        description: "",
        governance: hit().governance,
        columns: [],
      },
    },
  ]);
}

async function openSession() {
  openAssets();
  await userEvent.click(
    await screen.findByRole("button", { name: "页面助手" }),
  );
  const panel = screen.getByRole("complementary", { name: "页面助手" });
  await userEvent.click(
    within(panel).getByRole("button", { name: "历史会话" }),
  );
  await userEvent.click(
    await within(panel).findByRole("button", { name: SESSION.title }),
  );
  return panel;
}

it("会话已停止：保留已生成内容，进行中的工具标为已取消", async () => {
  stub("idle");
  const panel = await openSession();
  expect(await within(panel).findByText("已经生成的一部分")).toBeVisible();
  expect(within(panel).getByText("已取消")).toBeInTheDocument();
});

it("停止生成：调用中断并标注「已停止生成」", async () => {
  const calls = stub("running");
  const panel = await openSession();
  await userEvent.click(
    await within(panel).findByRole("button", { name: "停止" }),
  );
  expect(
    calls.some((c) => c.method === "POST" && c.path.endsWith("/interrupt")),
  ).toBe(true);
  expect(await within(panel).findByText("已停止生成")).toBeVisible();
});

it("连接中断时提示正在重连并禁止发送；恢复后可发送", async () => {
  stub("idle");
  const panel = await openSession();
  await within(panel).findByText("已经生成的一部分");
  await userEvent.type(
    within(panel).getByRole("textbox", { name: "输入问题" }),
    "追问",
  );
  act(() => FakeEventSource.last?.onerror?.());
  expect(within(panel).getByRole("status")).toHaveTextContent(
    "连接中断，正在重连",
  );
  expect(within(panel).getByRole("button", { name: "发送" })).toBeDisabled();
  act(() => FakeEventSource.last?.onopen?.());
  expect(within(panel).queryByText("连接中断，正在重连…")).toBeNull();
  expect(within(panel).getByRole("button", { name: "发送" })).toBeEnabled();
});

it("服务端本轮失败（如沙箱未能启动）时结束「处理中」并如实提示", async () => {
  stubAssets([
    {
      path: "/bff/v1/assistant/sessions",
      body: { items: [{ ...SESSION, status: "failed" }] },
    },
    {
      path: `/bff/v1/assistant/sessions/${SESSION.session_id}/items`,
      body: { items: [userItem("u1", "长问题")] },
    },
    { method: "POST", path: "/bff/v1/assets/search", body: page([hit()]) },
    {
      method: "POST",
      path: "/bff/v1/assets/type-counts",
      body: { counts: [] },
    },
    {
      path: /\/bff\/v1\/assets\/summary\//,
      body: {
        ref: hit().ref,
        name: "work_order",
        description: "",
        governance: hit().governance,
        columns: [],
      },
    },
  ]);
  const panel = await openSession();
  expect(
    await within(panel).findByText(
      "本轮运行失败，请重试；如持续失败请联系管理员",
    ),
  ).toBeVisible();
  expect(within(panel).queryByText("正在处理…")).toBeNull();
});
