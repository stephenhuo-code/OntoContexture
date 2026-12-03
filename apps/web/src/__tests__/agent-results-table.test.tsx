// T069：Toolbox 输出适配为表格结果（FR-036、FR-039）；截断提示；失败显示真实错误
import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { adaptResult } from "../features/agent/results/adapters";
import { ResultView } from "../features/agent/results/ResultView";
import type { ToolCall } from "../features/agent/model";

function call(over: Partial<ToolCall>): ToolCall {
  return {
    id: "c1",
    name: "mes_sql",
    rawName: "data__mes_sql",
    args: { sql: "SELECT 1" },
    status: "completed",
    output: '{"wo_no":"WO1","qty":3}\n{"wo_no":"WO2","qty":5}',
    at: 1796281260,
    ...over,
  };
}

it("每行一个 JSON 文本块 → 表格，列按首次出现的顺序", () => {
  const result = adaptResult(call({}));
  expect(result).toMatchObject({
    type: "table",
    truncated: false,
    columns: [{ key: "wo_no" }, { key: "qty" }],
  });
  expect(result?.type === "table" && result.rows).toEqual([
    { wo_no: "WO1", qty: 3 },
    { wo_no: "WO2", qty: 5 },
  ]);
});

it("1001 行时只显示前 1000 行并提示已达行数上限", () => {
  const output = Array.from({ length: 1001 }, (_, i) =>
    JSON.stringify({ n: i }),
  ).join("\n");
  const result = adaptResult(call({ output }));
  render(<ResultView result={result} />);
  expect(screen.getByText("已达行数上限：只显示前 1000 行")).toBeVisible();
  // 直接数行：1000 行上按角色查询在覆盖率统计下超过默认 5 秒
  expect(screen.getByRole("table").querySelectorAll("tr")).toHaveLength(1001); // 表头 + 1000 行
}, 20_000);

it("来源显示数据源、行数与查询时间", () => {
  render(<ResultView result={adaptResult(call({}))} />);
  expect(screen.getByText(/数据源 mock-mes · 2 行/)).toBeVisible();
});

it("OM 实体详情 → 字段表；无法识别 → 原文显示", () => {
  const om = adaptResult(
    call({
      name: "get_entity_details",
      rawName: "metadata__get_entity_details",
      args: { fqn: "a.b.c.t" },
      output: JSON.stringify({
        columns: [{ name: "id", dataType: "INT", description: "主键" }],
      }),
    }),
  );
  expect(om).toMatchObject({
    type: "table",
    columns: [{ key: "name" }, { key: "dataType" }, { key: "description" }],
  });
  const unknown = adaptResult(
    call({ name: "load_skill", rawName: "load_skill", output: "plain text" }),
  );
  expect(unknown).toEqual({
    type: "unknown",
    raw: "plain text",
    tool: "load_skill",
  });
});

it("失败或未完成的调用不产生结果（失败原因由工具调用块如实显示）", () => {
  expect(
    adaptResult(call({ status: "failed", output: "Error: denied" })),
  ).toBeNull();
  expect(adaptResult(call({ status: "running", output: null }))).toBeNull();
});
