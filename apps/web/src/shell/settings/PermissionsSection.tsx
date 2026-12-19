import type { SectionContext } from "./registry";
import { Projection, Unavailable, display } from "./Projection";
const sources = new Map([
  ["direct", "直接角色"],
  ["teamRole", "团队继承角色"],
  ["teamPolicy", "团队策略"],
]);
export function PermissionsSection(ctx: SectionContext) {
  return (
    <Projection section="permissions" ctx={ctx}>
      {({ membership: m, digest: d }, reload) => (
        <>
          <p className="account-message">
            仅展示元数据权限来源，具体资产与数据库访问以实际授权为准。
          </p>
          {m.status === "ready" ? (
            <>
              <div className="account-row">
                所属团队<span>{m.teams.map(display).join("、") || "无"}</span>
              </div>
              <div className="account-row">
                直接角色
                <span>{m.directRoles.map(display).join("、") || "无"}</span>
              </div>
              <div className="account-row">
                团队继承角色
                <span>{m.inheritedRoles.map(display).join("、") || "无"}</span>
              </div>
            </>
          ) : (
            <Unavailable name="成员关系" status={m.status} reload={reload} />
          )}
          {d.status === "ready" ? (
            <>
              <div className="account-stats">
                <strong>角色 {d.totalRoles}</strong>
                <strong>策略 {d.totalPolicies}</strong>
                <strong>团队 {d.teamCount}</strong>
              </div>
              <h3 className="account-section-title">
                策略与规则 · {d.totalRules}
              </h3>
              <p className="account-message">
                允许操作 {d.effectiveOperations.join("、") || "无"}
              </p>
              <p className="account-message">
                拒绝操作 {d.deniedOperations.join("、") || "无"}
              </p>
              {!d.grants.length && (
                <p className="account-message">暂无授权路径</p>
              )}
              {d.grants.map((g, i) => (
                <section key={i}>
                  <h4>
                    {[
                      sources.get(g.source) ?? g.source,
                      ...g.teamPath.map(display),
                      g.role && display(g.role),
                    ]
                      .filter(Boolean)
                      .join(" / ")}
                  </h4>
                  {g.policies.map((p) => (
                    <div key={p.policy.id}>
                      <strong>
                        {display(p.policy)} · {p.ruleCount} 条规则
                      </strong>
                      <p className="account-message">
                        允许 {p.allowedOperations.join("、") || "无"}
                      </p>
                      <p className="account-message">
                        拒绝 {p.deniedOperations.join("、") || "无"}
                      </p>
                    </div>
                  ))}
                </section>
              ))}
            </>
          ) : (
            <Unavailable name="权限摘要" status={d.status} reload={reload} />
          )}
        </>
      )}
    </Projection>
  );
}
