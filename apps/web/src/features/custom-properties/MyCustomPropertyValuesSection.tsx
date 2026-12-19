import { browserWriter } from "./write";
import { useState, useCallback } from "react";
import { ValueEditor, editable } from "./ValueEditor";
import type { Editing } from "./usePropertyEditor";
import { ErrorNotice } from "../../shell/feedback/ErrorNotice";
import { PropertyRow } from "./PropertyRow";
import { type Scope, useRead, values } from "./read";

export function MyCustomPropertyValuesSection(props: Scope & Editing) {
  return <Values key={props.epoch} {...props} />;
}
function Values(props: Scope & Editing) {
  const [selected, select] = useState<string>();
  const close = useCallback(() => select(undefined), []);
  const { data, failure, retry } = useRead(props, values);
  if (props.signal.aborted) return null;
  const write = props.write ?? browserWriter();
  const revision =
    write &&
    write.permits?.("value") !== false &&
    data?.unavailable === undefined &&
    typeof data?.revision === "string" &&
    data.revision.trim()
      ? data.revision
      : undefined;
  const row = data?.items.find((x) => x.definition.name === selected);
  return (
    <section className="cp-section" aria-label="自定义属性">
      {row && revision && editable(row) && (
        <ValueEditor
          {...props}
          write={write}
          row={row}
          revision={revision}
          reload={retry}
          close={close}
        />
      )}
      <h2>自定义属性</h2>
      {data && data.unavailable === "configuration" && (
        <p role="status">自定义属性尚未配置</p>
      )}

      {failure ? (
        <ErrorNotice error={failure} onRetry={retry} />
      ) : !data ? (
        <p role="status">正在加载属性值…</p>
      ) : !data.items.length ? (
        data.unavailable === "configuration" ? null : (
          <p>暂无自定义属性</p>
        )
      ) : (
        <ul className="cp-list">
          {data.items.map((entry) => {
            const { definition, state, displayValue } = entry;
            return (
              <PropertyRow
                key={definition.name}
                item={definition}
                onEdit={
                  revision && editable(entry)
                    ? () => select(definition.name)
                    : undefined
                }
                value={
                  state === "present"
                    ? displayValue
                    : state === "absent"
                      ? "未填写"
                      : "无法准确显示"
                }
              />
            );
          })}
        </ul>
      )}
    </section>
  );
}
