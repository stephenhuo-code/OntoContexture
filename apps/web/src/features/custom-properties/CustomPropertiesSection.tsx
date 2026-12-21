import { browserWriter } from "./write";
import { DefinitionEditor } from "./DefinitionEditor";
import type { Editing } from "./usePropertyEditor";
import { Button, TextInput } from "@contexture/ui";
import { useCallback, useEffect, useRef, useState } from "react";
import { ErrorNotice } from "../../shell/feedback/ErrorNotice";
import "./properties.css";
import {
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
  const category: Category | undefined =
    "category" in state &&
    (state.category === "user" ||
      state.category === "table" ||
      state.category === "glossaryTerm")
      ? state.category
      : undefined;
  return {
    category,
    fieldType:
      "fieldType" in state && typeof state.fieldType === "string"
        ? state.fieldType
        : "",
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

const groups = [
  {
    id: "table",
    group: "数据资产",
    description: "为数据表定义额外的业务属性",
    path: "M3 4h18v16H3zM3 9h18M9 9v11M3 14h18",
  },
  {
    id: "glossaryTerm",
    group: "数据治理",
    description: "为业务术语定义额外的描述信息",
    path: "M19 17H7a2 2 0 0 0 0 4h12V3H7a2 2 0 0 0-2 2v14M9 8h6",
  },
  {
    id: "user",
    group: "用户与团队",
    description: "为用户资料定义额外的信息字段",
    path: "M16 8a4 4 0 1 1-8 0 4 4 0 0 1 8 0M4 21v-2a5 5 0 0 1 5-5h6a5 5 0 0 1 5 5v2",
  },
] as const;
type Group = (typeof groups)[number];
type View = ReturnType<typeof restore>;
function Summary({
  group,
  detail = false,
}: {
  group: Group;
  detail?: boolean;
}) {
  return (
    <>
      <span className={"cp-icon cp-" + group.id} aria-hidden="true">
        <svg
          width="22"
          height="22"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinejoin="round"
          strokeLinecap="round"
        >
          <path d={group.path} />
        </svg>
      </span>
      <span className="cp-summary">
        {detail ? (
          <strong role="heading" aria-level={3}>
            {categories[group.id]}
          </strong>
        ) : (
          <strong>{categories[group.id]}</strong>
        )}
        <small id={"cp-info-" + group.id}>{group.description}</small>
      </span>
    </>
  );
}
function Catalog(props: SectionProps) {
  const [view, setView] = useState(() => restore(props.restored));
  const last = useRef<Category>();
  function change(next: View) {
    setView(next);
    props.remember(next);
  }
  const active = groups.find((g) => g.id === view.category);
  return (
    <section className="cp-section cp-management" aria-label="自定义属性">
      {active ? (
        <Definitions
          {...props}
          group={active}
          view={view}
          change={change}
          back={() => {
            last.current = active.id;
            change(restore(undefined));
          }}
        />
      ) : (
        groups.map((group) => (
          <div key={group.id} className="cp-group">
            <h3>{group.group}</h3>
            <button
              type="button"
              className="cp-card"
              aria-label={categories[group.id]}
              aria-describedby={"cp-info-" + group.id}
              ref={(node) => {
                if (node && last.current === group.id) {
                  node.focus();
                  last.current = undefined;
                }
              }}
              onClick={() =>
                change({ ...restore(undefined), category: group.id })
              }
            >
              <Summary group={group} />
            </button>
          </div>
        ))
      )}
    </section>
  );
}
function typeLabel(name: string) {
  return name === "string" ? "文本" : name === "integer" ? "整数" : name;
}
function Definitions({
  signal,
  epoch,
  remember,
  group,
  view,
  change,
  back,
  ...editing
}: SectionProps & {
  group: Group;
  view: View;
  change: (next: View) => void;
  back: () => void;
}) {
  const category = group.id;
  const { query, fieldType } = view;
  const [selected, select] = useState<string | null>();
  const close = useCallback(() => select(undefined), []);
  const load = useCallback(
    (s: AbortSignal) => catalog(category, s),
    [category],
  );
  const { data, failure, retry } = useRead({ signal, epoch }, load);
  const list = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (data && list.current) list.current.scrollTop = view.scroll;
  }, [data, view.scroll]);
  if (signal.aborted) return null;
  const unavailable = data?.unavailable ?? [];
  const write = editing.write ?? browserWriter();
  const revision =
    write &&
    unavailable.every((reason) =>
      ["fieldTypes", "editProtection", "createProtection"].includes(reason),
    ) &&
    typeof data?.revision === "string" &&
    data.revision.trim()
      ? data.revision
      : undefined;
  const create =
    revision &&
    write?.permits?.("create") !== false &&
    !unavailable.includes("fieldTypes") &&
    !unavailable.includes("createProtection") &&
    data?.canCreate === true &&
    Array.isArray(data.createTypes) &&
    data.createTypes.length > 0 &&
    data.createTypes.every((t) => t === "string" || t === "integer");
  const edit =
    revision &&
    write?.permits?.("edit") !== false &&
    !unavailable.includes("editProtection") &&
    data?.canEdit === true;
  const item = data?.items.find((x) => x.name === selected);
  const key = query.trim().toLowerCase();
  const filtered =
    data?.items.filter(
      (item) =>
        (!fieldType || item.fieldType === fieldType) &&
        [item.name, item.displayName].some((text) =>
          text?.toLowerCase().includes(key),
        ),
    ) ?? [];
  const types = new Set(data?.items.map((item) => item.fieldType));
  if (fieldType) types.add(fieldType);
  const options = [...types].sort((a, b) =>
    typeLabel(a).localeCompare(typeLabel(b), "zh-CN"),
  );
  const add = create && <Button onClick={() => select(null)}>新增属性</Button>;
  return (
    <div
      onKeyDown={(event) => {
        if (
          event.key === "Escape" &&
          selected === undefined &&
          !event.defaultPrevented &&
          !event.nativeEvent.isComposing
        ) {
          event.preventDefault();
          back();
        }
      }}
    >
      <div className="cp-heading">
        <Summary group={group} detail />
        <Button autoFocus variant="ghost" aria-label="返回分类" onClick={back}>
          返回分类
        </Button>
      </div>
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
      <div className="cp-definitions">
        <div className="cp-title">
          <span className="cp-caption">自定义属性</span>
        </div>
        <div className="cp-filters">
          <div className="cp-search">
            <svg
              aria-hidden="true"
              viewBox="0 0 24 24"
              width="18"
              height="18"
              stroke="currentColor"
              fill="none"
              strokeWidth="1.6"
            >
              <circle cx="10" cy="10" r="8" />
              <path d="m16 16 5 5" />
            </svg>
            <TextInput
              type="search"
              label="搜索属性名称"
              placeholder="搜索属性名称"
              value={query}
              onChange={(e) =>
                change({ ...view, query: e.target.value, scroll: 0 })
              }
            />
          </div>
          <select
            aria-label="筛选类型"
            value={fieldType}
            disabled={!data || !types.size}
            onChange={(e) =>
              change({ ...view, fieldType: e.target.value, scroll: 0 })
            }
          >
            <option value="">全部类型</option>
            {options.map((t) => (
              <option key={t} value={t}>
                {typeLabel(t)}
              </option>
            ))}
          </select>
          {!!data?.items.length && add}
        </div>
        {data && unavailable.includes("configuration") && (
          <p role="status">自定义属性尚未配置</p>
        )}
        {unavailable.includes("fieldTypes") && (
          <p role="status">无法读取可用类型，暂时不能新增属性。</p>
        )}
        {failure ? (
          <ErrorNotice error={failure} onRetry={retry} />
        ) : !data ? (
          <p role="status">正在加载属性定义…</p>
        ) : !data.items.length &&
          unavailable.includes("configuration") ? null : (
          <div
            className="cp-scroll"
            ref={list}
            onScroll={(event) =>
              remember({ ...view, scroll: event.currentTarget.scrollTop })
            }
          >
            <table aria-label={categories[category] + "属性定义"}>
              <thead>
                <tr>
                  {["属性名称", "显示名称", "类型", "描述", "操作"].map((h) => (
                    <th key={h} scope="col">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {filtered.map((row) => (
                  <tr key={row.name} data-property="">
                    <td data-label="属性名称">
                      <strong>{row.name}</strong>
                    </td>
                    <td data-label="显示名称">
                      {row.displayName?.trim() || "—"}
                    </td>
                    <td data-label="类型">{typeLabel(row.fieldType)}</td>
                    <td data-label="描述">{row.description || "—"}</td>
                    <td data-label="操作">
                      {edit && row.supported ? (
                        <Button
                          variant="ghost"
                          aria-label={
                            "编辑 " + (row.displayName?.trim() || row.name)
                          }
                          onClick={() => select(row.name)}
                        >
                          编辑
                        </Button>
                      ) : (
                        "只读"
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {!filtered.length && (
              <div className="cp-empty">
                <span aria-hidden="true">
                  <svg
                    width="28"
                    height="28"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1.4"
                  >
                    <ellipse cx="12" cy="5" rx="9" ry="3" />
                    <path d="M3 5v14a9 3 0 0 0 18 0V5M3 12a9 3 0 0 0 18 0" />
                  </svg>
                </span>
                {data.items.length ? (
                  <>
                    <strong>没有匹配的属性</strong>
                    <Button
                      variant="ghost"
                      onClick={() =>
                        change({ ...view, query: "", fieldType: "", scroll: 0 })
                      }
                    >
                      清除筛选
                    </Button>
                  </>
                ) : (
                  <>
                    <strong>未找到自定义属性</strong>
                    <small>尚未为{categories[category]}定义自定义属性。</small>
                    {add}
                  </>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
