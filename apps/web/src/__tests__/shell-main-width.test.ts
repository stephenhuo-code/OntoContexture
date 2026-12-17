// 042 FR-004 回归：外壳内容区（<main class="shell-main">）随窗口铺满，不受 001 全局 `main` 规则的 1200px 限宽居中影响。
// 与 042 前外壳 .page-content 的覆盖一致（2acd1fa:apps/web/src/styles.css:372-379）。jsdom 不计算布局，这里按源文件核对规则。
import { expect, it } from "vitest";

// 测试环境不处理 CSS 导入，直接读源文件（web 的 tsconfig 不含 Node 类型，按需声明）
const fs = (await import("node:" + "fs")) as {
  readFileSync: (path: string, encoding: "utf8") => string;
};
const read = (relative: string) =>
  fs.readFileSync(
    decodeURIComponent(new URL(relative, import.meta.url).pathname),
    "utf8",
  );

function block(css: string, selector: string) {
  const escaped = selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const match = new RegExp(`(^|\\n)${escaped}\\s*\\{([^}]*)\\}`).exec(css);
  return match?.[2] ?? "";
}

it("全局 main 规则仍限宽居中（001 既有规则，外壳须自行覆盖）", () => {
  expect(block(read("../styles.css"), "main")).toMatch(/max-width:\s*1200px/);
});

it("外壳内容区覆盖全局 main 的限宽、居中与内边距", () => {
  const rule = block(read("../shell/shell.css"), ".shell-main");
  expect(rule).toMatch(/max-width:\s*none/);
  expect(rule).toMatch(/margin:\s*0\s*;/);
  expect(rule).toMatch(/padding:\s*0\s*;/);
});
