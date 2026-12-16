// 二级面板（FR-017、FR-018、FR-021）：按声明顺序显示二级项；未开放项标“未开放”、次要色、可点击
import { Link } from "react-router";
import { zh } from "../i18n/zh-CN";
import { NavIcon } from "./icons";
import type { ShellModule, SubItem } from "./modules";

export interface SubProps {
  module: ShellModule;
  current: SubItem | null;
}

export function itemClass(item: SubItem) {
  return item.availability === "open" ? "shell-item" : "shell-item is-not-open";
}

export function SubPanel({
  module,
  current,
  collapse,
}: SubProps & { collapse: () => void }) {
  const label = zh.shell.collapseSub(module.label);
  return (
    <nav className="sub-panel" aria-label={zh.shell.subNav(module.label)}>
      <div className="sub-head">
        <span className="ellipsis">{module.label}</span>
        <button
          type="button"
          className="icon-button"
          aria-label={label}
          title={label}
          onClick={collapse}
        >
          <NavIcon name="panel-left" strokeWidth={1.5} />
        </button>
      </div>
      <ul className="shell-list shell-scroll">
        {module.subItems?.map((item) => (
          <li key={item.id}>
            <Link
              to={item.path}
              className={itemClass(item)}
              data-sub={item.id}
              aria-current={item.id === current?.id ? "page" : undefined}
            >
              <NavIcon name={item.icon} strokeWidth={1.5} />
              <span className="ellipsis">{item.label}</span>
              {item.availability === "not_open" && (
                <span className="not-open-tag">{zh.shell.notOpenTag}</span>
              )}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
