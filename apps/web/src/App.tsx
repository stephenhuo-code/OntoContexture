import { registerBatch, type Batch } from "./shell/settings/batch";
import { useEffect } from "react";
import { registerSettingsSection } from "./shell/settings";
import { ProfileSection } from "./shell/settings/ProfileSection";
import { PermissionsSection } from "./shell/settings/PermissionsSection";
import { PreferencesSection } from "./shell/settings/PreferencesSection";
import { PersonaNavEditor } from "./shell/PersonaNavEditor";
import { Navigate, Route, Routes } from "react-router";
import { SessionProvider } from "./auth/SessionProvider";
import { SessionBoundary } from "./auth/SessionBoundary";
import { ShellSessionProvider } from "./shell/ShellSessionProvider";
import { PageHead, ShellLayout } from "./shell/ShellLayout";
import { MODULE_ROOT_REDIRECTS, uiExamplesEnabled } from "./shell/modules";
import { HomePage } from "./pages/HomePage";
import { LoginFailurePage } from "./pages/LoginFailurePage";
import { ObjectsPage } from "./pages/ObjectsPage";
import { AssetsWorkspace } from "./features/assets/AssetsWorkspace";
import { LegacySourcesRedirect } from "./features/assets/LegacySourcesRedirect";
import { NotOpenPage } from "./pages/NotOpenPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { InboxPage } from "./shell/inbox/InboxPage";
import { lazy, Suspense } from "react";
import { PageState } from "@contexture/ui";
import { zh } from "./i18n/zh-CN";
const UiExamplesPage = uiExamplesEnabled
  ? lazy(() => import("./pages/UiExamplesPage"))
  : null;
// 构建期只识别已合入的四个特性入口。未安装的分区不注册，授权前不加载模块。
type Entry<K extends keyof Batch> = Awaited<ReturnType<NonNullable<Batch[K]>>>;
const batch: Batch = {
  personas: Object.values(
    import.meta.glob<Entry<"personas">>("./features/personas/index.ts"),
  )[0],
  members: Object.values(
    import.meta.glob<Entry<"members">>("./features/members/index.ts"),
  )[0],
  assets: Object.values(
    import.meta.glob<Entry<"assets">>("./features/my-data/section.ts"),
  )[0],
  properties: Object.values(
    import.meta.glob<Entry<"properties">>(
      "./features/custom-properties/index.ts",
    ),
  )[0],
};
function ProtectedShell() {
  useEffect(() => {
    const dispose = [
      registerSettingsSection("profile", ProfileSection),
      registerSettingsSection("permissions", PermissionsSection),
      registerSettingsSection("preferences", PreferencesSection),
      registerSettingsSection("navigation", PersonaNavEditor),
      registerBatch(batch),
    ];
    return () => dispose.reverse().forEach((remove) => remove());
  }, []);
  // 042：身份核验通过后读取一次外壳会话（FR-055），再显示侧栏与页面
  return (
    <SessionProvider>
      <SessionBoundary>
        <ShellSessionProvider>
          <ShellLayout />
        </ShellSessionProvider>
      </SessionBoundary>
    </SessionProvider>
  );
}
const agent = zh.shell.agent;
export function App() {
  return (
    <Routes>
      <Route path="/auth/error" element={<LoginFailurePage />} />
      <Route element={<ProtectedShell />}>
        <Route index element={<Navigate to="/home" replace />} />
        <Route path="/home" element={<HomePage />} />
        <Route path="/assets/*" element={<AssetsWorkspace />} />
        <Route path="/sources/*" element={<LegacySourcesRedirect />} />
        {Object.entries(MODULE_ROOT_REDIRECTS).map(([from, to]) => (
          <Route
            key={from}
            path={from}
            element={<Navigate to={to} replace />}
          />
        ))}
        {/* 治理与上下文中心各页首版均未开放；未声明的子路径为 404（NotOpenPage 内判断） */}
        <Route path="/governance/*" element={<NotOpenPage />} />
        <Route path="/context-center/*" element={<NotOpenPage />} />
        {["/inbox", "/inbox/tasks"].map((path) => (
          <Route key={path} path={path} element={<InboxPage />} />
        ))}
        <Route
          path="/approvals"
          element={<Navigate to="/inbox/tasks" replace />}
        />
        {["/agents", "/agents/new"].map((path) => (
          <Route
            key={path}
            path={path}
            element={<NotOpenPage title={agent.page} />}
          />
        ))}
        <Route
          path="/objects/:typeKey"
          element={
            <div className="page-body">
              <ObjectsPage />
            </div>
          }
        />
        {UiExamplesPage && (
          <Route
            path="/__dev/ui"
            element={
              <>
                <PageHead title={zh.examples.title} />
                <div className="page-body">
                  <Suspense
                    fallback={
                      <PageState
                        kind="loading"
                        title={zh.examples.loadingTitle}
                      />
                    }
                  >
                    <UiExamplesPage />
                  </Suspense>
                </div>
              </>
            }
          />
        )}
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
