import type { SettingsPermissions } from "@contexture/ts-api";
import { NavIcon } from "../icons";
import type { SectionContext } from "./registry";
import { Projection, Unavailable, display } from "./Projection";

type Digest = Extract<SettingsPermissions["digest"], { status: "ready" }>;
type Grant = Digest["grants"][number];

function Operations({ allow, deny }: { allow: string[]; deny: string[] }) {
  return (
    <>
      {(
        [
          ["允许的操作", allow],
          ["拒绝的操作", deny],
        ] as const
      ).map(([label, values]) => (
        <div
          key={label}
          className="permission-operations"
          role="group"
          aria-label={label}
        >
          <span>{label}</span>
          {values.length
            ? values.map((value) => (
                <span className="permission-tag" key={value}>
                  {value}
                </span>
              ))
            : "无"}
        </div>
      ))}
    </>
  );
}

function GrantCard({ grant: g }: { grant: Grant }) {
  const source =
    g.source === "direct"
      ? "直接角色"
      : g.source === "teamRole"
        ? "团队继承角色"
        : g.source === "teamPolicy"
          ? "团队策略"
          : g.source;
  return (
    <article className="permission-card">
      <h4>
        {[source, ...g.teamPath.map(display), g.role && display(g.role)]
          .filter(Boolean)
          .join(" / ")}
      </h4>
      {!g.policies.length && <span>暂无策略</span>}
      {g.policies.map((p, i) => (
        <details key={p.policy.id} open={i === 0}>
          <summary>
            <strong>{display(p.policy)}</strong>
            <span>{p.ruleCount} 条规则</span>
            <NavIcon name="chevron" />
          </summary>
          <Operations allow={p.allowedOperations} deny={p.deniedOperations} />
        </details>
      ))}
    </article>
  );
}

function Stats({ digest: d }: { digest: Digest }) {
  const cards = [
    ["menu-persona", "角色总数", d.totalRoles, "按角色去重"],
    ["doc", "策略", d.totalPolicies, `${d.totalRules} 条规则`],
    ["team", "团队", d.teamCount, "涉及的团队"],
  ] as const;
  return (
    <>
      <div className="account-stats">
        {cards.map(([icon, label, value, description]) => (
          <div className="permission-card" key={label}>
            <span>
              <NavIcon name={icon} />
            </span>
            <strong>{value}</strong>
            <span>{label}</span>
            <small>{description}</small>
          </div>
        ))}
      </div>
      <Operations allow={d.effectiveOperations} deny={d.deniedOperations} />
      {!d.grants.length && <p className="account-message">暂无授权路径</p>}
    </>
  );
}

export function PermissionsSection(ctx: SectionContext) {
  return (
    <Projection section="permissions" ctx={ctx}>
      {({ membership: m, digest: d }, reload) => (
        <div className="profile-group permission-page">
          <p className="account-message">
            仅展示元数据权限来源，具体资产与数据库访问以实际授权为准。
          </p>
          <h3>成员资格</h3>
          {m.status === "ready" ? (
            <dl>
              {(
                [
                  ["团队", "您所属的团队", m.teams, "未加入团队"],
                  ["角色", "直接授予您的角色", m.directRoles, "未分配角色"],
                  [
                    "继承的角色",
                    "从所属团队继承的角色",
                    m.inheritedRoles,
                    "无继承角色",
                  ],
                ] as const
              ).map(([label, hint, items, empty]) => (
                <div key={label}>
                  <dt>
                    {label}
                    <small>{hint}</small>
                  </dt>
                  <dd>
                    {items.length
                      ? items.map((item) => (
                          <span className="permission-tag" key={item.id}>
                            {display(item)}
                          </span>
                        ))
                      : empty}
                  </dd>
                </div>
              ))}
            </dl>
          ) : (
            <Unavailable name="成员关系" status={m.status} reload={reload} />
          )}
          <h3>权限摘要</h3>
          {d.status === "ready" ? (
            <Stats digest={d} />
          ) : (
            <Unavailable name="权限摘要" status={d.status} reload={reload} />
          )}
          {(["直接角色", "团队权限"] as const).map((title) => {
            const direct = title === "直接角色";
            const grants =
              d.status === "ready"
                ? d.grants.filter((g) => (g.source === "direct") === direct)
                : [];
            return (
              <section key={title} className="profile-group">
                <h3>{title}</h3>
                {grants.length ? (
                  grants.map((grant, i) => <GrantCard grant={grant} key={i} />)
                ) : (
                  <div className="permission-empty">
                    {d.status !== "ready"
                      ? "权限摘要不可用，无法显示授权路径"
                      : direct
                        ? m.status === "ready" && !m.directRoles.length
                          ? "未分配直接角色"
                          : "暂无直接角色授权路径"
                        : "暂无团队授权路径"}
                  </div>
                )}
              </section>
            );
          })}
        </div>
      )}
    </Projection>
  );
}
