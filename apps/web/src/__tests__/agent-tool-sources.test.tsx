// T049：工具调用块与来源区（FR-008）——由会话条目推导，不补造
import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { expect, it } from "vitest";
import type { SessionItem } from "@contexture/ts-api";
import { TABLE_FQN } from "./assets-fixtures";
import { buildTurns, toolName } from "../features/agent/model";
import { MessageList } from "../features/agent/MessageList";
import {
  callItem,
  outputItem,
  userItem,
  assistantItem,
} from "./agent-fixtures";

const items = (xs: unknown[]) => xs as SessionItem[];

it("去掉 Omnigent 的 MCP 服务器前缀", () => {
  expect(toolName("metadata__get_entity_details")).toBe("get_entity_details");
  expect(toolName("load_skill")).toBe("load_skill");
});

it("工具状态：完成、失败、进行中、已取消", () => {
  const xs = items([
    userItem("u1", "q"),
    callItem(
      "c1",
      "metadata__get_entity_details",
      { entityType: "table", fqn: TABLE_FQN },
      "k1",
    ),
    outputItem("o1", "k1", '{"name":"work_order"}'),
    callItem("c2", "data__mes_sql", { sql: "SELECT 1" }, "k2"),
    outputItem("o2", "k2", "Error: permission denied"),
    callItem("c3", "metadata__get_entity_lineage", { fqn: TABLE_FQN }, "k3"),
  ]);
  const status = (running: boolean) =>
    buildTurns(xs, running)[0].entries.flatMap((e) =>
      e.kind === "tool" ? [e.call.status] : [],
    );
  expect(status(true)).toEqual(["completed", "failed", "running"]);
  expect(status(false)).toEqual(["completed", "failed", "cancelled"]);
});

it("来源区只列实际读取成功的资产与数据源，同一资产只列一次", () => {
  const xs = items([
    userItem("u1", "q"),
    callItem(
      "c1",
      "metadata__get_entity_details",
      { entityType: "table", fqn: TABLE_FQN },
      "k1",
    ),
    outputItem("o1", "k1", "{}"),
    callItem(
      "c2",
      "metadata__get_entity_details",
      { entityType: "table", fqn: TABLE_FQN },
      "k2",
    ),
    outputItem("o2", "k2", "{}"),
    callItem("c3", "data__mes_sql", { sql: "SELECT 1" }, "k3"),
    outputItem("o3", "k3", '{"a":1}\n{"a":2}'),
    callItem(
      "c4",
      "metadata__get_entity_details",
      { entityType: "table", fqn: "x.y.z.failed" },
      "k4",
    ),
    outputItem("o4", "k4", "Error: not found"),
    assistantItem("a1", "回答"),
  ]);
  const [turn] = buildTurns(xs, false);
  expect(
    turn.sources.map((s) =>
      s.kind === "om_asset" ? s.fqn : `${s.dataSource}:${s.rowCount}`,
    ),
  ).toEqual([TABLE_FQN, "mock-mes:2"]);
});

it("渲染：工具调用块显示名称、状态、参数与调用身份；来源可跳转资产页", () => {
  const xs = items([
    userItem("u1", "q"),
    callItem(
      "c1",
      "metadata__get_entity_details",
      { entityType: "table", fqn: TABLE_FQN },
      "k1",
    ),
    outputItem("o1", "k1", "{}"),
    assistantItem("a1", "回答文字"),
  ]);
  render(
    <MemoryRouter>
      <MessageList turns={buildTurns(xs, false)} who="测试工程师" />
    </MemoryRouter>,
  );
  const block = screen
    .getByText("get_entity_details")
    .closest("details") as HTMLElement;
  expect(within(block).getByText("完成")).toBeInTheDocument();
  expect(within(block).getByText(/"fqn": "devtest-mes/)).toBeInTheDocument();
  expect(
    within(block).getByText("测试工程师（经默认 Agent Genius，委托身份）"),
  ).toBeInTheDocument();
  const sources = screen.getByRole("region", { name: "来源" });
  expect(
    within(sources).getByRole("link", { name: TABLE_FQN }),
  ).toHaveAttribute("href", `/assets/table/${encodeURIComponent(TABLE_FQN)}`);
  expect(screen.getByText("回答文字")).toBeVisible();
});
