import { Navigate, Route, Routes } from "react-router";
import { SessionProvider } from "./auth/SessionProvider";
import { SessionBoundary } from "./auth/SessionBoundary";
import { AppShell } from "./layout/AppShell";
import { uiExamplesEnabled } from "./layout/navigation";
import { HomePage } from "./pages/HomePage";
import { LoginFailurePage } from "./pages/LoginFailurePage";
import { ObjectsPage } from "./pages/ObjectsPage";
import { AssetsWorkspace } from "./features/assets/AssetsWorkspace";
import { AssetsCriteriaProvider } from "./features/assets/criteria";
import { AssistantProvider } from "./features/agent/AssistantContext";
import { LegacySourcesRedirect } from "./features/assets/LegacySourcesRedirect";
import { NotOpenPage } from "./pages/NotOpenPage";
import { NewChatPage } from "./pages/NewChatPage";
import { WorkbenchPage } from "./pages/WorkbenchPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { lazy, Suspense, useState } from "react";
import { PageState } from "@contexture/ui";
import { zh } from "./i18n/zh-CN";
const UiExamplesPage = uiExamplesEnabled
  ? lazy(() => import("./pages/UiExamplesPage"))
  : null;
function ProtectedShell() {
  // 非敏感的布局偏好在身份重新核验期间保留；刷新后此组件重新挂载。
  const [secondaryOpen, setSecondaryOpen] = useState(true);
  return (
    <SessionProvider>
      <SessionBoundary>
        {/* 007：资产页条件与页面助手状态放在外壳内，跨页面保留、随登录用户重建（FR-013、FR-015） */}
        <AssetsCriteriaProvider>
          <AssistantProvider>
            <AppShell
              secondaryOpen={secondaryOpen}
              toggleSecondary={() => setSecondaryOpen((open) => !open)}
            />
          </AssistantProvider>
        </AssetsCriteriaProvider>
      </SessionBoundary>
    </SessionProvider>
  );
}
export function App() {
  return (
    <Routes>
      <Route path="/auth/error" element={<LoginFailurePage />} />
      <Route element={<ProtectedShell />}>
        <Route index element={<Navigate to="/home" replace />} />
        <Route path="/home" element={<HomePage />} />
        <Route path="/assets/*" element={<AssetsWorkspace />} />
        <Route path="/sources/*" element={<LegacySourcesRedirect />} />
        {/* 007：Agent 工作台（官方嵌入）与新建对话（FR-001～FR-003） */}
        <Route
          path="/agents"
          element={<Navigate to="/agents/workbench" replace />}
        />
        <Route path="/agents/workbench/*" element={<WorkbenchPage />} />
        <Route path="/agents/new" element={<NewChatPage />} />
        <Route path="/approvals" element={<NotOpenPage />} />
        <Route path="/objects/:typeKey" element={<ObjectsPage />} />
        {UiExamplesPage && (
          <Route
            path="/__dev/ui"
            element={
              <Suspense
                fallback={
                  <PageState kind="loading" title={zh.examples.loadingTitle} />
                }
              >
                <UiExamplesPage />
              </Suspense>
            }
          />
        )}
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
