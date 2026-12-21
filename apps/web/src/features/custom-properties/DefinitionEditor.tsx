import { nameError } from "./validation";
import { useState } from "react";
import { categories, type catalog, type Definition } from "./read";
import { type EditorProps, usePropertyEditor } from "./usePropertyEditor";
import { PropertyWriteFeedback } from "./PropertyWriteFeedback";

type Catalog = Awaited<ReturnType<typeof catalog>>;
const labels = { string: "文本", integer: "整数" };
export function DefinitionEditor(
  props: EditorProps & { item?: Definition; data: Catalog },
) {
  const { item, data, revision } = props;
  const { category, items, createTypes } = data;
  const [name, setName] = useState(item?.name ?? "");
  const [display, setDisplay] = useState(item?.displayName ?? "");
  const [description, setDescription] = useState(item?.description ?? "");
  const [fieldType, setType] = useState(item?.fieldType ?? createTypes[0]);
  const editor = usePropertyEditor(props);
  function submit() {
    const text = description.trim();
    const displayName = display.trim() || null;
    if (!text) return editor.fail("请填写描述");
    if (item) {
      const base = { revision, name: item.name };
      const changed = text !== (item.description ?? "").trim();
      if (displayName !== (item.displayName?.trim() || null))
        return editor.save({
          kind: "edit",
          category,
          body: {
            ...base,
            displayName,
            ...(changed ? { description: text } : {}),
          },
        });
      if (!changed) return editor.cancel();
      return editor.save({
        kind: "edit",
        category,
        body: { ...base, description: text },
      });
    }
    const error = nameError(name, items);
    if (error) return editor.fail(error);
    const key = name.trimEnd();
    if (
      (fieldType !== "string" && fieldType !== "integer") ||
      !createTypes.includes(fieldType)
    )
      return editor.fail("无法确认属性类型");
    return editor.save({
      kind: "create",
      category,
      body: {
        revision,
        name: key,
        description: text,
        fieldType,
        ...(displayName ? { displayName } : {}),
      },
    });
  }
  return (
    <PropertyWriteFeedback
      title={item ? "编辑属性" : "新增" + categories[category] + "属性"}
      editor={editor}
      submit={submit}
    >
      <label>
        属性名
        <input
          disabled={!!item}
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
      </label>
      <label>
        显示名（选填）
        <input
          placeholder="默认显示属性名"
          value={display}
          onChange={(e) => setDisplay(e.target.value)}
        />
      </label>
      <label>
        类型
        <select
          disabled={!!item}
          value={fieldType}
          onChange={(e) => setType(e.target.value)}
        >
          {(item ? [item.fieldType] : createTypes).map((t) => (
            <option key={t} value={t}>
              {t === "integer" ? labels.integer : labels.string}
            </option>
          ))}
        </select>
      </label>
      <label>
        描述
        <textarea
          rows={3}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
        />
      </label>
    </PropertyWriteFeedback>
  );
}
