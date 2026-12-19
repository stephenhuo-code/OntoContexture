import { launch, useMenuAccess } from "./settings/access";
import { settingsRegistry, type Target } from "./settings/registry";
import { personaLabel as label } from "./settings/PersonaLabel";
// 用户菜单（FR-028、FR-029）：资料、当前领域、当前 Persona（子菜单）、设置（仅管理员）、退出
import { useEffect, useRef, type KeyboardEvent } from "react";
import { useSession } from "../auth/SessionProvider";
import { zh } from "../i18n/zh-CN";
import { NavIcon } from "./icons";
import { useShellSession } from "./ShellSessionProvider";

const t = zh.shell;

export function UserMenu({
  submenu,
  setSubmenu,
  onDomain,
  onPicked,
}: {
  submenu: boolean;
  setSubmenu: (open: boolean) => void;
  onDomain: () => void;

  /** 选择 Persona 后关闭菜单 */
  onPicked: () => void;
}) {
  const { session, choose } = useShellSession();
  const access = useMenuAccess();
  const personal = access?.personal === "visible";
  const go = (target: Target) => {
    onPicked();
    launch(target);
  };
  const Header = personal ? "button" : "div";
  const auth = useSession();
  const menu = useRef<HTMLDivElement>(null);
  const sub = useRef<HTMLDivElement>(null);
  const personaRow = useRef<HTMLButtonElement>(null);
  const user = session.user;
  const name = user.display_name || user.user_id;
  const roles = user.roles.filter((role) => Object.hasOwn(zh.roles, role));
  const current = session.currentPersona;
  const personaLabel =
    current.state === "selected" && current.persona
      ? label(current.persona)
      : current.state === "unselected"
        ? t.persona.unselected
        : t.persona.unset;
  const hasPersonas = session.personas.length > 0;

  useEffect(() => {
    menu.current?.querySelector<HTMLElement>('[role="menuitem"]')?.focus();
  }, []);
  useEffect(() => {
    if (submenu)
      sub.current
        ?.querySelector<HTMLElement>('[role="menuitemradio"]')
        ?.focus();
  }, [submenu]);

  const move = (e: KeyboardEvent<HTMLDivElement>, role: string) => {
    if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
    e.preventDefault();
    const items = [
      ...(e.currentTarget.querySelectorAll<HTMLElement>(
        `[role="${role}"]:not([disabled])`,
      ) ?? []),
    ].filter((el) => el.closest('[role="menu"]') === e.currentTarget);
    const at = items.indexOf(document.activeElement as HTMLElement);
    const next =
      (at + (e.key === "ArrowDown" ? 1 : -1) + items.length) % items.length;
    items[next]?.focus();
  };

  return (
    <>
      <div
        role="menu"
        aria-label={name}
        className="user-menu"
        ref={menu}
        onKeyDown={(e) => move(e, "menuitem")}
      >
        <Header
          role={personal ? "menuitem" : "group"}
          onClick={personal ? () => go({ section: "profile" }) : undefined}
          aria-label={personal ? "个人资料" : t.menu.profile}
          className="user-menu-profile"
        >
          <strong>{name}</strong>
          {roles.length > 0 && (
            <p>{roles.map((role) => zh.roles[role]).join(" · ")}</p>
          )}
          <p>
            {zh.userId}：{user.user_id}
          </p>
          <p>
            {zh.tenant}：{user.tenant_id}
          </p>
        </Header>
        <button
          type="button"
          role="menuitem"
          className="menu-row"
          onClick={onDomain}
        >
          <NavIcon name="globe" strokeWidth={1.5} />
          <span className="menu-caption">
            <small>{t.menu.domain}</small>
            <span className="ellipsis">
              {session.currentDomain?.name ?? t.allDomains}
            </span>
          </span>
        </button>
        <button
          type="button"
          role="menuitem"
          className="menu-row"
          ref={personaRow}
          aria-haspopup={hasPersonas ? "menu" : undefined}
          aria-expanded={hasPersonas ? submenu : undefined}
          disabled={!hasPersonas}
          onClick={() => setSubmenu(!submenu)}
        >
          <NavIcon name="user" strokeWidth={1.5} />
          <span className="menu-caption">
            <small>{t.menu.persona}</small>
            <span className="ellipsis">{personaLabel}</span>
          </span>
        </button>
        {personal &&
          access?.assets === "visible" &&
          settingsRegistry.section("assets") && (
            <button
              role="menuitem"
              className="menu-row"
              onClick={() => go({ section: "assets" })}
            >
              <NavIcon name="inbox" />
              我的数据与关注
            </button>
          )}
        {(personal ||
          (session.isAdmin &&
            access !== null &&
            access?.navigation !== "denied")) && (
          <button
            type="button"
            role="menuitem"
            className="menu-row"
            onClick={() =>
              go({ section: personal ? "preferences" : "navigation" })
            }
          >
            <NavIcon name="gear" strokeWidth={1.5} />
            <span>{t.menu.settings}</span>
          </button>
        )}
        <button
          type="button"
          role="menuitem"
          className="menu-row"
          disabled={auth.logoutPending}
          onClick={() => void auth.logout()}
        >
          <NavIcon name="logout" strokeWidth={1.5} />
          <span>{t.logout}</span>
        </button>
        {auth.logoutError && <p role="alert">{zh.session.logoutFailure}</p>}
      </div>
      {submenu && (
        <div
          role="menu"
          aria-label={t.persona.submenu}
          className="user-menu persona-menu"
          ref={sub}
          onKeyDown={(e) => move(e, "menuitemradio")}
        >
          <p className="menu-hint">
            <strong>{t.persona.submenu}</strong>
            {t.persona.submenuHint}
          </p>
          {session.personas.map((p) => {
            const on =
              current.state === "selected" && current.persona?.id === p.id;
            return (
              <button
                key={p.id}
                type="button"
                role="menuitemradio"
                aria-checked={on}
                className="menu-row"
                onClick={() => {
                  onPicked();
                  if (!on) void choose(p.id);
                }}
              >
                <span className="ellipsis">{label(p)}</span>
                {on && <NavIcon name="check" strokeWidth={1.5} />}
              </button>
            );
          })}
          <p className="menu-hint">{t.persona.saveHint}</p>
        </div>
      )}
    </>
  );
}

/** Esc 逐级关闭时，子菜单关闭后焦点回到“当前 Persona” */
export function focusPersonaRow(container: HTMLElement | null) {
  container
    ?.querySelector<HTMLElement>('[role="menuitem"][aria-haspopup="menu"]')
    ?.focus();
}
