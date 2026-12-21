import { useCompact } from "./settings/compact";
// 042 侧栏（FR-001–FR-003、FR-015）：主栏（展开或图标条）+ 当前模块的二级栏（展开或图标条）
import { useLocation } from "react-router";
import { MainPanel } from "./MainPanel";
import { matchRoute } from "./modules";
import { navEntries, reachable } from "./nav-items";
import { Rail } from "./Rail";
import { useShellSession } from "./ShellSessionProvider";
import { SubPanel } from "./SubPanel";
import { SubRail } from "./SubRail";
import { useCollapse } from "./useCollapse";

export function Sidebar() {
  const { pathname } = useLocation();
  const { session, navLoading } = useShellSession();
  const match = matchRoute(pathname);
  const entries = navEntries(session.navigation);
  // 被定制隐藏的模块深链仍可打开，侧栏无一级项选中（FR-011 末段）
  const current =
    match.module && reachable(entries).has(match.module.id)
      ? match.module.id
      : null;
  const subModule = match.module?.subItems?.length ? match.module : null;
  const collapse = useCollapse(
    match.module?.id ?? null,
    !!subModule,
    useCompact(session.user),
  );
  const { layout } = collapse;
  const primary = {
    entries,
    current,
    inbox: match.inbox,
    loading: navLoading,
    onActivate: collapse.activate,
  };
  return (
    <div className="shell-sidebar">
      {layout.main === "expanded" ? (
        <MainPanel {...primary} collapse={collapse.collapseMain} />
      ) : (
        <Rail {...primary} />
      )}
      {subModule && layout.sub === "expanded" && (
        <SubPanel
          module={subModule}
          current={match.sub}
          collapse={collapse.collapseSub}
        />
      )}
      {subModule && layout.sub === "rail" && (
        <SubRail
          module={subModule}
          current={match.sub}
          expand={collapse.expandSub}
        />
      )}
    </div>
  );
}
