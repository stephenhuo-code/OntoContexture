import { DefinitionEditor } from "./DefinitionEditor";
import type { Editing } from "./usePropertyEditor";
import { Button, TextInput } from "@contexture/ui";
import { useCallback, useEffect, useRef, useState } from "react";
import { ErrorNotice } from "../../shell/feedback/ErrorNotice";
import { PropertyRow } from "./PropertyRow";
import {
  browserWriter,
  catalog,
  categories,
  type Category,
  type Scope,
  useRead,
} from "./read";

type SectionProps = Scope &
  Editing & {
    restored?: unknown;
    remember: (state: unknown) => void;
  };
function restore(value: unknown) {
  const state = value && typeof value === "object" ? value : {};
  const category: Category =
    "category" in state &&
    (state.category === "table" || state.category === "glossaryTerm")
      ? state.category
      : "user";
  return {
    category,
    query:
      "query" in state && typeof state.query === "string" ? state.query : "",
    scroll:
      "scroll" in state &&
      typeof state.scroll === "number" &&
      Number.isFinite(state.scroll)
        ? Math.max(0, state.scroll)
        : 0,
  };
}

export function CustomPropertiesSection(props: SectionProps) {
  if (props.signal.aborted) return null;
  return <Catalog key={props.epoch} {...props} />;
}

function Catalog({
  signal,
  epoch,
  remember,
  restored,
  ...editing
}: SectionProps) {
  const [selected, select] = useState<string | null>();
  const close = useCallback(() => select(undefined), []);
  const [view, setView] = useState(() => restore(restored));
  const { category, query } = view;
  const load = useCallback(
    (s: AbortSignal) => catalog(category, s),
    [category],
  );
  const { data, failure, retry } = useRead({ signal, epoch }, load);
  const list = useRef<HTMLUListElement>(null);
  useEffect(() => {
    if (data && list.current) list.current.scrollTop = view.scroll;
  }, [data, view.scroll]);
  function change(next: typeof view) {
    close();
    setView(next);
    remember(next);
  }
  if (signal.aborted) return null;
  const unavailable = data?.unavailable === undefined ? [] : data.unavailable;
  const writer = browserWriter();
  const write = editing.write ?? writer;
  const revision =
    write &&
    Array.isArray(unavailable) &&
    unavailable.every((reason) =>
      ["fieldTypes", "editProtection", "createProtection"].includes(reason),
    ) &&
    typeof data?.revision === "string" &&
    data.revision.trim()
      ? data.revision
      : undefined;
  const create =
    revision &&
    (editing.write || writer?.permits("create")) &&
    !unavailable.includes("fieldTypes") &&
    !unavailable.includes("createProtection") &&
    data?.canCreate === true &&
    Array.isArray(data.createTypes) &&
    data.createTypes.length > 0 &&
    data.createTypes.every((t) => t === "string" || t === "integer");
  const edit =
    revision &&
    (editing.write || writer?.permits("edit")) &&
    !unavailable.includes("editProtection") &&
    data?.canEdit === true;
  const item = data?.items.find((x) => x.name === selected);
  const key = query.trim().toLowerCase();
  const filtered = data?.items.filter((item) =>
    [item.name, item.displayName].some((text) =>
      text?.toLowerCase().includes(key),
    ),
  );
  return (
    <section className="cp-section" aria-label="自定义属性">
      <h1>自定义属性</h1>
      <div className="cp-tabs" role="group" aria-label="对象类别">
        {(Object.keys(categories) as Category[]).map((id) => (
          <button
            key={id}
            aria-pressed={category === id}
            onClick={() => change({ category: id, query: "", scroll: 0 })}
          >
            {categories[id]}
          </button>
        ))}
      </div>
      {create && <Button onClick={() => select(null)}>新增属性</Button>}
      {revision &&
        data &&
        (selected === null ? create : edit && item?.supported) && (
          <DefinitionEditor
            {...editing}
            write={write}
            signal={signal}
            revision={revision}
            data={data}
            item={item}
            close={close}
            reload={retry}
          />
        )}
      <TextInput
        type="search"
        label="搜索属性名称"
        placeholder="搜索属性名称"
        value={query}
        onChange={(e) => change({ ...view, query: e.target.value, scroll: 0 })}
      />
      {data && data.unavailable?.includes("configuration") && (
        <p role="status">自定义属性尚未配置</p>
      )}
      {data?.unavailable?.includes("fieldTypes") && (
        <p role="status">无法读取可用类型，暂时不能新增属性。</p>
      )}
      {failure ? (
        <ErrorNotice error={failure} onRetry={retry} />
      ) : !data ? (
        <p role="status">正在加载属性定义…</p>
      ) : !data.items.length ? (
        data.unavailable?.includes("configuration") ? null : (
          <p>暂无自定义属性</p>
        )
      ) : !filtered?.length ? (
        <p>
          没有匹配的属性{" "}
          <Button
            variant="ghost"
            onClick={() => change({ ...view, query: "", scroll: 0 })}
          >
            清除筛选
          </Button>
        </p>
      ) : (
        <ul
          className="cp-list"
          ref={list}
          onScroll={(event) =>
            remember({ ...view, scroll: event.currentTarget.scrollTop })
          }
        >
          {filtered.map((item) => (
            <PropertyRow
              key={item.name}
              item={item}
              onEdit={
                edit && item.supported ? () => select(item.name) : undefined
              }
            />
          ))}
        </ul>
      )}
      <p className="cp-note">
        这里维护{categories[category]}的属性定义。
        {category === "user"
          ? "在个人资料中填写本人的值。"
          : "此处不编辑属性值。"}
      </p>
    </section>
  );
}
