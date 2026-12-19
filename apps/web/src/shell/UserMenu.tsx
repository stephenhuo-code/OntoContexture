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

// The session may fall back to the subject ID when a name is missing.
const uuid = /^[a-f\d]{8}(?:-[a-f\d]{4}){3}-[a-f\d]{12}$/i;

function MenuPortrait() {
  return (
    <svg aria-hidden="true" className="menu-portrait" viewBox="0 0 48 48">
      <path fill="#3468be" d="M4 49q1-13 15-15h10q14 2 15 15" />
      <path fill="#fff" d="m16 35 8 12 8-12-4-2h-8z" />
      <path fill="#efb58f" d="M20 28h8v7q-4 6-8 0z" />
      <path
        fill="#ffdab6"
        d="M12 17q0-11 12-11t12 11v4q5-2 1 5l-2 1q-3 7-11 7t-11-7l-2-1q-4-7 1-5z"
      />
      <path
        fill="#223751"
        d="M12 22C7 10 15 4 22 5c6-3 14 1 16 6l-3-1q4 5 1 12l-3-7q-8 3-16-2-1 5-3 5l-1 4z"
      />
      <g stroke="#223751" strokeWidth="1.5" fill="none">
        <rect x="14" y="19" width="9" height="7" rx="3" />
        <rect x="25" y="19" width="9" height="7" rx="3" />
        <path d="M23 21h2M12 20l2 1m20 0 2-1" />
      </g>
      <g fill="#223751">
        <circle cx="19" cy="22" r="1" />
        <circle cx="29" cy="22" r="1" />
      </g>
      <path
        d="M21 29q3 2 6 0"
        fill="none"
        stroke="#ad604b"
        strokeLinecap="round"
      />
      <path fill="#558ce2" d="m16 34 8 13-11-8zm16 0-8 13 11-8z" />
    </svg>
  );
}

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
  const display = user.display_name?.trim();
  const name =
    display && display !== user.user_id && !uuid.test(display)
      ? display
      : t.menu.profile;
  const showAssets =
    personal &&
    access?.assets === "visible" &&
    settingsRegistry.section("assets");
  const showSettings =
    personal ||
    (session.isAdmin && access !== null && access?.navigation !== "denied");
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
          <MenuPortrait />
          <span className="menu-identity">
            <strong>{name}</strong>
            {roles.length > 0 && (
              <span>{roles.map((role) => zh.roles[role]).join(" · ")}</span>
            )}
            <small>{user.tenant_id}</small>
          </span>
          {personal && <NavIcon name="chevron" strokeWidth={1.5} />}
        </Header>
        <div role="separator" />
        <button
          type="button"
          role="menuitem"
          className="menu-row"
          onClick={onDomain}
        >
          <NavIcon name="globe" strokeWidth={1.5} />
          <span>{t.menu.domain}</span>
          <small>{session.currentDomain?.name ?? t.allDomains}</small>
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
          <NavIcon name="menu-persona" strokeWidth={1.5} />
          <span>{t.menu.persona}</span>
          <small>{personaLabel}</small>
        </button>
        {(showAssets || showSettings) && <div role="separator" />}
        {showAssets && (
          <button
            role="menuitem"
            className="menu-row"
            onClick={() => go({ section: "assets" })}
          >
            <NavIcon name="database" strokeWidth={1.5} />
            我的数据与关注
          </button>
        )}
        {showSettings && (
          <button
            type="button"
            role="menuitem"
            className="menu-row"
            onClick={() =>
              go({ section: personal ? "preferences" : "navigation" })
            }
          >
            <NavIcon name="menu-gear" strokeWidth={1.5} />
            <span>{t.menu.settings}</span>
          </button>
        )}
        <div role="separator" />
        <button
          type="button"
          role="menuitem"
          className="menu-row"
          disabled={auth.logoutPending}
          onClick={() => void auth.logout()}
        >
          <NavIcon name="menu-exit" strokeWidth={1.5} />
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
