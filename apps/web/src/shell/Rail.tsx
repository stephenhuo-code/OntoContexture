// 主栏图标条（FR-003，2026-12-17 修订）：品牌标识、对话图标、一级导航图标、个人空间与头像；没有展开按钮，点击一级模块按 FR-015 展开
import { Link } from "react-router";
import { zh } from "../i18n/zh-CN";
import { AgentSlot } from "./AgentSlot";
import { NavIcon } from "./icons";
import type { PrimaryProps } from "./MainPanel";
import { NavList } from "./nav-items";
import { UserCard } from "./UserCard";

export function Rail({
  entries,
  current,
  loading,
  inbox,
  onActivate,
}: PrimaryProps) {
  return (
    <nav className="main-rail" aria-label={zh.shell.primaryCollapsed}>
      {/* 与展开主栏同结构、同高度，一级图标位置不随展开收起变化（FR-007） */}
      <div className="shell-brand-row">
        <Link to="/home" className="shell-brand" aria-label={zh.brand}>
          <span className="brand-mark">
            <NavIcon name="brand" strokeWidth={1.5} />
          </span>
        </Link>
      </div>
      <div className="shell-scroll">
        <AgentSlot rail />
        <NavList
          entries={entries}
          current={current}
          rail
          loading={loading}
          onActivate={onActivate}
        />
      </div>
      <UserCard rail inbox={inbox} />
    </nav>
  );
}
