import { useEffect, useRef, useState } from "react";
import { bff } from "../../api";
import { zh } from "../../i18n/zh-CN";
import { useShellSession } from "../ShellSessionProvider";
import { settingsRegistry, type SectionContext } from "./registry";
import { personaLabel } from "./PersonaLabel";
import { useCapabilities } from "./SettingsHost";
import { Projection, Unavailable, display } from "./Projection";

function Editor({
  original,
  ctx,
  cancel,
  reload,
}: {
  original: string | null;
  ctx: SectionContext;
  cancel: () => void;
  reload: () => void;
}) {
  const [value, set] = useState(original ?? "");
  const [busy, wait] = useState(false);
  const [error, fail] = useState("");
  const [locked, lock] = useState(false);
  const entry = useRef<HTMLTextAreaElement>(null);
  const { notify } = useShellSession();
  const active = useRef(false);
  useEffect(() => {
    active.current = true;
    entry.current?.focus();
    const remove = ctx.pushLayer(cancel);
    return () => {
      remove();
      active.current = false;
    };
  }, [ctx, cancel]);
  async function save() {
    wait(true);
    try {
      const { data, response } = await bff.PATCH(
        "/bff/v1/settings/profile/bio",
        {
          body: { originalDescription: original, description: value },
          signal: ctx.signal,
        },
      );
      if (!active.current || ctx.signal.aborted) return;
      if (response.status === 401) {
        window.dispatchEvent(new Event("settings-expired"));
        return;
      }
      if (
        response.status === 200 &&
        data &&
        "description" in data &&
        data.outcome.status === "completed" &&
        (data.description ?? "") === value
      ) {
        notify("简介已更新");
        reload();
        return;
      }
      if (response.status === 409) {
        lock(true);
        fail("简介已被其他窗口修改，存在冲突。");
        return;
      }
      if (response.status === 202) {
        lock(true);
        fail(
          data?.outcome.status === "pending_approval"
            ? "等待审批"
            : "更新进行中",
        );
        return;
      }
      fail(
        response.status === 403
          ? "无权编辑简介"
          : response.status >= 500
            ? "尚未确认更新"
            : "保存失败，请重试",
      );
    } catch {
      fail("尚未确认更新");
    } finally {
      wait(false);
    }
  }
  return (
    <div
      className="account-shade"
      onClick={(e) => {
        if (e.target === e.currentTarget) cancel();
      }}
    >
      <div
        className="account-edit"
        role="dialog"
        aria-label="编辑简介"
        aria-modal="true"
      >
        <h3>编辑简介</h3>
        <textarea
          aria-label="简介"
          ref={entry}
          rows={6}
          value={value}
          disabled={busy}
          onChange={(e) => set(e.target.value)}
        />
        {error && (
          <p role="alert">
            {error} 重新读取会放弃当前草稿。
            <button onClick={reload}>重新读取</button>
          </p>
        )}
        <button onClick={cancel}>取消</button>
        <button
          disabled={busy || locked || value === (original ?? "")}
          onClick={() => void save()}
        >
          保存
        </button>
      </div>
    </div>
  );
}
export function ProfileSection(ctx: SectionContext) {
  const { session, choose, navLoading } = useShellSession();
  const { user, personas } = session;
  const canTeam =
    useCapabilities()?.memberTeams === "visible" &&
    settingsRegistry.section("members");
  const Extension = settingsRegistry.extension();
  const [editing, set] = useState(false);
  const edit = useRef<HTMLButtonElement>(null);
  const name = user.display_name || user.user_id;
  const cancel = () => {
    set(false);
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
                    <button ref={edit} onClick={() => set(true)}>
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
            <h3>基本信息</h3>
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
            <h3>身份与访问</h3>
            <div className="account-row">
              持有的 Persona
              <span>
                {personas.length
                  ? personas.map((p) => (
                      <button
                        key={p.id}
                        disabled={navLoading}
                        onClick={() => void choose(p.id).then(reload)}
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
                <span>{d.persona ? personaLabel(d.persona) : "未设置"}</span>
              </div>
            ) : (
              <Unavailable status={d.status} name="本人默认" reload={reload} />
            )}
            <div className="account-row">
              权限
              <button onClick={() => ctx.open({ section: "permissions" })}>
                查看权限
              </button>
            </div>
            {Extension && (
              <Extension
                signal={ctx.signal}
                epoch={ctx.epoch}
                pushLayer={ctx.pushLayer}
                invalidateSelf={reload}
              />
            )}
          </div>
          {editing && core.status === "ready" && (
            <Editor
              ctx={ctx}
              original={core.description}
              cancel={cancel}
              reload={() => {
                cancel();
                reload();
              }}
            />
          )}
        </>
      )}
    </Projection>
  );
}
