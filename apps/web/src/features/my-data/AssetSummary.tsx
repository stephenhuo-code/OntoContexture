import { typeLabel } from "../assets/labels";
import type { Summary } from "./api";

export function AssetSummary({ data }: { data: Summary }) {
  const { item, owners, domains, unavailable } = data;
  function labels(refs: Summary["owners"], field: "owners" | "domains") {
    const values = refs.map(
      (ref) => ref.displayName || ref.name || ref.fullyQualifiedName || ref.id,
    );
    if (unavailable.includes(field)) values.push("暂时无法核实");
    return values.join("、") || "未设置";
  }
  const ownersOf = (type: string) =>
    labels(
      owners.filter((ref) => ref.type === type),
      "owners",
    );
  return (
    <article className="md-asset">
      <header>
        <strong>{item.displayName || item.name}</strong>
        {item.displayName && <small>{item.name}</small>}
      </header>
      <h3>资产信息</h3>
      <dl>
        <dt>类型</dt>
        <dd>{typeLabel(item.asset.entityType)}</dd>
        <dt>领域</dt>
        <dd>{labels(domains, "domains")}</dd>
        {item.asset.parentTableId && (
          <>
            <dt>所属表</dt>
            <dd>{item.asset.parentTableId}</dd>
          </>
        )}
        <dt>所属团队</dt>
        <dd>{ownersOf("team")}</dd>
        <dt>负责人</dt>
        <dd>{ownersOf("user")}</dd>
        <dt>描述</dt>
        <dd>
          {unavailable.includes("description")
            ? "暂时无法核实"
            : data.description || "暂无描述"}
        </dd>
      </dl>
    </article>
  );
}
