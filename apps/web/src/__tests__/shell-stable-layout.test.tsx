// 042 FR-007（2026-12-17 负责人修订，方案 A + B）：点击一级模块打开二级栏时界面不跳动。
// B：图标条 + 二级栏与展开主栏同宽，内容区不左右移动；A：两种状态下品牌区与对话位置等高，一级图标位置不变。
// jsdom 不计算布局：宽度与高度按 shell.css 的规则核对，结构按渲染结果核对。
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { openShell, setWidth, stubIdentity } from "./shell-test-utils";

const fs = (await import("node:" + "fs")) as {
  readFileSync: (path: string, encoding: "utf8") => string;
};
// jsdom 环境下 import.meta.url 为站点相对路径，按测试工作目录（apps/web）读取
const shell = fs.readFileSync("src/shell/shell.css", "utf8");

/** 按层叠顺序取某选择器的属性值（同 shell-contrast.test.ts） */
function prop(selector: string, name: string) {
  let value: string | undefined;
  for (const [, selectors, body] of shell.matchAll(/([^{}]+)\{([^}]*)\}/g)) {
    const list = selectors!.split(",").map((x) => x.trim());
    if (!list.includes(selector)) continue;
    const hit = new RegExp(`(?:^|;|\\s)${name}:\\s*([^;]+);`).exec(body!);
    if (hit) value = hit[1]!.trim();
  }
  return value;
}
const px = (selector: string, name: string) =>
  Number(/^(\d+)px$/.exec(prop(selector, name) ?? "")?.[1]);

beforeEach(() => setWidth(1280));
afterEach(() => {
  vi.unstubAllGlobals();
  setWidth(1280);
});

it("宽度：主栏 236、主图标条 64、二级栏 172、二级图标条 56；图标条 + 二级栏与展开主栏同宽", () => {
  expect(px(".main-panel", "width")).toBe(236);
  expect(px(".main-rail", "width")).toBe(64);
  expect(px(".sub-panel", "width")).toBe(172);
  expect(px(".sub-rail", "width")).toBe(56);
  expect(px(".main-rail", "width") + px(".sub-panel", "width")).toBe(
    px(".main-panel", "width"),
  );
});

it("导航列表从上到下依次排列，不按栏高平均分布", () => {
  expect(prop(".shell-list", "align-content")).toBe("start");
});

it("二级图标条顶部的展开按钮与展开时的标题行同高，图标与展开时的二级项纵向对齐", async () => {
  stubIdentity();
  await openShell("/governance/glossary");
  await userEvent.click(screen.getByRole("button", { name: "收起治理导航" }));
  const rail = screen.getByRole("navigation", { name: "治理导航（已收起）" });
  const head = rail.firstElementChild!;
  expect(head).toHaveClass("sub-head");
  expect(head.nextElementSibling).toHaveClass("shell-list");
  expect(head.querySelector("button")?.getAttribute("aria-label")).toBe(
    "展开治理导航",
  );
});

it("两种状态的纵向节奏一致：主栏与图标条的间距相同，对话位置固定高度", () => {
  expect(prop(".main-rail", "gap") ?? "0").toBe(
    prop(".main-panel", "gap") ?? "0",
  );
  expect(px(".agent-slot", "height")).toBeGreaterThan(0);
  expect(prop(".agent-slot", "box-sizing")).toBe("border-box");
  expect(px(".shell-brand-row", "min-height")).toBeGreaterThan(0);
});

it("图标条与展开主栏使用相同的品牌区与对话位置结构，一级导航前没有额外元素", async () => {
  stubIdentity();
  await openShell("/home");
  const structure = (nav: HTMLElement) => {
    const brand = nav.querySelector(".shell-brand-row");
    const slot = nav.querySelector(".shell-scroll > .agent-slot");
    const list = nav.querySelector(".shell-scroll > .shell-list");
    return {
      brandFirst: nav.firstElementChild === brand,
      slotBeforeList: slot?.nextElementSibling === list,
      divider: !!nav.querySelector(".rail-divider"),
    };
  };
  const expanded = structure(
    screen.getByRole("navigation", { name: "一级导航" }),
  );
  await userEvent.click(screen.getByRole("button", { name: "收起侧栏" }));
  const rail = structure(
    screen.getByRole("navigation", { name: "一级导航（已收起）" }),
  );
  expect(expanded).toEqual({
    brandFirst: true,
    slotBeforeList: true,
    divider: false,
  });
  expect(rail).toEqual(expanded);
});
