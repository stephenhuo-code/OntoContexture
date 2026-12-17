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
/** 解析颜色：var(--ctx-*) 取 tokens.css 的值，三位十六进制展开为六位 */
function color(value: string): RGBA {
  const token = /^var\((--ctx-[a-z-]+)\)$/.exec(value)?.[1];
  const raw = token
    ? new RegExp(`${token}:\\s*(#[0-9a-f]+)`, "i").exec(tokens)![1]!
    : value;
  return parse(raw.length === 4 ? raw.replace(/(\w)/g, "$1$1") : raw);
}
const surface = color("var(--ctx-surface)");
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

// 二级栏（治理、上下文中心）按确认原型为浅色：白底、浅灰悬停、浅主色选中底配主色文字
const SUB = [".sub-panel", ".sub-rail"];
const subProp = (suffix: string, name: string) => {
  const values = SUB.map((root) => prop(`${root}${suffix}`, name));
  expect(new Set(values).size).toBe(1);
  return values[0]!;
};
const subHover = color(subProp(" .shell-item:hover", "background"));
const subSelected = color(
  subProp(' .shell-item[aria-current="page"]', "background"),
);
const subForegrounds = {
  标题: prop(".sub-head", "color"),
  导航文字: subProp(" .shell-item", "color"),
  未开放项: subProp(" .shell-item.is-not-open", "color"),
  未开放标记: prop(".sub-panel .not-open-tag", "color"),
  分组标题: prop(".sub-sec", "color"),
  区块说明: prop(".sub-note", "color"),
  展开收起: prop(".sub-toggle", "color"),
  选中文字: subProp(' .shell-item[aria-current="page"]', "color"),
};

it("沿用深色侧栏 --ctx-nav: #18243b", () => {
  expect(prop(".main-panel", "background")).toBe("var(--ctx-nav)");
  expect(/--ctx-nav:\s*#18243b/i.test(tokens)).toBe(true);
});

it("二级栏为浅色：背景 --ctx-surface，分隔线 --ctx-border", () => {
  for (const root of SUB) {
    expect(prop(root, "background")).toBe("var(--ctx-surface)");
    expect(prop(root, "border-right")).toBe("1px solid var(--ctx-border)");
  }
});

it.each(Object.entries(foregrounds))(
  "主栏 %s 在背景、悬停、选中上对比度 ≥ 4.5:1",
  (_, color) => {
    const fg = parse(color);
    for (const bg of [nav, over(hover, nav), over(selected, nav)])
      expect(contrast(fg, bg)).toBeGreaterThanOrEqual(4.5);
  },
);

it.each(Object.entries(subForegrounds))(
  "二级栏 %s 在白底、悬停、选中上对比度 ≥ 4.5:1",
  (_, value) => {
    const fg = color(value);
    for (const bg of [
      surface,
      over(subHover, surface),
      over(subSelected, surface),
    ])
      expect(contrast(fg, bg)).toBeGreaterThanOrEqual(4.5);
  },
);

it("选中指示条为 2px", () => {
  expect(prop('.shell-item[aria-current="page"]::before', "width")).toBe("2px");
});
