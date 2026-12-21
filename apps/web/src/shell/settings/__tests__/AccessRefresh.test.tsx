import {
  act,
  fireEvent,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { QE, shellSession } from "../../../__tests__/shell-fixtures";
import { openShell, stubShellApi } from "../../../__tests__/shell-test-utils";

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  history.replaceState(null, "", "/");
});

async function start() {
  history.replaceState(null, "", "#preferences");
  const session = shellSession({ loginInstance: "a".repeat(64) });
  const access = {
    personal: "visible",
    navigation: "denied",
    personas: "denied",
    members: "denied",
    memberTeams: "denied",
    memberUsers: "denied",
    properties: "denied",
    assets: "visible",
  };
  const calls = stubShellApi(session, {
    "GET /bff/v1/settings/access": () => ({ body: access }),
    "GET /bff/v1/settings/permissions": () => ({
      body: {
        membership: { status: "denied" },
        digest: { status: "denied" },
      },
    }),
  });
  await openShell();
  await screen.findByRole("switch");
  calls.length = 0;
  const count = (path: string) =>
    calls.filter((c) => c.path.endsWith(path)).length;
  return { session, access, count };
}
const go = (name: string) =>
  fireEvent.click(
    within(screen.getByRole("navigation", { name: "设置分区" })).getByRole(
      "button",
      { name },
    ),
  );
const permissions = () => screen.findByText("无权查看权限摘要");
function hold(path: string) {
  const original = window.fetch;
  let release!: () => void;
  const pending = new Promise<void>((resolve) => {
    release = resolve;
  });
  const started = vi.fn();
  vi.stubGlobal("fetch", async (req: Request) => {
    if (req.url.endsWith(path)) {
      started();
      await pending;
    }
    return original(req);
  });
  return { release, started };
}

it("普通切换只复核一次登录，不跳过业务读取；返回与新直达完整重核", async () => {
  const { count } = await start();
  go("权限");
  await permissions();
  expect(count("/shell/session")).toBe(1);
  expect(count("/settings/access")).toBe(0);
  expect(count("/settings/permissions")).toBe(1);
  fireEvent.keyDown(document, { key: "Escape" });
  await screen.findByRole("switch");
  expect(count("/settings/access")).toBe(1);
  history.replaceState(null, "", "#permissions");
  fireEvent(window, new HashChangeEvent("hashchange"));
  await permissions();
  expect(count("/settings/access")).toBe(2);
});
it("跨区核权前 199ms 无提示，第 200ms 显示，确认前不发业务请求", async () => {
  const { count } = await start();
  const { release } = hold("/shell/session");
  vi.useFakeTimers();
  go("权限");
  act(() => {
    vi.advanceTimersByTime(199);
  });
  expect(screen.queryByText("正在核实权限…")).toBeNull();
  act(() => {
    vi.advanceTimersByTime(1);
  });
  expect(screen.getByText("正在核实权限…")).toBeVisible();
  expect(count("/settings/permissions")).toBe(0);
  vi.useRealTimers();
  release();
  await permissions();
  expect(screen.queryByText("正在核实权限…")).toBeNull();
});
it("短时有效期从完整核权开始，切换不续期，过期发现撤权不挂载", async () => {
  let time = 100;
  vi.spyOn(performance, "now").mockImplementation(() => time);
  const { count, access } = await start();
  time += 4000;
  go("权限");
  await permissions();
  expect(count("/settings/access")).toBe(0);
  time += 1001;
  access.personal = "denied";
  go("偏好设置");
  await screen.findByText("无权访问此分区");
  expect(count("/settings/access")).toBe(1);
  expect(screen.queryByRole("switch")).toBeNull();
});
it.each(["登录", "角色", "领域"])(
  "切换前%s变化不能沿用旧准入",
  async (mode) => {
    const { session, access, count } = await start();
    access.personal = "denied";
    if (mode === "角色") session.isAdmin = true;
    else if (mode === "登录") session.loginInstance = "b".repeat(64);
    else session.currentDomain = { name: "domain", fqn: "domain" };
    go("权限");
    if (mode === "角色") await screen.findByText("无权访问此分区");
    else await waitFor(() => expect(location.hash).toBe(""));
    expect(count("/settings/permissions")).toBe(0);
  },
);
it("连续恢复事件只做一轮后台重核，保持当前界面，撤权后清理", async () => {
  const { access, count } = await start();
  const { release, started } = hold("/settings/access");
  fireEvent.focus(window);
  fireEvent(window, new Event("pageshow"));
  fireEvent(document, new Event("visibilitychange"));
  await waitFor(() => expect(started).toHaveBeenCalledTimes(1));
  expect(screen.getByRole("switch")).toBeVisible();
  access.personal = "denied";
  release();
  await screen.findByText("无权访问此分区");
  expect(screen.queryByRole("switch")).toBeNull();
  expect(count("/settings/access")).toBe(1);
  expect(count("/shell/session")).toBe(2);
});
it("后台重核中关闭并重开，旧响应不得覆盖新准入", async () => {
  const { count } = await start();
  const { release, started } = hold("/settings/access");
  fireEvent.focus(window);
  await waitFor(() => expect(started).toHaveBeenCalled());
  fireEvent.click(screen.getByRole("button", { name: "关闭" }));
  fireEvent(
    window,
    new CustomEvent("settings-open", { detail: { section: "preferences" } }),
  );
  release();
  await screen.findByRole("switch");
  expect(count("/settings/access")).toBe(2);
});

