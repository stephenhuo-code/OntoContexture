// 用户卡片（FR-027）：头像、显示名、当前领域；右侧为个人空间按钮。点击头像与名称打开用户菜单（FR-028，US2 补全）
import { Tooltip } from "@contexture/ui";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { useSession } from "../auth/SessionProvider";
import { zh } from "../i18n/zh-CN";
import { NavIcon } from "./icons";
import { useShellSession } from "./ShellSessionProvider";

export function UserCard({ rail, inbox }: { rail: boolean; inbox: boolean }) {
  const { session } = useShellSession();
  const auth = useSession();
  const user = session.user;
  const name = user.display_name || user.user_id;
  const domain = session.currentDomain?.name ?? zh.shell.allDomains;
  const roles = user.roles.filter((role) => Object.hasOwn(zh.roles, role));
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (e: Event) => {
      if (
        e instanceof KeyboardEvent
          ? e.key === "Escape"
          : !ref.current?.contains(e.target as Node)
      )
        setOpen(false);
    };
    document.addEventListener("keydown", close);
    document.addEventListener("pointerdown", close);
    return () => {
      document.removeEventListener("keydown", close);
      document.removeEventListener("pointerdown", close);
    };
  }, [open]);
  const personal = (
    <Link
      to="/inbox"
      className="shell-item inbox-button"
      aria-label={zh.shell.inbox.label}
      aria-current={inbox ? "page" : undefined}
    >
      <NavIcon name="inbox" strokeWidth={1.5} />
    </Link>
  );
  return (
    <div className={rail ? "user-card is-rail" : "user-card"} ref={ref}>
      <button
        type="button"
        className="user-trigger"
        aria-label={zh.currentAccount(name, user.user_id)}
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
      >
        <span className="user-avatar" aria-hidden="true">
          {name.slice(0, 1)}
        </span>
        {!rail && (
          <span className="user-text">
            <span className="ellipsis user-name" title={name}>
              {name}
            </span>
            <span className="ellipsis user-domain" title={domain}>
              {domain}
            </span>
          </span>
        )}
      </button>
      {rail ? (
        <Tooltip content={zh.shell.inbox.label}>{personal}</Tooltip>
      ) : (
        personal
      )}
      {open && (
        <div role="menu" className="user-menu" aria-label={name}>
          <div className="user-menu-profile">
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
          </div>
          <button
            type="button"
            role="menuitem"
            disabled={auth.logoutPending}
            onClick={() => void auth.logout()}
          >
            {zh.shell.logout}
          </button>
          {auth.logoutError && <p role="alert">{zh.session.logoutFailure}</p>}
        </div>
      )}
    </div>
  );
}
