// 042 文案拆分（FR-065，research R11）：拆分后汇总对象与拆分前逐项相同，各模块顶层键互不重名。
// US1 起旧外壳文案（nav.*、pendingTitle、pendingDescription、overview）随旧导航移除，已从快照删去。
import { describe, expect, it } from "vitest";

import { zh } from "../i18n/zh-CN";
import snapshot from "./fixtures/zh-CN.snapshot.json";
import { flatten } from "./i18n-flatten";

const modules = import.meta.glob<{ default: Record<string, unknown> }>(
  "/src/i18n/zh-CN/*.ts",
  { eager: true },
);

describe("zh-CN 拆分", () => {
  it("拆分为按模块的多个文件", () => {
    const names = Object.keys(modules).map((p) => p.split("/").pop());
    expect(names).toEqual(
      expect.arrayContaining([
        "common.ts",
        "session.ts",
        "shell.ts",
        "home.ts",
        "examples.ts",
      ]),
    );
  });

  it("汇总对象与拆分前快照逐项相同", () => {
    const flat = flatten(zh);
    for (const [path, value] of Object.entries(snapshot)) {
      expect(flat[path], path).toBe(value);
    }
  });

  it("各模块文件的顶层键互不重名，且汇总对象只由模块组成", () => {
    const seen = new Map<string, string>();
    for (const [file, mod] of Object.entries(modules)) {
      for (const key of Object.keys(mod.default)) {
        expect(
          seen.get(key),
          `${key} 同时出现在 ${seen.get(key)} 与 ${file}`,
        ).toBeUndefined();
        seen.set(key, file);
      }
    }
    expect(new Set(Object.keys(zh))).toEqual(new Set(seen.keys()));
  });
});
