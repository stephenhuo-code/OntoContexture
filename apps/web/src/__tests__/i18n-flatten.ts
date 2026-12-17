// 文案拆分一致性测试辅助：把文案对象展开为“路径 → 值”，函数以占位参数调用后的结果表示
export function flatten(
  value: unknown,
  prefix = "",
  out: Record<string, string> = {},
): Record<string, string> {
  if (typeof value === "function") {
    const args = Array.from({ length: value.length }, (_, i) => `<${i}>`);
    out[prefix] =
      `fn:${String((value as (...a: string[]) => unknown)(...args))}`;
  } else if (value !== null && typeof value === "object") {
    const entries = Object.entries(value as Record<string, unknown>);
    if (entries.length === 0) out[prefix] = Array.isArray(value) ? "[]" : "{}";
    for (const [k, v] of entries)
      flatten(v, prefix ? `${prefix}.${k}` : k, out);
  } else {
    out[prefix] = JSON.stringify(value);
  }
  return out;
}
