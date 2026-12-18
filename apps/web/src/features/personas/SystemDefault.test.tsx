import { expect, it } from "vitest";
import {
  personalDefault,
  switchFeedback,
  refreshConfirmation,
} from "./defaults";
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
