export const limit = "9007199254740991";
export function integerText(raw: string) {
  if (!/^-?[0-9]+$/.test(raw)) return undefined;
  const digits = raw.replace(/^-?0*/, "") || "0";
  if (
    digits.length > limit.length ||
    (digits.length === limit.length && digits > limit)
  )
    return undefined;
  return raw.startsWith("-") && digits !== "0" ? "-" + digits : digits;
}
export function nameError(name: string, items: { name: string }[]) {
  if (
    name.length > 256 ||
    !/^[A-Za-z0-9][A-Za-z0-9 _.,;%#@!'(){}[\]|=+?`-]*$/.test(name)
  )
    return "属性名须为 1–256 个允许的字符，以英文字母或数字开头。";
  const key = name.trimEnd();
  if (
    items.some(
      (i) => i.name.replace(/ +$/, "").toLowerCase() === key.toLowerCase(),
    )
  )
    return "属性名已存在";
}
