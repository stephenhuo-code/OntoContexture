import { expect, it, vi } from "vitest";
import { rememberDomain, takeDomain } from "../domainResume";
import { shellSession } from "../../../__tests__/shell-fixtures";
it.each(["owned", "following"] as const)("只恢复一次当前会话筛选 %s", (tab) => {
  const s = shellSession({ loginInstance: "a".repeat(64) });
  const filters = { tab, keyword: "abc", type: "table" };
  expect(rememberDomain(s, null, filters)).toBe(true);
  expect(takeDomain(s)).toEqual(filters);
  expect(takeDomain(s)).toBeUndefined();
  rememberDomain(s, null, filters);
  expect(takeDomain({ ...s, loginInstance: "b".repeat(64) })).toBeUndefined();
  rememberDomain(s, "new", filters);
  expect(takeDomain(s)).toBeUndefined();
  expect(rememberDomain(shellSession(), null, filters)).toBe(false);
});

it("租户或主体改变时消费旧意图，不向原登录重放", () => {
  const s = shellSession({ loginInstance: "a".repeat(64) });
  for (const user of [
    { ...s.user, tenant_id: "other" },
    { ...s.user, user_id: "other" },
  ]) {
    expect(rememberDomain(s, null, { tab: "owned", keyword: "q" })).toBe(true);
    expect(takeDomain({ ...s, user })).toBeUndefined();
    expect(takeDomain(s)).toBeUndefined();
  }
});
it("存储不可用时不宣称已保留筛选", () => {
  const s = shellSession({ loginInstance: "a".repeat(64) });
  const denied = vi
    .spyOn(Storage.prototype, "removeItem")
    .mockImplementation(() => {
      throw new Error("denied");
    });
  try {
    expect(rememberDomain(s, null, { tab: "following", keyword: "q" })).toBe(
      false,
    );
    expect(takeDomain(s)).toBeUndefined();
  } finally {
    denied.mockRestore();
  }
});
