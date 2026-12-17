// 042 SC-009 / FR-005（D11 2026-12-17 修订）：浅灰底上两块白色悬浮区域；菜单区文字与背景对比度 ≥ 4.5:1
// （按 tokens.css 与 shell.css 实际取值计算）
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

/** 解析颜色：var(--ctx-*) 取 tokens.css 的值，三位十六进制展开为六位 */
function color(value: string): RGBA {
  const token = /^var\((--ctx-[a-z-]+)\)$/.exec(value)?.[1];
  const raw = token
    ? new RegExp(`${token}:\\s*(#[0-9a-f]+)`, "i").exec(tokens)![1]!
    : value;
  return parse(raw.length === 4 ? raw.replace(/(\w)/g, "$1$1") : raw);
}

const surface = color("var(--ctx-surface)");
const MAIN = [".main-panel", ".main-rail"];
const SUB = [".sub-panel", ".sub-rail"];
/** 同一属性在一组面板上的取值须一致，返回该值 */
const same = (roots: string[], suffix: string, name: string) => {
  const values = roots.map((root) => prop(`${root}${suffix}`, name));
  expect(new Set(values).size).toBe(1);
  return values[0]!;
};

// 主栏（2026-12-17 修订）：整列浅灰底，悬停加深一级，选中浅主色底
const mainBg = color(same(MAIN, "", "background"));
const mainBgs = [
  mainBg,
  color(same(MAIN, " .shell-item:hover", "background")),
  color(same(MAIN, ' .shell-item[aria-current="page"]', "background")),
];
const mainForegrounds = {
  品牌名: prop(".shell-brand", "color"),
  导航文字: prop(".shell-item", "color"),
  未开放项: prop(".shell-item.is-not-open", "color"),
  未开放标记: prop(".not-open-tag", "color"),
  区块说明: prop(".shell-note", "color"),
  用户名: prop(".user-name", "color"),
  领域名称: prop(".user-domain", "color"),
  选中文字: same(MAIN, ' .shell-item[aria-current="page"]', "color"),
};

// 二级栏：白底，悬停浅灰，选中浅主色底
const subBgs = [
  surface,
  over(color(prop(".shell-item:hover", "background")), surface),
  over(color(prop('.shell-item[aria-current="page"]', "background")), surface),
];
const subForegrounds = {
  二级标题: prop(".sub-head", "color"),
  导航文字: prop(".shell-item", "color"),
  未开放项: prop(".shell-item.is-not-open", "color"),
  未开放标记: prop(".not-open-tag", "color"),
  分组标题: prop(".sub-sec", "color"),
  二级说明: prop(".sub-note", "color"),
  展开收起: prop(".sub-toggle", "color"),
  选中文字: prop('.shell-item[aria-current="page"]', "color"),
};

it("应用底色为浅灰 --ctx-background；菜单区与内容区为白色圆角悬浮面板", () => {
  expect(prop(".app-shell", "background")).toBe("var(--ctx-background)");
  expect(prop(".app-shell", "padding")).toBe("8px");
  expect(prop(".app-shell", "gap")).toBe("8px");
  for (const area of [".shell-sidebar", ".shell-main"]) {
    expect(prop(area, "background")).toBe("var(--ctx-surface)");
    expect(prop(area, "border-radius")).toBe("var(--ctx-radius)");
    expect(prop(area, "box-shadow")).not.toBe("none");
  }
});

it("一级菜单整列浅灰底（与选中底色深浅相近），二级栏白底；以 1px --ctx-border 分隔；不再使用深色 --ctx-nav", () => {
  expect(contrast(mainBg, surface)).toBeGreaterThan(1.05);
  expect(contrast(mainBg, surface)).toBeLessThan(1.2);
  for (const root of SUB)
    expect(prop(root, "background")).toBe("var(--ctx-surface)");
  for (const root of [...MAIN, ...SUB])
    expect(prop(root, "border-right")).toBe("1px solid var(--ctx-border)");
  expect(prop(".shell-sidebar > :last-child", "border-right")).toBe("0");
  expect(shell).not.toMatch(/--ctx-nav/);
});

it.each(Object.entries(mainForegrounds))(
  "一级菜单 %s 在浅灰底、悬停、选中背景上对比度 ≥ 4.5:1",
  (_, value) => {
    for (const bg of mainBgs)
      expect(contrast(color(value), bg)).toBeGreaterThanOrEqual(4.5);
  },
);

it.each(Object.entries(subForegrounds))(
  "二级栏 %s 在白底、悬停、选中背景上对比度 ≥ 4.5:1",
  (_, value) => {
    for (const bg of subBgs)
      expect(contrast(color(value), bg)).toBeGreaterThanOrEqual(4.5);
  },
);

it("一级选中指示条为 2px 主色；二级栏不显示指示条", () => {
  expect(prop('.shell-item[aria-current="page"]::before', "width")).toBe("2px");
  expect(prop('.shell-item[aria-current="page"]::before', "background")).toBe(
    "var(--ctx-primary)",
  );
  for (const root of [".sub-panel", ".sub-rail"])
    expect(
      prop(`${root} .shell-item[aria-current="page"]::before`, "display"),
    ).toBe("none");
});
