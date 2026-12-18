import type { operations } from "../src/bff";

type Edit =
  operations["editCustomPropertyDefinition"]["requestBody"]["content"]["application/json"];
const key = { name: "x", revision: "r" };
const edits: Edit[] = [
  { ...key, displayName: null },
  { ...key, description: "d" },
  { ...key, displayName: "label", description: "d" },
  // @ts-expect-error 不能只提交定位键
  key,
  // @ts-expect-error 必须保留编辑基线
  { name: "x", displayName: "label" },
  // @ts-expect-error 不能修改类型
  { ...key, fieldType: "integer", description: "d" },
];
void edits;
