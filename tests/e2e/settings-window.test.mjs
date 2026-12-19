import assert from "node:assert/strict";
import test from "node:test";
import { windowAccount } from "./helpers/settings-window.ts";

const env = {
  CTX_E2E_BASE_URL: "https://example.invalid",
  CTX_E2E_045: "1",
  CTX_E2E_045_MEMBER: "t045-member",
  CTX_E2E_045_MEMBER_PASSWORD: "fixture-only",
};
test("045 只取指定角色的显式凭据", () => {
  assert.deepEqual(windowAccount("MEMBER", env), {
    username: "t045-member",
    password: "fixture-only",
  });
});
test("045 缺窗口、非法入口、身份冲突和缺独立口令在发请求前拒绝且不回显", () => {
  for (const override of [
    { CTX_E2E_045: undefined },
    { CTX_E2E_BASE_URL: undefined },
    { CTX_E2E_BASE_URL: "http://example.invalid" },
    { CTX_E2E_BASE_URL: "https://fixture-only@example.invalid" },
    { CTX_E2E_BASE_URL: "https://example.invalid/path" },
    { CTX_E2E_045_MEMBER: "regular" },
    { CTX_E2E_045_ADMIN: "t045-member" },
    { CTX_E2E_045_MEMBER_PASSWORD: undefined },
    { CTX_E2E_045_MEMBER_PASSWORD: " " },
  ]) {
    assert.throws(
      () => windowAccount("MEMBER", { ...env, ...override }),
      (error) =>
        /^045 /.test(error.message) &&
        !/fixture-only|t045-member|regular/.test(error.message),
    );
  }
  assert.throws(() => windowAccount("DOMAIN", env), /045 /);
});
