import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "vitest/config";
import { devServer } from "./src/dev-server";

// 配置文件在 Node 中执行；tsconfig 未引入 node 类型，按最小形状读取环境变量
const nodeEnv =
  (globalThis as { process?: { env: Record<string, string | undefined> } })
    .process?.env ?? {};

// 本地开发：/bff 代理到集群入口（make up 后的 http://localhost:8080），与生产同源；云端开发模式见 src/dev-server.ts（030）
// 007 T061：Omnigent 官方嵌入产物（apps/web/vendor/omnigent-embed，不入库，由 build-embed.sh 或 Web 镜像构建生成）；
// 产物不存在时解析为 embedMissing，页面如实提示部署缺陷
const here = (rel: string) =>
  decodeURIComponent(new URL(rel, import.meta.url).pathname);
const STYLE_MISSING = "\0omnigent-embed-style-missing";
const omnigentEmbed = {
  name: "contexture-omnigent-embed",
  enforce: "pre" as const,
  async resolveId(
    this: { resolve: (id: string) => Promise<{ id: string } | null> },
    id: string,
  ) {
    if (id === "@omnigent/embed")
      return (
        (await this.resolve(
          here("./vendor/omnigent-embed/omnigent-embed.js"),
        )) ?? this.resolve(here("./src/features/agent/embedMissing.tsx"))
      );
    if (id === "@omnigent/embed/style")
      return (
        (await this.resolve(
          here("./vendor/omnigent-embed/omnigent-embed.css"),
        )) ?? STYLE_MISSING
      );
    return null;
  },
  load(id: string) {
    return id === STYLE_MISSING ? "" : null;
  },
};

export default defineConfig({
  plugins: [omnigentEmbed, react(), tailwindcss()],
  resolve: {
    dedupe: ["react", "react-dom", "react-router", "react-router-dom"],
  },
  // 006：/assets 是数据资产页面的地址，构建产物改放 /static/，避免被静态目录规则截走
  build: { assetsDir: "static" },
  server: devServer(nodeEnv),
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test-setup.ts"],
    include: ["src/**/*.test.{ts,tsx}"],
    coverage: {
      provider: "v8",
      reporter: ["text", "json", "json-summary", "lcov"],
      include: ["src/**/*.{ts,tsx}"],
      exclude: ["src/**/__tests__/**", "src/test-setup.ts"],
      thresholds: { lines: 80 },
    },
  },
});
