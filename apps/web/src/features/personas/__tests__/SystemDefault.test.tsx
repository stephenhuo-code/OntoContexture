import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { SystemDefault } from "../SystemDefault";
import { ApiFailure } from "../../../api";
import { afterEach, expect, it, vi } from "vitest";
import {
  personalDefault,
  switchFeedback,
  refreshConfirmation,
} from "../defaults";
const a = { id: "A", name: "audit", displayName: "同名", nameCollision: true };
const b = { id: "B", name: "build", displayName: "同名", nameCollision: true };
it("displays a held personal default only after a fresh successful read", () => {
  expect(personalDefault(b, [a, b], "B")).toBe("未设置");
  expect(personalDefault(b, [a, b], "A")).toBe("同名（build）");
  expect(personalDefault(b, [a], null)).toBe("未设置");
  expect(personalDefault(null, [a], null)).toBe("未设置");
  expect(personalDefault(undefined, [a], null)).toBe("读取失败");
  expect(personalDefault(b, [a, b], undefined)).toBe("读取失败");
});
it("distinguishes selection and persistence", () => {
  expect(
    switchFeedback({ savedAsDefault: false, notSavedReason: "not_persisted" }),
  ).toBe("已切换");
  expect(switchFeedback({ savedAsDefault: true })).toContain("已保存");
  expect(
    switchFeedback({ savedAsDefault: false, notSavedReason: "write_failed" }),
  ).toContain("保存失败");
  expect(switchFeedback(null)).toBe("切换失败");
});
it("never reinterprets stale cancellation as setting the original target", () => {
  for (const latest of [b, null])
    expect(refreshConfirmation(null, latest)).toEqual({
      kind: "closed",
      current: latest,
    });
  expect(refreshConfirmation(a, b)).toEqual({
    kind: "confirm",
    current: b,
    target: a,
  });
  expect(refreshConfirmation(a, null)).toEqual({
    kind: "confirm",
    current: null,
    target: a,
  });
  expect(refreshConfirmation(a, a)).toEqual({ kind: "closed", current: a });
  expect(refreshConfirmation(a, undefined)).toEqual({ kind: "retry" });
  expect(refreshConfirmation(null, undefined)).toEqual({ kind: "retry" });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
function openDefault(
  removing: boolean,
  ...versions: (typeof a | null | number)[]
) {
  const fetch = vi.fn(async (req: Request) => {
    expect(new URL(req.url).pathname).toBe("/bff/v1/personas/system-default");
    expect(req.method).toBe("GET");
    const current = versions.shift();
    return typeof current === "number"
      ? Response.json({}, { status: current })
      : Response.json({
          current,
          baseline: "v" + versions.length,
          canChange: true,
        });
  });
  vi.stubGlobal("fetch", fetch);
  const change = vi.fn().mockRejectedValue(new ApiFailure(409));
  const close = vi.fn();
  render(
    <SystemDefault
      persona={{ ...a, type: "persona" }}
      removing={removing}
      signal={new AbortController().signal}
      change={change}
      close={close}
    />,
  );
  return { change, close, fetch };
}
it.each([null, b])(
  "never converts stale cancellation to a new setting",
  async (latest) => {
    const { change, close } = openDefault(true, a, latest);
    fireEvent.click(await screen.findByText("确认"));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      latest ? "同名（build）" : "未设置",
    );
    expect(change.mock.calls[0][0]).toEqual({
      baseline: "v1",
      expectedId: "A",
      targetId: null,
    });
    expect(screen.queryByText("确认")).toBeNull();
    fireEvent.click(screen.getByText("返回详情"));
    expect(close).toHaveBeenCalledOnce();
    expect(change).toHaveBeenCalledOnce();
  },
);
it("requires a fresh confirmation after each change including none to set and lost read", async () => {
  const { change } = openDefault(false, null, b, 503, null, a);
  fireEvent.click(await screen.findByText("确认"));
  expect(await screen.findByRole("alert")).toHaveTextContent("同名（build）");
  expect(screen.getByText(/将替换/)).toHaveTextContent("同名（audit）");
  expect(change).toHaveBeenCalledOnce();
  fireEvent.click(screen.getByText("确认"));
  await screen.findByText("重试");
  expect(screen.queryByText("确认")).toBeNull();
  fireEvent.click(screen.getByText("重试"));
  await screen.findByText("确认");
  expect(change).toHaveBeenCalledTimes(2);
  fireEvent.click(screen.getByText("确认"));
  await screen.findByText("返回详情");
  expect(change.mock.calls.map(([body]) => body.baseline)).toEqual([
    "v4",
    "v3",
    "v1",
  ]);
});
it("does not ask for confirmation with a changed initial cancellation target", async () => {
  const { change } = openDefault(true, b);
  await waitFor(() =>
    expect(screen.getByRole("alert")).toHaveTextContent("同名（build）"),
  );
  expect(change).not.toHaveBeenCalled();
  expect(screen.queryByText("确认")).toBeNull();
});

it("does not treat an omitted latest default as an authoritative empty set", async () => {
  const { change } = openDefault(false, b);
  fireEvent.click(await screen.findByText("确认"));
  await screen.findByText("重试");
  expect(screen.queryByText("确认")).toBeNull();
  expect(change).toHaveBeenCalledOnce();
});
it("uses the latest disambiguated name when cancelling the same UUID", async () => {
  const { change } = openDefault(true, { ...a, displayName: "新同名" });
  expect(await screen.findByText(/个人默认值保持不变/)).toHaveTextContent(
    "新同名（audit）",
  );
  expect(change).not.toHaveBeenCalled();
});
it("offers only a read retry on a failed first lookup without claiming a conflict", async () => {
  const { change } = openDefault(false, 503, b);
  fireEvent.click(await screen.findByText("重试"));
  await screen.findByText("确认");
  expect(screen.queryByText(/本次修改未保存/)).toBeNull();
  expect(change).not.toHaveBeenCalled();
});

it("resolves old unflagged names from the latest direct and inherited UUID union", () => {
  const one = { id: "1", name: "同名", fixedName: "audit" };
  const two = { id: "2", name: "同名", fixedName: "build" };
  expect(personalDefault(one, [one, one], null)).toBe("同名");
  expect(personalDefault({ ...two, name: "旧名" }, [one, two], "1")).toBe(
    "同名（build）",
  );
  expect(personalDefault(two, [one, two], "2")).toBe("未设置");
});

it("does not interpret a malformed response as processing or allow a replay", async () => {
  const { change, close } = openDefault(false, b);
  change.mockResolvedValueOnce({
    outcome: { status: "unexpected" },
    verification: "verified",
  });
  fireEvent.click(await screen.findByText("确认"));
  expect(await screen.findByRole("alert")).toHaveTextContent("结果未核实");
  expect(screen.queryByText("确认")).toBeNull();
  expect(close).not.toHaveBeenCalled();
  expect(change).toHaveBeenCalledOnce();
});
