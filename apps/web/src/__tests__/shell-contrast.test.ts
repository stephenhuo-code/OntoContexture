// 042 SC-009 / FR-005：侧栏文字与背景对比度 ≥ 4.5:1（按 tokens.css 与 shell.css 实际取值计算）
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
const tokens = read("../../../../packages/ui/src/tokens.css");
const shell = read("../shell/shell.css");

type RGBA = [number, number, number, number];
function parse(hex: string): RGBA {
  const h = hex.replace("#", "");
  const n = (i: number) => parseInt(h.slice(i, i + 2), 16);
  return [n(0), n(2), n(4), h.length === 8 ? n(6) / 255 : 1];
}
const over = (top: RGBA, base: RGBA): RGBA => [
  ...([0, 1, 2].map((i) => top[i]! * top[3] + base[i]! * (1 - top[3])) as [
    number,
    number,
    number,
  ]),
  1,
];
function luminance([r, g, b]: RGBA) {
  const c = [r, g, b].map((v) => {
    const s = v / 255;
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * c[0]! + 0.7152 * c[1]! + 0.0722 * c[2]!;
}
const contrast = (a: RGBA, b: RGBA) => {
  const [x, y] = [luminance(a), luminance(b)].sort((p, q) => q - p);
  return (x! + 0.05) / (y! + 0.05);
};

/** 按层叠顺序取某选择器的属性值：选择器列表中包含该选择器、且声明了该属性的最后一条规则 */
function prop(selector: string, name: string) {
  let value: string | undefined;
  for (const [, selectors, body] of shell.matchAll(/([^{}]+)\{([^}]*)\}/g)) {
    const list = selectors!.split(",").map((x) => x.trim());
    if (!list.includes(selector)) continue;
    const hit = new RegExp(`(?:^|;|\\s)${name}:\\s*([^;]+);`).exec(body!);
    if (hit) value = hit[1]!.trim();
  }
  if (!value) throw new Error(`${selector} 缺少 ${name}`);
  return value;
}

const nav = parse(/--ctx-nav:\s*(#[0-9a-f]{6})/i.exec(tokens)![1]!);
const sub = parse(prop(".sub-panel", "background"));
const hover = parse(prop(".shell-item:hover", "background"));
const selected = parse(prop('.shell-item[aria-current="page"]', "background"));

const foregrounds = {
  导航文字: prop(".shell-item", "color"),
  未开放项: prop(".shell-item.is-not-open", "color"),
  未开放标记: prop(".not-open-tag", "color"),
  区块说明: prop(".shell-note", "color"),
  领域名称: prop(".user-domain", "color"),
  选中文字: prop('.shell-item[aria-current="page"]', "color"),
};

it("沿用深色侧栏 --ctx-nav: #18243b", () => {
  expect(prop(".main-panel", "background")).toBe("var(--ctx-nav)");
  expect(/--ctx-nav:\s*#18243b/i.test(tokens)).toBe(true);
});

it.each(Object.entries(foregrounds))(
  "%s 在主栏、二级栏及悬停、选中背景上对比度 ≥ 4.5:1",
  (_, color) => {
    const fg = parse(color);
    for (const base of [nav, sub])
      for (const bg of [base, over(hover, base), over(selected, base)])
        expect(contrast(fg, bg)).toBeGreaterThanOrEqual(4.5);
  },
);

it("选中指示条为 2px", () => {
  expect(prop('.shell-item[aria-current="page"]::before', "width")).toBe("2px");
});
