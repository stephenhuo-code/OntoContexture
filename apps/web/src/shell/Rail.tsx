// 主栏图标条（FR-003）：品牌标识、展开按钮、对话图标、一级导航图标、个人空间与头像
import { Tooltip } from "@contexture/ui";
import { Link } from "react-router";
import { zh } from "../i18n/zh-CN";
import { AgentSlot } from "./AgentSlot";
import { NavIcon } from "./icons";
import type { PrimaryProps } from "./MainPanel";
import { ModuleLink } from "./nav-items";
import { UserCard } from "./UserCard";

export function Rail({
  modules,
  current,
  inbox,
  expand,
}: PrimaryProps & { expand: () => void }) {
  return (
    <nav className="main-rail" aria-label={zh.shell.primaryCollapsed}>
      <Link to="/home" className="shell-brand" aria-label={zh.brand}>
        <span className="brand-mark">
          <NavIcon name="brand" strokeWidth={1.5} />
        </span>
      </Link>
      <Tooltip content={zh.shell.expandMain}>
        <button
          type="button"
          className="icon-button"
          aria-label={zh.shell.expandMain}
          onClick={expand}
        >
          <NavIcon name="panel-right" strokeWidth={1.5} />
        </button>
      </Tooltip>
      <div className="shell-scroll">
        <AgentSlot rail />
        <span className="rail-divider" aria-hidden="true" />
        <ul className="shell-list" aria-label={zh.shell.navList}>
          {modules.map((m) => (
            <ModuleLink key={m.id} module={m} current={m.id === current} rail />
          ))}
        </ul>
      </div>
      <UserCard rail inbox={inbox} />
    </nav>
  );
}
