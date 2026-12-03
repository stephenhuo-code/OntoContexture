// T090：四类结果组件（FR-026～FR-028）；对象卡片与口径差异在 007 只有测试夹具，标注样例
import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { expect, it } from "vitest";
import { ResultView } from "../features/agent/results/ResultView";
import { adaptResult } from "../features/agent/results/adapters";
import type { Result } from "../features/agent/results/adapters";
import lineage from "../features/agent/results/fixtures/lineage.json";
import objectCard from "../features/agent/results/fixtures/object-card.json";
import metricDiff from "../features/agent/results/fixtures/metric-diff.json";

const show = (r: unknown) =>
  render(
    <MemoryRouter>
      <ResultView result={r as Result} />
    </MemoryRouter>,
  );

it("血缘子图：以中心实体为中心列出上游与下游，节点可跳转资产页", () => {
  show(lineage);
  const fig = screen.getByRole("figure", { name: "血缘" });
  expect(within(fig).getByText("生产工单（样例）")).toBeVisible();
  const up = within(fig).getByRole("list", { name: "上游" });
  expect(
    within(up).getByRole("link", { name: "工序报工（样例）" }),
  ).toHaveAttribute(
    "href",
    `/assets/table/${encodeURIComponent("devtest-mes.default.mes.operation_report")}`,
  );
  expect(
    within(within(fig).getByRole("list", { name: "下游" })).getByText(
      "工单日汇总（样例）",
    ),
  ).toBeVisible();
});

it("对象卡片：字段与「详情页待 027 提供」", () => {
  show(objectCard);
  const card = screen.getByRole("figure", { name: "设备（样例） CNC-01" });
  expect(within(card).getByText("数控车床 1 号（样例）")).toBeVisible();
  expect(within(card).getByText("对象详情页由后续特性提供")).toBeVisible();
});

it("口径差异：逐项对比并标出不同", () => {
  show(metricDiff);
  const fig = screen.getByRole("figure", { name: "口径差异" });
  const rows = within(fig).getAllByRole("row");
  expect(rows).toHaveLength(3);
  expect(within(rows[1]).getByText("不同")).toBeVisible();
});

it("无法识别：退化为原文显示并注明工具", () => {
  show({ type: "unknown", raw: "plain text output", tool: "load_skill" });
  expect(screen.getByText("plain text output")).toBeInTheDocument(); // 原文默认折叠
  expect(screen.getByText(/load_skill/)).toBeVisible();
});

it("OM 血缘工具输出适配为血缘子图", () => {
  const out = {
    entity: {
      id: "c",
      fullyQualifiedName: "a.t",
      type: "table",
      displayName: "中心",
    },
    nodes: [
      {
        id: "u",
        fullyQualifiedName: "a.up",
        type: "table",
        displayName: "上游表",
      },
    ],
    upstreamEdges: [{ fromEntity: "u", toEntity: "c" }],
    downstreamEdges: [],
  };
  const r = adaptResult({
    id: "c1",
    name: "get_entity_lineage",
    rawName: "metadata__get_entity_lineage",
    args: { fqn: "a.t" },
    status: "completed",
    output: JSON.stringify(out),
    at: 1,
  });
  expect(r).toMatchObject({
    type: "lineage",
    center: "a.t",
    edges: [{ from: "a.up", to: "a.t" }],
  });
});
