import { useState } from "react";
import type { values } from "./read";
import { type EditorProps, usePropertyEditor } from "./usePropertyEditor";
import { PropertyWriteFeedback } from "./PropertyWriteFeedback";

type Row = Awaited<ReturnType<typeof values>>["items"][number];
const limit = "9007199254740991";
function integerText(raw: string) {
  if (!/^-?[0-9]+$/.test(raw)) return undefined;
  const digits = raw.replace(/^-?0*/, "") || "0";
  if (
    digits.length > limit.length ||
    (digits.length === limit.length && digits > limit)
  )
    return undefined;
  return raw.startsWith("-") && digits !== "0" ? "-" + digits : digits;
}
export function editable(row: Row) {
  return (
    row.editable &&
    row.definition.supported &&
    row.definition.name !== "password" &&
    row.state !== "unrepresentable" &&
    (row.definition.fieldType !== "integer" ||
      row.state === "absent" ||
      integerText(row.displayValue ?? "") !== undefined)
  );
}
export function ValueEditor(props: EditorProps & { row: Row }) {
  const { row, revision } = props;
  const {
    definition: { name, displayName, fieldType, description },
  } = row;
  const integer = fieldType === "integer";
  const [raw, setRaw] = useState(row.displayValue ?? "");
  const editor = usePropertyEditor(props);
  function submit() {
    const text = raw.trim();
    const value = !text ? null : integer ? integerText(text) : text;
    if (value === undefined)
      return editor.fail("请输入 -" + limit + " 至 " + limit + " 的十进制整数");
    if (value === (row.displayValue ?? null)) return editor.cancel();
    return editor.save({ kind: "value", body: { revision, name, value } });
  }
  return (
    <PropertyWriteFeedback
      title="编辑自定义属性"
      editor={editor}
      submit={submit}
    >
      <label>
        {displayName?.trim() || name}（{integer ? "整数" : "文本"}）
        <input
          type="text"
          value={raw}
          onChange={(e) => setRaw(e.target.value)}
        />
      </label>
      {description && <small>{description}</small>}
      <p>留空保存仅清除此项的值，属性定义会保留。</p>
    </PropertyWriteFeedback>
  );
}
