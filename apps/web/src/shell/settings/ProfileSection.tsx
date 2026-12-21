import { personalDefault } from "../../features/personas/defaults";
import { useId, useRef, useState } from "react";
import { BioEditor } from "./BioEditor";
import { zh } from "../../i18n/zh-CN";
import { useShellSession } from "../ShellSessionProvider";
import { settingsRegistry, type SectionContext } from "./registry";
import { personaLabel } from "./PersonaLabel";
import { useCapabilities } from "./SettingsHost";
import { Projection, Unavailable, display } from "./Projection";

export function ProfileSection(ctx: SectionContext) {
  const { session, choose, navLoading } = useShellSession();
  const { user, personas } = session;
  const basicTitle = useId();
  const accessTitle = useId();
  const canTeam =
    useCapabilities()?.memberTeams === "visible" &&
    settingsRegistry.section("members");
  const Extension = settingsRegistry.extension();
  const [revision, refreshValues] = useState(0);
  const [editing, set] = useState(false);
  // 扩展提交可早于打开简介编辑器，通知回调必须读取当前编辑状态。
  const draft = useRef<{ refresh?: () => void } | null>(null);
  const edit = useRef<HTMLButtonElement>(null);
  const name = user.display_name || user.user_id;
  const cancel = () => {
    const refresh = draft.current?.refresh;
    draft.current = null;
    set(false);
    if (!ctx.signal.aborted) refresh?.();
    requestAnimationFrame(() => edit.current?.focus());
  };
  return (
    <Projection section="profile" ctx={ctx}>
      {({ core, affiliations: a, personalDefault: d }, reload) => (
        <>
          <div
            ref={(el) => {
              el?.toggleAttribute("inert", editing);
            }}
          >
            <div className="account-cover" />
            <div className="account-summary">
              <span>{name.slice(0, 1)}</span>
              <strong>{name}</strong> {user.user_id}
              {user.roles
                .map((r) => (Object.hasOwn(zh.roles, r) ? zh.roles[r] : r))
                .join(" · ")}
              {core.status === "ready" ? (
                <>
                  <p>{core.description || "暂无简介"}</p>
                  {core.canEditDescription && (
                    <button
                      ref={edit}
                      onClick={() => {
                        draft.current = {};
                        set(true);
                      }}
                    >
                      编辑简介
                    </button>
                  )}
                </>
              ) : (
                <Unavailable
                  status={core.status}
                  name="基本资料"
                  reload={reload}
                />
              )}
            </div>
            <section className="profile-group" aria-labelledby={basicTitle}>
              <h3 id={basicTitle}>基本信息</h3>
              <dl>
                {core.status === "ready" && (
                  <>
                    <div>
                      <dt>首选名称</dt>
                      <dd>{core.preferredName || "未设置"}</dd>
                    </div>
                    <div>
                      <dt>邮箱</dt>
                      <dd>{core.contactEmail || "未提供联系邮箱"}</dd>
                    </div>
                  </>
                )}
                <div>
                  <dt>所属团队</dt>
                  <dd>
                    {a.status === "ready" ? (
                      <>
                        {a.teams.length
                          ? a.teams.map((team) =>
                              canTeam ? (
                                <button
                                  key={team.id}
                                  data-settings-focus={"team-" + team.id}
                                  onClick={() =>
                                    ctx.open({
                                      section: "members",
                                      initialTeamId: team.id,
                                    })
                                  }
                                >
                                  {display(team)}
                                </button>
                              ) : (
                                <span key={team.id}>{display(team)} </span>
                              ),
                            )
                          : "无"}
                      </>
                    ) : (
                      <Unavailable
                        status={a.status}
                        name="所属团队"
                        reload={reload}
                      />
                    )}
                  </dd>
                </div>
              </dl>
            </section>
            <section className="profile-group" aria-labelledby={accessTitle}>
              <h3 id={accessTitle}>身份与访问</h3>
              <dl>
                <div>
                  <dt>
                    用户角色<small>切换工作区展示，不改变访问权限。</small>
                  </dt>
                  <dd>
                    {personas.length
                      ? personas.map((p) => (
                          <button
                            key={p.id}
                            disabled={navLoading}
                            onClick={() =>
                              void choose(p.id, ctx.signal).then(() => {
                                if (!ctx.signal.aborted) reload();
                              })
                            }
                          >
                            {personaLabel(p)}
                          </button>
                        ))
                      : "无"}
                  </dd>
                </div>
                <div>
                  <dt>
                    默认用户角色<small>仅显示个人保存的默认角色。</small>
                  </dt>
                  <dd>
                    {d.status === "ready" ? (
                      personalDefault(d.persona, personas, null)
                    ) : (
                      <Unavailable
                        status={d.status}
                        name="默认用户角色"
                        reload={reload}
                      />
                    )}
                  </dd>
                </div>
                <div>
                  <dt>所属领域</dt>
                  <dd>
                    {a.status === "ready" ? (
                      a.domains.map(display).join("、") || "无"
                    ) : (
                      <Unavailable
                        status={a.status}
                        name="所属领域"
                        reload={reload}
                      />
                    )}
                  </dd>
                </div>
                <div>
                  <dt>权限</dt>
                  <dd>
                    <button
                      data-settings-focus="profile-permissions"
                      onClick={() => ctx.open({ section: "permissions" })}
                    >
                      查看权限
                    </button>
                  </dd>
                </div>
              </dl>
            </section>
            {Extension && (
              <Extension
                key={JSON.stringify([
                  session.currentPersona.persona?.id,
                  revision,
                ])}
                signal={ctx.signal}
                epoch={ctx.epoch}
                pushLayer={ctx.pushLayer}
                invalidateSelf={() => {
                  if (ctx.signal.aborted) return;
                  if (draft.current) draft.current.refresh = reload;
                  else reload();
                }}
              />
            )}
          </div>
          {editing && core.status === "ready" && (
            <BioEditor
              ctx={ctx}
              original={core.description}
              cancel={cancel}
              reload={() => {
                draft.current = null;
                cancel();
                refreshValues((v) => v + 1);
                reload();
              }}
            />
          )}
        </>
      )}
    </Projection>
  );
}
