import { personalDefault } from "../../features/personas/defaults";
import { useRef, useState } from "react";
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
            <h3 className="account-section-title">基本信息</h3>
            {core.status === "ready" && (
              <>
                <div className="account-row">
                  首选名称<span>{core.preferredName || "未设置"}</span>
                </div>
                <div className="account-row">
                  邮箱<span>{core.contactEmail || "未提供联系邮箱"}</span>
                </div>
              </>
            )}
            {a.status === "ready" ? (
              <>
                <div className="account-row">
                  所属团队
                  <span>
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
                  </span>
                </div>
                <div className="account-row">
                  所属领域
                  <span>{a.domains.map(display).join("、") || "无"}</span>
                </div>
              </>
            ) : (
              <Unavailable
                status={a.status}
                name="团队与领域"
                reload={reload}
              />
            )}
            <h3 className="account-section-title">身份与访问</h3>
            <div className="account-row">
              持有的 Persona
              <span>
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
              </span>
            </div>
            {d.status === "ready" ? (
              <div className="account-row">
                本人默认
                {/* ready 已由 BFF 排除系统默认；仅复核最新持有集合，无需再访问管理接口。 */}
                <span>{personalDefault(d.persona, personas, null)}</span>
              </div>
            ) : (
              <Unavailable status={d.status} name="本人默认" reload={reload} />
            )}
            <div className="account-row">
              权限
              <button
                data-settings-focus="profile-permissions"
                onClick={() => ctx.open({ section: "permissions" })}
              >
                查看权限
              </button>
            </div>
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
