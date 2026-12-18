import { ErrorNotice } from "../../shell/feedback/ErrorNotice";
import { PropertyRow } from "./PropertyRow";
import { type Scope, useRead, values } from "./read";

export function MyCustomPropertyValuesSection(props: Scope) {
  const { data, failure, retry } = useRead(props, values);
  if (props.signal.aborted) return null;
  return (
    <section className="cp-section" aria-label="自定义属性">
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
          {data.items.map(({ definition, state, displayValue }) => (
            <PropertyRow
              key={definition.name}
              item={definition}
              value={
                state === "present"
                  ? displayValue
                  : state === "absent"
                    ? "未填写"
                    : "无法准确显示"
              }
            />
          ))}
        </ul>
      )}
    </section>
  );
}
