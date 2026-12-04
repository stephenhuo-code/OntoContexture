import { defineConfig, devices } from "@playwright/test";

// 最终演示的浏览器端到端测试（T064）。需要 make up、make seed；入口 http://localhost:8080
export default defineConfig({
  testDir: ".",
  testMatch: "*.spec.ts",
  testIgnore: "ui-examples.spec.ts",
  outputDir: "../../test-results/production",
  timeout: 60_000,
  reporter: [["list"]],
  use: {
    // 云端（030）：工具箱中由 CTX_E2E_BASE_URL 指向 https://<域名>
    baseURL: process.env.CTX_E2E_BASE_URL ?? "http://localhost:8080",
    // 本机 Keycloak 经 Paperclip 的 Caddy，证书由其本地 CA 签发
    ignoreHTTPSErrors: true,
    locale: "zh-CN",
    trace: "retain-on-failure",
  },
  // 007：Agent 用例（真实模型与 runner 冷启动，约 15 分钟）单独成组，可用 --project 单独运行
  projects: [
    {
      name: "chromium",
      testIgnore: ["ui-examples.spec.ts", "agent-*.spec.ts"],
      use: { ...devices["Desktop Chrome"] },
    },
    {
      name: "chromium-agent",
      testMatch: "agent-*.spec.ts",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
});
