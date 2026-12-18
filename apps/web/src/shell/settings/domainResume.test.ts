import { expect, it } from "vitest";
import { rememberDomain, takeDomain } from "./domainResume";
import { shellSession } from "../../__tests__/shell-fixtures";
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
