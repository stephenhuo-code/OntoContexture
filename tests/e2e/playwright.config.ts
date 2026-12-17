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
  // 带 @om-down 标签的用例会把 OM 缩容到 0。并行运行时会让同时运行的其他用例（含其清理）连不上 OM，
  // 因此先跑其余用例，再逐个运行这两条（依赖项目有失败时 Playwright 不运行后续项目）。
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
      grepInvert: /@om-down/,
    },
    {
      name: "om-down-assets",
      use: { ...devices["Desktop Chrome"] },
      grep: /@om-down/,
      testMatch: "assets.spec.ts",
      dependencies: ["chromium"],
    },
    {
      name: "om-down-sources",
      use: { ...devices["Desktop Chrome"] },
      grep: /@om-down/,
      testMatch: "sources.spec.ts",
      dependencies: ["om-down-assets"],
    },
  ],
});
