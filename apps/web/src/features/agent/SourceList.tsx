import { Link } from "react-router";
import { typeLabel } from "../assets/labels";
import type { Source } from "./model";

const CATALOG = new Set(["database", "databaseSchema", "table"]);

const time = (at: number | null) =>
  at ? new Date(at * 1000).toLocaleString("zh-CN", { hour12: false }) : "—";

/** 来源区（FR-008）：只列 Agent 实际读取的资产与数据源 */
export function SourceList({ sources }: { sources: Source[] }) {
  if (!sources.length) return null;
  return (
    <section className="agent-sources" aria-label="来源">
      <h4>来源</h4>
      <ul>
        {sources.map((s) =>
          s.kind === "om_asset" ? (
            <li key={s.key}>
              <span>{typeLabel(s.entityType ?? "")}</span>{" "}
              {s.entityType && CATALOG.has(s.entityType) ? (
                <Link
                  to={`/assets/${s.entityType}/${encodeURIComponent(s.fqn ?? "")}`}
                >
                  {s.fqn}
                </Link>
              ) : (
                <span>{s.fqn}</span>
              )}{" "}
              <small>OpenMetadata · 读取于 {time(s.readAt)}</small>
            </li>
          ) : (
            <li key={s.key}>
              <span>数据源 {s.dataSource}</span>{" "}
              <small>
                {s.tool} · {s.rowCount ?? "—"} 行 · 查询于 {time(s.readAt)}
              </small>
            </li>
          ),
        )}
      </ul>
    </section>
  );
}
