// 用户卡片（FR-027）：头像、显示名、当前领域；右侧为个人空间按钮。点击头像与名称打开用户菜单（FR-028、FR-029）
import { Tooltip } from "@contexture/ui";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { zh } from "../i18n/zh-CN";
import { DomainPicker } from "./DomainPicker";
import { badgeText } from "./inbox/badge";
import { useTaskCount } from "./inbox/useTaskCount";
import { PersonaNavEditor } from "./PersonaNavEditor";
import { NavIcon } from "./icons";
import { useShellSession } from "./ShellSessionProvider";
import { focusPersonaRow, UserMenu } from "./UserMenu";

export function UserCard({ rail, inbox }: { rail: boolean; inbox: boolean }) {
  const { session } = useShellSession();
  const user = session.user;
  const name = user.display_name || user.user_id;
  const domain = session.currentDomain?.name ?? zh.shell.allDomains;
  const tasks = useTaskCount();
  const [open, setOpen] = useState(false);
  const [submenu, setSubmenu] = useState(false);
  const [picker, setPicker] = useState(false);
  const [settings, setSettings] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const close = () => {
    setOpen(false);
    setSubmenu(false);
  };
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      if (submenu) {
        setSubmenu(false);
        focusPersonaRow(ref.current);
      } else {
        close();
        trigger.current?.focus();
      }
    };
    const onPointer = (e: Event) => {
      if (!ref.current?.contains(e.target as Node)) close();
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("pointerdown", onPointer);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("pointerdown", onPointer);
    };
  }, [open, submenu]);
  const personal = (
    <Link
      to={tasks > 0 ? "/inbox/tasks" : "/inbox"}
      className="shell-item inbox-button"
      aria-label={
        tasks > 0 ? zh.shell.inbox.withCount(tasks) : zh.shell.inbox.label
      }
      aria-current={inbox ? "page" : undefined}
    >
      <NavIcon name="inbox" strokeWidth={1.5} />
      {tasks > 0 && (
        <span
          className="task-badge"
          data-testid="task-badge"
          aria-hidden="true"
        >
          {badgeText(tasks)}
        </span>
      )}
    </Link>
  );
  return (
    <div className={rail ? "user-card is-rail" : "user-card"} ref={ref}>
      <button
        type="button"
        ref={trigger}
        className="user-trigger"
        aria-label={zh.currentAccount(name, user.user_id)}
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => (open ? close() : setOpen(true))}
      >
        <span className="user-avatar" aria-hidden="true">
          {name.slice(0, 1)}
        </span>
        {rail ? (
          <span className="visually-hidden">{domain}</span>
        ) : (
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
        <UserMenu
          submenu={submenu}
          setSubmenu={setSubmenu}
          onPicked={close}
          onDomain={() => {
            close();
            setPicker(true);
          }}
          onSettings={() => {
            close();
            setSettings(true);
          }}
        />
      )}
      {picker && <DomainPicker onClose={() => setPicker(false)} />}
      {settings && <PersonaNavEditor onClose={() => setSettings(false)} />}
    </div>
  );
}
