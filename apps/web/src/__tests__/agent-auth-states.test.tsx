// T078：登录过期（BFF 401 或 Agent 委托身份失效）时提示「登录已过期」与「重新登录」，会话与消息保留（FR-021）
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { hit, openAssets, page, stubAssets } from "./assets-fixtures";
import { SESSION, callItem, outputItem, userItem } from "./agent-fixtures";
import { sessionExpired } from "../features/agent/model";

afterEach(() => vi.unstubAllGlobals());

function stub(extra: Parameters<typeof stubAssets>[0]) {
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
  ]);
}

it("发送时 BFF 返回 auth.session_expired：提示登录已过期并提供重新登录，输入保留", async () => {
  stub([
    { path: "/bff/v1/assistant/sessions", body: { items: [] } },
    {
      method: "POST",
      path: "/bff/v1/assistant/sessions",
      status: 401,
      body: {
        code: "auth.session_expired",
        message: "登录已过期",
        trace_id: "t",
      },
    },
  ]);
  openAssets();
  await userEvent.click(
    await screen.findByRole("button", { name: "页面助手" }),
  );
  const panel = screen.getByRole("complementary", { name: "页面助手" });
  await userEvent.type(
    within(panel).getByRole("textbox", { name: "输入问题" }),
    "问题{Enter}",
  );
  const banner = await within(panel).findByRole("alert");
  expect(banner).toHaveTextContent("登录已过期");
  expect(
    within(banner).getByRole("link", { name: "重新登录" }),
  ).toHaveAttribute(
    "href",
    expect.stringContaining("/bff/v1/auth/login?return_to="),
  );
  expect(within(panel).getByRole("textbox", { name: "输入问题" })).toHaveValue(
    "问题",
  );
});

it("Agent 工具因委托身份失效而失败时同样提示登录过期，历史消息保留", async () => {
  stub([
    { path: "/bff/v1/assistant/sessions", body: { items: [SESSION] } },
    {
      path: `/bff/v1/assistant/sessions/${SESSION.session_id}/items`,
      body: {
        items: [
          userItem("u1", "这张表？"),
          callItem("c1", "metadata__get_entity_details", { fqn: "x" }, "k1"),
          outputItem(
            "o1",
            "k1",
            "Error: SessionExpired: 织境登录已过期，请重新登录后再试",
          ),
        ],
      },
    },
  ]);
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
  expect(await within(panel).findByText("这张表？")).toBeVisible();
  expect(within(panel).getByRole("alert")).toHaveTextContent("登录已过期");
});

it("识别委托身份失效的工具输出", () => {
  expect(sessionExpired("Error: auth.session_expired")).toBe(true);
  expect(sessionExpired("Error: 织境登录已过期，请重新登录后再试")).toBe(true);
  expect(sessionExpired("Error: permission denied")).toBe(false);
  expect(sessionExpired(null)).toBe(false);
});
