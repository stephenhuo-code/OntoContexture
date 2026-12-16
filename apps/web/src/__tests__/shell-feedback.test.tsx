// 042 US5：公共反馈组件（FR-060、FR-061）
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import { ApiFailure } from "../api";
import { ErrorNotice, WriteOutcomeNotice } from "../shell";

const wrap = (node: React.ReactNode) =>
  render(<MemoryRouter>{node}</MemoryRouter>);

const failure = (status: number, code: string, message: string) =>
  new ApiFailure(status, { code, message, trace_id: "trace-1" });

it("pending_approval：修改已提交，等待审批；说明审批前内容；提供“查看待办”；不显示已保存", () => {
  wrap(
    <WriteOutcomeNotice
      outcome={{
        status: "pending_approval",
        changeRequestId: "11111111-2222-3333-4444-555555555555",
      }}
    />,
  );
  const notice = screen.getByRole("status");
  expect(notice).toHaveTextContent("修改已提交，等待审批");
  expect(notice).toHaveTextContent("审批通过后生效");
  expect(notice).toHaveTextContent("当前显示审批前的内容");
  expect(screen.getByRole("link", { name: "查看待办" })).toHaveAttribute(
    "href",
    "/inbox/tasks",
  );
  expect(notice).not.toHaveTextContent("已保存");
});

it("in_progress：正在后台处理，完成后自动更新；带待审批数时一并说明", () => {
  wrap(
    <WriteOutcomeNotice
      outcome={{ status: "in_progress", jobId: "job-1", pendingChangeCount: 2 }}
    />,
  );
  const notice = screen.getByRole("status");
  expect(notice).toHaveTextContent("正在后台处理");
  expect(notice).toHaveTextContent("完成后自动更新");
  expect(notice).toHaveTextContent("2 项修改等待审批");
});

it("completed 不渲染任何提示（成功提示由调用方给出）", () => {
  const { container } = wrap(
    <WriteOutcomeNotice outcome={{ status: "completed" }} />,
  );
  expect(container).toBeEmptyDOMElement();
});

it("403：没有执行此操作的权限，并显示后端错误", () => {
  wrap(
    <ErrorNotice
      error={failure(
        403,
        "auth.om_forbidden",
        "operations [EditAll] not allowed",
      )}
    />,
  );
  const alert = screen.getByRole("alert");
  expect(alert).toHaveTextContent("没有执行此操作的权限");
  expect(alert).toHaveTextContent("operations [EditAll] not allowed");
  expect(alert).toHaveTextContent("auth.om_forbidden");
  expect(screen.queryByRole("button", { name: "重试" })).toBeNull();
});

it("读取失败：暂时无法读取数据，显示错误码与 trace_id，提供重试", async () => {
  const retry = vi.fn();
  wrap(
    <ErrorNotice
      error={failure(502, "upstream.unavailable", "OpenMetadata 暂时不可用")}
      onRetry={retry}
    />,
  );
  const alert = screen.getByRole("alert");
  expect(alert).toHaveTextContent("暂时无法读取数据");
  expect(alert).toHaveTextContent("upstream.unavailable");
  expect(alert).toHaveTextContent("trace-1");
  await userEvent.click(screen.getByRole("button", { name: "重试" }));
  expect(retry).toHaveBeenCalledOnce();
});

it("非接口错误（网络中断）也只显示真实错误，不显示示例数据", () => {
  wrap(<ErrorNotice error={new TypeError("Failed to fetch")} />);
  const alert = screen.getByRole("alert");
  expect(alert).toHaveTextContent("暂时无法读取数据");
  expect(alert.querySelectorAll("table, li")).toHaveLength(0);
});
