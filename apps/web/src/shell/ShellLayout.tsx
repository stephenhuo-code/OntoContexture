import { SettingsHost } from "./settings/SettingsHost";
// 042 外壳布局（FR-001）：左侧侧栏 + 右侧内容区，无全局顶栏；页面标题与操作由各页面页头承载
import type { ReactNode } from "react";
import { Outlet } from "react-router";
import { AssetsCriteriaProvider } from "../features/assets/criteria";
import { NavNotice } from "./NavNotice";
import { PersonaPicker } from "./PersonaPicker";
import { Sidebar } from "./Sidebar";
import "./shell.css";

export function ShellLayout() {
  return (
    // 沿用 006：资产搜索条件在外壳内保留（离开探索再返回时不丢失），不写入地址
    <AssetsCriteriaProvider>
      <SettingsHost>
        <div className="app-shell">
          <Sidebar />
          <main className="shell-main">
            <NavNotice />
            <Outlet />
          </main>
          <PersonaPicker />
        </div>
      </SettingsHost>
    </AssetsCriteriaProvider>
  );
}

/** 页面自身的页头：可选的模块名 + 页面标题 + 右侧操作 */
export function PageHead({
  module,
  title,
  children,
}: {
  module?: string;
  title: string;
  children?: ReactNode;
}) {
  return (
    <header className="page-head">
      <div className="page-head-title">
        {module && <div className="page-head-module">{module}</div>}
        <h1>{title}</h1>
      </div>
      {children}
    </header>
  );
}
