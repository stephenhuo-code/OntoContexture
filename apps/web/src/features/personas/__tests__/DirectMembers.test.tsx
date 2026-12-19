import { expect, it, vi } from "vitest";
import { directChanges, refreshMembers } from "../directMembers";

const a = { id: "a", type: "user" as const, name: "同名" };
const b = { id: "b", type: "user" as const, name: "同名" };
const c = { id: "c", type: "user" as const, name: "另页" };
it("compares users by UUID, preserving untouched selections across pages", () => {
  const changes = directChanges([a, c], [c, b]);
  expect(changes).toEqual({
    add: [{ type: "user", id: "b" }],
    remove: [{ type: "user", id: "a" }],
  });
  expect(directChanges([a, c], [c, a])).toBeNull();
  expect(directChanges(null, [a])).toBeNull();
  expect(directChanges([a], [b, b])).toBeNull();
});
it("only refreshes the 047 details affected by a verified write", async () => {
  const changes = directChanges([a, c], [c, b])!;
  const invalidate = vi.fn().mockResolvedValue(undefined);
  await refreshMembers(invalidate, 4, changes, "unverified");
  expect(invalidate).not.toHaveBeenCalled();
  await refreshMembers(invalidate, 4, changes, "verified");
  expect(invalidate).toHaveBeenCalledWith(4, ["b", "a"]);
  invalidate.mockRejectedValueOnce(new Error("读取失败"));
  await expect(
    refreshMembers(invalidate, 4, changes, "verified"),
  ).rejects.toThrow("读取失败");
  expect(invalidate).toHaveBeenCalledTimes(2);
});
