import { useState } from "react";
import { Route, Routes, useLocation, useParams } from "react-router";
import { SourcesWorkspace } from "../sources/SourcesWorkspace";
import { CatalogAssetDetailView } from "../sources/CatalogAssetDetailView";
import { AssetsRail } from "./AssetsRail";
import { AssetsRailPanel } from "./AssetsRailPanel";
import { SearchBar } from "./SearchBar";
import { TopBreadcrumb } from "./TopBreadcrumb";
import { ExploreView } from "./ExploreView";
import { GovernanceDetail } from "./GovernanceDetail";
import { NotFoundPage } from "../../pages/NotFoundPage";
import { AssetsCriteriaProvider } from "./criteria";
import "../sources/sources.css";
import "./assets.css";

const CATALOG_TYPES = new Set(["database", "databaseSchema", "table"]);

/**
 * 006 统一的「数据资产」页面（/assets，FR-001、FR-002）：
 * 探索视图为默认子视图；005 的数据源管理在 /assets/sources/*，库 / Schema / 表详情在 /assets/{类型}/{fqn}。
 * 搜索条件在本布局内跨子视图保留（FR-015），不写入地址。
 */
export function AssetsWorkspace() {
  const [drawer, setDrawer] = useState(false);
  const { pathname } = useLocation();
  // 042 FR-004：浏览树或类型列表只在探索与资产详情显示，连接（/assets/sources/*）不显示
  const explore = !/^\/assets\/sources(\/|$)/.test(pathname);
  return (
    <AssetsCriteriaProvider>
      {/* 042 FR-004：面包屑与搜索框在探索页自身页头（原 004/006 全局页头） */}
      <header className="page-head explore-header">
        <TopBreadcrumb />
        <SearchBar />
      </header>
      <div className="assets-body">
        {explore && <AssetsRailPanel />}
        <div className="sources-workspace page-body">
          {/* 窄屏（≤ 850px）下左侧栏隐藏，改由“目录”抽屉浏览（沿用 005/006） */}
          {explore && (
            <button
              type="button"
              className="ctx-button ctx-button--secondary tree-mobile"
              aria-expanded={drawer}
              onClick={() => setDrawer(!drawer)}
            >
              目录
            </button>
          )}
          {explore && drawer && (
            <div role="dialog" aria-label="资产目录" className="catalog-drawer">
              <AssetsRail onPick={() => setDrawer(false)} />
            </div>
          )}
          <Routes>
            <Route index element={<ExploreView />} />
            <Route path="sources/*" element={<SourcesWorkspace />} />
            <Route path=":entityType/:fqn" element={<AssetDetailRoute />} />
          </Routes>
        </div>
      </div>
    </AssetsCriteriaProvider>
  );
}

/** /assets/{类型}/{fqn}：库、Schema、表进入 005 的资产详情；业务术语、分类标签进入只读详情（FR-013）。 */
function AssetDetailRoute() {
  const { entityType = "" } = useParams();
  if (CATALOG_TYPES.has(entityType)) return <CatalogAssetDetailView />;
  if (entityType === "glossaryTerm" || entityType === "tag")
    return <GovernanceDetail key={entityType} kind={entityType} />;
  return <NotFoundPage />;
}
