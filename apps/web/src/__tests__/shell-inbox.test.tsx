// 042 US4：个人空间按钮、待办徽标与个人空间页面（FR-050–FR-052，D3 甲）
import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { openShell, stubShellApi } from "./shell-test-utils";

beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }));
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const count = (open: number | null) => ({
  "GET /bff/v1/shell/task-count": () =>
    open === null
      ? {
          status: 502,
          body: {
            code: "upstream.unavailable",
            message: "down",
            trace_id: "t",
          },
        }
      : { body: { open } },
});

const inboxButton = () => screen.getByRole("link", { name: /^个人空间/ });
const taskReads = (calls: { method: string; path: string }[]) =>
  calls.filter((c) => c.path === "/bff/v1/shell/task-count").length;

it("0 时不显示徽标，无障碍名称不含数量，点击进入 /inbox", async () => {
  stubShellApi({}, count(0));
  await openShell();
  await waitFor(() => expect(inboxButton()).toHaveAttribute("href", "/inbox"));
  expect(inboxButton()).toHaveAccessibleName("个人空间");
  expect(within(inboxButton()).queryByTestId("task-badge")).toBeNull();
});

it("3 时显示“3”，无障碍名称含数量，点击进入 /inbox/tasks", async () => {
  stubShellApi({}, count(3));
  await openShell();
  await waitFor(() =>
    expect(inboxButton()).toHaveAccessibleName("个人空间，3 项未结待办"),
  );
  expect(within(inboxButton()).getByTestId("task-badge")).toHaveTextContent(
    "3",
  );
  expect(inboxButton()).toHaveAttribute("href", "/inbox/tasks");
});

it("超过 99 显示“99+”", async () => {
  stubShellApi({}, count(128));
  await openShell();
  await waitFor(() =>
    expect(within(inboxButton()).getByTestId("task-badge")).toHaveTextContent(
      "99+",
    ),
  );
  expect(inboxButton()).toHaveAccessibleName("个人空间，128 项未结待办");
});

it("读取失败按 0 处理且不提示", async () => {
  const calls = stubShellApi({}, count(null));
  await openShell();
  await waitFor(() => expect(taskReads(calls)).toBe(1));
  expect(inboxButton()).toHaveAccessibleName("个人空间");
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
});

it("同一领域 30 秒内不重复请求，不轮询", async () => {
  const calls = stubShellApi({}, count(3));
  await openShell();
  await waitFor(() => expect(taskReads(calls)).toBe(1));
  await userEvent.click(screen.getByRole("link", { name: "探索" }));
  await userEvent.click(screen.getByRole("link", { name: "首页" }));
  await act(() => vi.advanceTimersByTimeAsync(120_000));
  expect(taskReads(calls)).toBe(1);
});

it("个人空间页面：按钮选中，页头“个人空间”，只有“待办”标签且数量与徽标同源", async () => {
  const calls = stubShellApi({}, count(3));
  await openShell("/inbox");
  expect(
    await screen.findByRole("heading", { level: 1, name: "个人空间" }),
  ).toBeVisible();
  expect(inboxButton()).toHaveAttribute("aria-current", "page");
  const tabs = screen.getAllByRole("tab");
  expect(tabs).toHaveLength(1);
  await waitFor(() => expect(tabs[0]).toHaveTextContent("待办3"));
  expect(tabs[0]).toHaveAttribute("aria-selected", "true");
  expect(screen.getByText("待办尚未开放")).toBeVisible();
  expect(screen.getByText(/当前有 3 项未结待办/)).toBeVisible();
  expect(taskReads(calls)).toBe(1);
});

it("/inbox/tasks 与 /inbox 同一页面，无待办时说明没有未结待办", async () => {
  stubShellApi({}, count(0));
  await openShell("/inbox/tasks?taskId=abc");
  expect(
    await screen.findByRole("heading", { level: 1, name: "个人空间" }),
  ).toBeVisible();
  expect(await screen.findByText(/当前没有未结待办/)).toBeVisible();
  expect(inboxButton()).toHaveAttribute("aria-current", "page");
});
