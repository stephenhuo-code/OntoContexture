// 仅收集本区用例，不启动浏览器，不继承现场账号或会话。
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { test } from "node:test";
import process from "node:process";

function collect(env) {
  const result = spawnSync(
    "node_modules/.bin/playwright",
    [
      "test",
      "-c",
      "tests/e2e/playwright.config.ts",
      "--list",
      "--project=chromium",
      "/members\\.spec\\.ts$",
    ],
    { env: { PATH: process.env.PATH, ...env }, encoding: "utf8" },
  );
  if (result.error) throw result.error;
  return { status: result.status, log: result.stdout + result.stderr };
}

test("预约后必须核对同一 HTTPS 源", () => {
  const origin = "https://window.invalid";
  const env = { CTX_E2E_047: "1", CTX_E2E_047_ORIGIN: origin };
  for (const base of [
    "https://other.invalid",
    "http://window.invalid",
    undefined,
  ]) {
    const result = collect({ ...env, CTX_E2E_BASE_URL: base });
    assert.notEqual(result.status, 0);
    assert.match(result.log, /047 预约源不匹配/);
  }
  const ready = collect({ ...env, CTX_E2E_BASE_URL: origin });
  assert.equal(ready.status, 0);
  assert.match(ready.log, /撤权后拒读/);
  assert.match(ready.log, /多父路径选择/);
  assert.match(ready.log, /重登后不恢复旧主体/);
  assert.match(ready.log, /Total: 32 tests in 1 file/);
});
