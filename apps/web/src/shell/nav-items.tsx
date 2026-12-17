// 侧栏一级项：按会话中的侧栏定制显示（FR-042），含“更多”弹出层
import type { ShellNavigation } from "@contexture/ts-api";
import { Tooltip } from "@contexture/ui";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { zh } from "../i18n/zh-CN";
import { NavIcon } from "./icons";
import { moduleById, type ShellModule } from "./modules";

export type NavEntry =
  | { kind: "module"; module: ShellModule }
  | { kind: "more"; modules: ShellModule[] };

const known = (ids: string[]) =>
  ids.flatMap((id) => {
    const m = moduleById(id);
    return m ? [m] : [];
  });

export function navEntries(navigation: ShellNavigation): NavEntry[] {
  return navigation.items.flatMap((item): NavEntry[] => {
    if (item.type === "more") {
      const modules = known(item.children);
      return modules.length ? [{ kind: "more", modules }] : [];
    }
    const [module] = known([item.id]);
    return module ? [{ kind: "module", module }] : [];
  });
}

/** 侧栏中可达的模块（一级或“更多”内）：被隐藏的模块深链时无一级项选中 */
export function reachable(entries: NavEntry[]): Set<string> {
  return new Set(
    entries.flatMap((e) =>
      e.kind === "module" ? [e.module.id] : e.modules.map((m) => m.id),
    ),
  );
}

/** 点击一级模块时通知外壳按 FR-015 展开对应面板（2026-12-17 修订） */
export type Activate = (module: ShellModule) => void;

function ModuleLink({
  module,
  current,
  rail,
  onActivate,
}: {
  module: ShellModule;
  current: boolean;
  rail: boolean;
  onActivate?: Activate;
}) {
  const link = (
    <Link
      to={module.entry}
      onClick={() => onActivate?.(module)}
      className="shell-item"
      data-module={module.id}
      aria-current={current ? "page" : undefined}
      aria-label={rail ? module.label : undefined}
    >
      <NavIcon name={module.icon} strokeWidth={1.5} />
      {!rail && <span className="ellipsis">{module.label}</span>}
    </Link>
  );
  return (
    <li>{rail ? <Tooltip content={module.label}>{link}</Tooltip> : link}</li>
  );
}

function MoreButton({
  modules,
  current,
  rail,
  onActivate,
}: {
  modules: ShellModule[];
  current: string | null;
  rail: boolean;
  onActivate?: Activate;
}) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLLIElement>(null);
  const active = modules.some((m) => m.id === current);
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
  const button = (
    <button
      type="button"
      className="shell-item more-button"
      aria-haspopup="menu"
      aria-expanded={open}
      aria-current={active ? "page" : undefined}
      aria-label={rail ? zh.shell.more : undefined}
      onClick={() => setOpen(!open)}
    >
      <NavIcon name="more" strokeWidth={1.5} />
      {!rail && <span className="ellipsis">{zh.shell.more}</span>}
    </button>
  );
  return (
    <li ref={ref} className="more-entry">
      {rail ? <Tooltip content={zh.shell.more}>{button}</Tooltip> : button}
      {open && (
        <div role="menu" aria-label={zh.shell.more} className="more-menu">
          {modules.map((m) => (
            <Link
              key={m.id}
              role="menuitem"
              to={m.entry}
              className="shell-menu-item"
              data-module={m.id}
              aria-current={m.id === current ? "page" : undefined}
              onClick={() => {
                setOpen(false);
                onActivate?.(m);
              }}
            >
              <NavIcon name={m.icon} strokeWidth={1.5} />
              <span className="ellipsis">{m.label}</span>
            </Link>
          ))}
        </div>
      )}
    </li>
  );
}

export function NavList({
  entries,
  current,
  rail,
  loading,
  onActivate,
}: {
  entries: NavEntry[];
  current: string | null;
  rail: boolean;
  loading: boolean;
  onActivate?: Activate;
}) {
  if (loading)
    return (
      <div
        role="status"
        aria-label={zh.shell.navLoading}
        aria-busy="true"
        className="shell-list nav-loading"
      >
        {[0, 1, 2, 3].map((i) => (
          <span key={i} className="nav-skeleton" aria-hidden="true" />
        ))}
      </div>
    );
  return (
    <ul className="shell-list" aria-label={zh.shell.navList}>
      {entries.map((e) =>
        e.kind === "module" ? (
          <ModuleLink
            key={e.module.id}
            module={e.module}
            current={e.module.id === current}
            rail={rail}
            onActivate={onActivate}
          />
        ) : (
          <MoreButton
            key="more"
            modules={e.modules}
            current={current}
            rail={rail}
            onActivate={onActivate}
          />
        ),
      )}
    </ul>
  );
}
