import { expect, it, vi } from "vitest";
import { readCompact, writeCompact } from "./compact";
it("隔离主体和租户，非法值回退", () => {
  const a = { tenant_id: "a", user_id: "1" };
  expect(writeCompact(a, true)).toBe(true);
  expect(readCompact(a)).toBe(true);
  expect(readCompact({ ...a, user_id: "2" })).toBe(false);
  expect(readCompact({ ...a, tenant_id: "b" })).toBe(false);
  localStorage.clear();
  const save = vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
    throw new Error("blocked");
  });
  expect(writeCompact(a, true)).toBe(false);
  save.mockRestore();
});
