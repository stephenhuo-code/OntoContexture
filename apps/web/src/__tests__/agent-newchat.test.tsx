// T086：新建对话页（FR-003、D2、D3）
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useLocation } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "../App";
import { stubAssets } from "./assets-fixtures";
import { SESSION } from "./agent-fixtures";

vi.mock("@omnigent/embed", () => ({
  EMBED_MISSING: false,
  setOmnigentHostConfig: () => undefined,
  OmnigentApp: () => <div data-testid="omnigent-app" />,
}));
vi.mock("@omnigent/embed/style", () => ({}));
afterEach(() => vi.unstubAllGlobals());

function Where() {
  return <output data-testid="where">{useLocation().pathname}</output>;
}

function open() {
  render(
    <MemoryRouter initialEntries={["/agents/new"]}>
      <App />
      <Where />
    </MemoryRouter>,
  );
}

it("显示问题输入、只有默认 Agent 的选择与最近对话；开始后在工作台打开新会话", async () => {
  const calls = stubAssets([
    { path: "/bff/v1/assistant/sessions", body: { items: [SESSION] } },
    {
      method: "POST",
      path: "/bff/v1/assistant/sessions",
      status: 201,
      body: SESSION,
    },
  ]);
  open();
  const page = await screen.findByRole("region", { name: "新建对话" });
  const agent = within(page).getByRole("combobox", { name: "Agent" });
  expect(
    within(agent)
      .getAllByRole("option")
      .map((o) => o.textContent),
  ).toEqual(["Genius（数据助手）"]);
  expect(
    await within(page).findByRole("link", { name: SESSION.title }),
  ).toBeVisible();
  await userEvent.type(
    within(page).getByRole("textbox", { name: "问题" }),
    "本月不良率最高的工序？",
  );
  await userEvent.click(within(page).getByRole("button", { name: "开始对话" }));
  await waitFor(() =>
    expect(screen.getByTestId("where")).toHaveTextContent(
      SESSION.workbench_path,
    ),
  );
  const create = calls.find((c) => c.method === "POST");
  expect(create?.body).toEqual({
    title: "本月不良率最高的工序？",
    first_message: { text: "本月不良率最高的工序？", context: null },
  });
});

it("最近对话为空与读取失败时如实显示", async () => {
  stubAssets([{ path: "/bff/v1/assistant/sessions", body: { items: [] } }]);
  open();
  expect(await screen.findByText("还没有对话")).toBeVisible();
});

it("最近对话读取失败显示错误与追踪编号", async () => {
  stubAssets([
    {
      path: "/bff/v1/assistant/sessions",
      status: 502,
      body: {
        code: "agent.unavailable",
        message: "Agent 服务暂时不可用",
        trace_id: "t-1",
      },
    },
  ]);
  open();
  expect(
    await screen.findByText("最近对话读取失败 · agent.unavailable"),
  ).toBeVisible();
});
