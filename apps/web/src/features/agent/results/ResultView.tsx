import type { Result, TableResult } from "./adapters";

const time = (at?: number | null) =>
  at ? new Date(at * 1000).toLocaleString("zh-CN", { hour12: false }) : "—";

function ResultTable({ result }: { result: TableResult }) {
  const s = result.source;
  return (
    <figure className="agent-result">
      {result.title && <figcaption>{result.title}</figcaption>}
      {result.truncated && (
        <p className="agent-result__notice">
          已达行数上限：只显示前 {result.limit} 行
        </p>
      )}
      <div className="agent-result__scroll">
        <table>
          <thead>
            <tr>
              {result.columns.map((c) => (
                <th key={c.key}>{c.label ?? c.key}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {result.rows.map((row, i) => (
              <tr key={i}>
                {result.columns.map((c) => (
                  <td key={c.key}>{formatCell(row[c.key])}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {s?.kind === "data_query" && (
        <small>
          数据源 {s.data_source} · {s.row_count} 行 · 查询于 {time(s.read_at)}
        </small>
      )}
    </figure>
  );
}

function formatCell(v: unknown): string {
  if (v === null || v === undefined) return "—";
  return typeof v === "object" ? JSON.stringify(v) : String(v);
}

/** 结果组件分发（T074；对象卡片、口径差异、血缘子图归 US7） */
export function ResultView({ result }: { result: Result | null }) {
  if (!result) return null;
  if (result.type === "table") return <ResultTable result={result} />;
  return null;
}
