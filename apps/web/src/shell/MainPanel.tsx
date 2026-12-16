// 主栏展开态（FR-002）：品牌区、对话位置、一级导航、用户卡片；导航列表独立滚动
import { Link } from "react-router";
import { zh } from "../i18n/zh-CN";
import { AgentSlot } from "./AgentSlot";
import { NavIcon } from "./icons";
import type { ShellModule } from "./modules";
import { ModuleLink } from "./nav-items";
import { UserCard } from "./UserCard";

export interface PrimaryProps {
  modules: ShellModule[];
  current: string | null;
  inbox: boolean;
}

export function BrandLink() {
  return (
    <Link to="/home" className="shell-brand" aria-label={zh.brand}>
      <span className="brand-mark">
        <NavIcon name="brand" strokeWidth={1.5} />
      </span>
      <span className="brand-name" aria-hidden="true">
        {zh.brand}
      </span>
    </Link>
  );
}

export function MainPanel({
  modules,
  current,
  inbox,
  collapse,
}: PrimaryProps & { collapse: () => void }) {
  return (
    <nav className="main-panel" aria-label={zh.shell.primary}>
      <div className="shell-brand-row">
        <BrandLink />
        <button
          type="button"
          className="icon-button"
          aria-label={zh.shell.collapseMain}
          title={zh.shell.collapseMain}
          onClick={collapse}
        >
          <NavIcon name="panel-left" strokeWidth={1.5} />
        </button>
      </div>
      <div className="shell-scroll">
        <AgentSlot rail={false} />
        <ul className="shell-list" aria-label={zh.shell.navList}>
          {modules.map((m) => (
            <ModuleLink
              key={m.id}
              module={m}
              current={m.id === current}
              rail={false}
            />
          ))}
        </ul>
      </div>
      <UserCard rail={false} inbox={inbox} />
    </nav>
  );
}
