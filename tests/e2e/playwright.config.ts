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
  // 007：Agent 用例要等真实模型与 runner 冷启动（约 15 分钟），放在最后运行，
  // 避免其余用例开始前生成的短期令牌（第 5 步受众不符令牌）在运行时已过期
  projects: [
    {
      name: "chromium",
      testIgnore: ["ui-examples.spec.ts", "agent-*.spec.ts"],
      use: { ...devices["Desktop Chrome"] },
    },
    {
      name: "chromium-agent",
      testMatch: "agent-*.spec.ts",
      dependencies: ["chromium"],
      use: { ...devices["Desktop Chrome"] },
    },
  ],
});