it("复核在途切换不复用旧准入，撤权后不加载目标业务", async () => {
  const { access, count } = await start();
  const { release, started } = hold("/settings/access");
  fireEvent.focus(window);
  await waitFor(() => expect(started).toHaveBeenCalledTimes(1));
  access.personal = "denied";
  go("权限");
  release();
  await screen.findByText("无权访问此分区");
  expect(count("/settings/permissions")).toBe(0);
  expect(count("/settings/access")).toBe(2);
});
it("同一登录当前 Persona 变化时撤销准入复用", async () => {
  const { session, access, count } = await start();
  session.currentPersona = { state: "selected", persona: QE };
  access.personal = "denied";
  go("权限");
  await screen.findByText("无权访问此分区");
  expect(count("/settings/permissions")).toBe(0);
});
it("权限页恢复立即移除旧摘要，合并三个事件后只重读一次", async () => {
  const { count } = await start();
  go("权限");
  await permissions();
  const { release } = hold("/settings/access");
  fireEvent.focus(window);
  expect(screen.queryByText("无权查看权限摘要")).toBeNull();
  fireEvent(window, new Event("pageshow"));
  fireEvent(document, new Event("visibilitychange"));
  release();
  await permissions();
  expect(count("/settings/permissions")).toBe(2);
  expect(count("/settings/access")).toBe(1);
});

it("快速切换还在等待会话响应时恢复窗口，不得拿切换前已发出的旧登录结果挂载", async () => {
  const { session, count } = await start();
  const original = window.fetch;
  let release!: () => void;
  const paused = new Promise<void>((resolve) => {
    release = resolve;
  });
  let first = true;
  vi.stubGlobal("fetch", async (req: Request) => {
    const response = await original(req);
    if (first && req.url.endsWith("/shell/session")) {
      first = false;
      await paused;
    }
    return response;
  });
  go("权限");
  await waitFor(() => expect(first).toBe(false));
  session.loginInstance = "c".repeat(64);
  fireEvent.focus(window);
  release();
  await waitFor(() => expect(location.hash).toBe(""));
  expect(count("/settings/permissions")).toBe(0);
});

it("未知可见性不作为下次切换凭据，重试也必须重新核对", async () => {
  const { access, count } = await start();
  access.members = "unknown";
  fireEvent(
    window,
    new CustomEvent("settings-open", { detail: { section: "preferences" } }),
  );
  await screen.findByRole("switch");
  access.personal = "unknown";
  go("权限");
  await screen.findByText(/无法核实权限/);
  expect(count("/settings/permissions")).toBe(0);
  access.personal = "visible";
  fireEvent.click(screen.getByRole("button", { name: "重试" }));
  await permissions();
  expect(count("/settings/access")).toBe(3);
});
