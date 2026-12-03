// T048：页面助手入口、附带上下文与消息显示（spec 界面基线第 2–3 条、FR-001、FR-006、FR-007）
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import {
  TABLE_FQN,
  hit,
  openAssets,
  page,
  stubAssets,
} from "./assets-fixtures";
import { CTX, SESSION, assistantItem, userItem } from "./agent-fixtures";

afterEach(() => vi.unstubAllGlobals());

const user = () => userEvent.setup();

function stub(extra: Parameters<typeof stubAssets>[0] = []) {
  // 额外路由放在前面：按顺序匹配，先命中者生效
  return stubAssets([
    ...extra,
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
    { path: "/bff/v1/assistant/sessions", body: { items: [] } },
  ]);
}

it("顶栏「页面助手」开关打开侧栏并替代摘要面板，关闭后摘要恢复", async () => {
  stub();
  openAssets();
  expect(
    await screen.findByRole("complementary", { name: "资产摘要" }),
  ).toBeVisible();
  await user().click(screen.getByRole("button", { name: "页面助手" }));
  expect(screen.getByRole("complementary", { name: "页面助手" })).toBeVisible();
  expect(screen.queryByRole("complementary", { name: "资产摘要" })).toBeNull();
  await user().click(screen.getByRole("button", { name: "关闭页面助手" }));
  expect(
    await screen.findByRole("complementary", { name: "资产摘要" }),
  ).toBeVisible();
});

it("「就此资产提问」打开助手并附带该资产，可移除与恢复", async () => {
  stub();
  openAssets();
  await user().click(
    await screen.findByRole("button", { name: "就此资产提问" }),
  );
  const panel = screen.getByRole("complementary", { name: "页面助手" });
  expect(
    within(panel).getByText(`发送时附带：数据表 生产工单 · ${TABLE_FQN}`, {
      exact: false,
    }),
  ).toBeVisible();
  await user().click(
    within(panel).getByRole("button", { name: "移除附带的资产" }),
  );
  expect(
    within(panel).getByText("不附带页面上下文", { exact: false }),
  ).toBeVisible();
  await user().click(
    within(panel).getByRole("button", { name: "附带当前资产" }),
  );
  expect(
    within(panel).getByText("发送时附带：", { exact: false }),
  ).toBeVisible();
});

it("未选中资产时提示不附带", async () => {
  stubAssets([
    { method: "POST", path: "/bff/v1/assets/search", body: page([]) },
    {
      method: "POST",
      path: "/bff/v1/assets/type-counts",
      body: { counts: [] },
    },
    { path: "/bff/v1/assistant/sessions", body: { items: [] } },
  ]);
  openAssets();
  await user().click(await screen.findByRole("button", { name: "页面助手" }));
  expect(
    screen.getByText("未选中资产，本条消息不附带页面上下文"),
  ).toBeVisible();
});

it("发送：新建会话并附带上下文；Enter 发送，Shift+Enter 换行", async () => {
  const calls = stub([
    {
      method: "POST",
      path: "/bff/v1/assistant/sessions",
      status: 201,
      body: SESSION,
    },
    {
      path: `/bff/v1/assistant/sessions/${SESSION.session_id}/items`,
      body: { items: [] },
    },
  ]);
  openAssets();
  await user().click(
    await screen.findByRole("button", { name: "就此资产提问" }),
  );
  const box = screen.getByRole("textbox", { name: "输入问题" });
  await user().type(box, "第一行{Shift>}{Enter}{/Shift}第二行");
  expect(box).toHaveValue("第一行\n第二行");
  await user().type(box, "{Enter}");
  await waitFor(() =>
    expect(
      calls.some(
        (c) => c.method === "POST" && c.path === "/bff/v1/assistant/sessions",
      ),
    ).toBe(true),
  );
  const create = calls.find(
    (c) => c.method === "POST" && c.path === "/bff/v1/assistant/sessions",
  );
  expect(create?.body).toEqual({
    title: "第一行\n第二行",
    first_message: { text: "第一行\n第二行", context: CTX },
  });
});

it("用户消息显示发送时的上下文；切换资产后历史消息不变", async () => {
  stub([
    {
      path: "/bff/v1/assistant/sessions",
      body: { items: [SESSION] },
    },
    {
      path: `/bff/v1/assistant/sessions/${SESSION.session_id}/items`,
      body: {
        items: [
          userItem("u1", "这张表做什么用？"),
          assistantItem("a1", "这是生产工单主表。"),
          userItem("u2", "随便问问", null),
        ],
      },
    },
  ]);
  openAssets();
  await user().click(await screen.findByRole("button", { name: "页面助手" }));
  await user().click(screen.getByRole("button", { name: "历史会话" }));
  await user().click(
    await screen.findByRole("button", { name: SESSION.title }),
  );
  const messages = await screen.findByRole("list", { name: "消息" });
  expect(
    within(messages).getByText(`附带：数据表 生产工单 · ${TABLE_FQN}`),
  ).toBeVisible();
  expect(within(messages).getByText("这是生产工单主表。")).toBeVisible();
  expect(within(messages).getByText("未附带页面上下文")).toBeVisible();
});

it("服务不可用时如实提示，不显示示例回答", async () => {
  stub([
    {
      method: "POST",
      path: "/bff/v1/assistant/sessions",
      status: 502,
      body: {
        code: "agent.unavailable",
        message: "Agent 服务暂时不可用",
        trace_id: "t-9",
      },
    },
  ]);
  openAssets();
  await user().click(
    await screen.findByRole("button", { name: "就此资产提问" }),
  );
  await user().type(
    screen.getByRole("textbox", { name: "输入问题" }),
    "问题{Enter}",
  );
  const panel = screen.getByRole("complementary", { name: "页面助手" });
  const alert = await within(panel).findByRole("alert");
  expect(alert).toHaveTextContent("Agent 服务暂时不可用");
  expect(alert).toHaveTextContent("t-9");
  expect(
    within(panel).queryByRole("list", { name: "消息" }),
  ).toBeEmptyDOMElement();
});
