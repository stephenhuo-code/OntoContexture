import { Link } from "react-router";
import type {
  LineageResult,
  MetricDiffResult,
  ObjectCardResult,
  Result,
  TableResult,
  UnknownResult,
} from "./adapters";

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

const CATALOG = new Set(["database", "databaseSchema", "table"]);

function NodeLink({ node }: { node: LineageResult["nodes"][number] }) {
  const label = node.display_name || node.fqn;
  return CATALOG.has(node.entity_type) ? (
    <Link to={`/assets/${node.entity_type}/${encodeURIComponent(node.fqn)}`}>
      {label}
    </Link>
  ) : (
    <span>{label}</span>
  );
}

/** 血缘子图（以中心实体为中心，上游 → 中心 → 下游；节点可跳转资产页） */
function ResultLineage({ result }: { result: LineageResult }) {
  const node = (fqn: string) =>
    result.nodes.find((n) => n.fqn === fqn) ?? { fqn, entity_type: "table" };
  const up = result.edges
    .filter((e) => e.to === result.center)
    .map((e) => node(e.from));
  const down = result.edges
    .filter((e) => e.from === result.center)
    .map((e) => node(e.to));
  const center = node(result.center);
  return (
    <figure className="agent-result agent-lineage" aria-label="血缘">
      <figcaption>血缘</figcaption>
      <ul aria-label="上游">
        {up.length ? (
          up.map((n) => (
            <li key={n.fqn}>
              <NodeLink node={n} />
            </li>
          ))
        ) : (
          <li>无上游</li>
        )}
      </ul>
      <p className="agent-lineage__center">
        <strong>{center.display_name || center.fqn}</strong>
      </p>
      <ul aria-label="下游">
        {down.length ? (
          down.map((n) => (
            <li key={n.fqn}>
              <NodeLink node={n} />
            </li>
          ))
        ) : (
          <li>无下游</li>
        )}
      </ul>
    </figure>
  );
}

/** 对象卡片（对象详情页由 027 提供，007 只有夹具） */
function ResultObjectCard({ result }: { result: ObjectCardResult }) {
  return (
    <figure
      className="agent-result agent-card"
      aria-label={`${result.object_type} ${result.id}`}
    >
      <figcaption>
        {result.object_type} · {result.id}
      </figcaption>
      <dl>
        {result.fields.map((f) => (
          <div key={f.label}>
            <dt>{f.label}</dt>
            <dd>{f.value}</dd>
          </div>
        ))}
      </dl>
      {result.link ? (
        <a href={result.link}>查看对象详情</a>
      ) : (
        <small>对象详情页由后续特性提供</small>
      )}
    </figure>
  );
}

/** 口径差异（逐项对比） */
function ResultMetricDiff({ result }: { result: MetricDiffResult }) {
  return (
    <figure className="agent-result" aria-label="口径差异">
      <figcaption>口径差异</figcaption>
      <table>
        <thead>
          <tr>
            <th>对比项</th>
            <th>{result.left_label}</th>
            <th>{result.right_label}</th>
            <th>结论</th>
          </tr>
        </thead>
        <tbody>
          {result.items.map((i) => (
            <tr key={i.aspect}>
              <td>{i.aspect}</td>
              <td>{i.left}</td>
              <td>{i.right}</td>
              <td>{(i.differs ?? i.left !== i.right) ? "不同" : "一致"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}

/** 无法识别：退化为原文显示（不猜测结构） */
function ResultUnknown({ result }: { result: UnknownResult }) {
  return (
    <details className="agent-result">
      <summary>工具 {result.tool} 的原始输出</summary>
      <pre>{result.raw.slice(0, 20000)}</pre>
    </details>
  );
}

/** 结果组件分发（T074、T092） */
export function ResultView({ result }: { result: Result | null }) {
  if (!result) return null;
  switch (result.type) {
    case "table":
      return <ResultTable result={result} />;
    case "lineage":
      return <ResultLineage result={result} />;
    case "object_card":
      return <ResultObjectCard result={result} />;
    case "metric_diff":
      return <ResultMetricDiff result={result} />;
    case "unknown":
      return <ResultUnknown result={result} />;
  }
}
