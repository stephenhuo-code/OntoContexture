import { lazy, Suspense, useMemo } from "react";
import { PageState } from "@contexture/ui";
import "../features/agent/agent.css";
import {
  hostConfig,
  loadEmbed,
  WORKBENCH_BASE,
} from "../features/agent/omnigent-embed";

const Embedded = lazy(async () => {
  const embed = await loadEmbed();
  const config = hostConfig();
  embed.setOmnigentHostConfig(config);
  if (!embed.EMBED_MISSING) await import("@omnigent/embed/style");
  return {
    default: () => <embed.OmnigentApp {...config} basename={WORKBENCH_BASE} />,
  };
});

/**
 * Agent 工作台（FR-002、D1）：整页交给官方嵌入的 Omnigent 工作台（上游默认样式与英文界面），
 * 织境一级导航保留、二级栏收起；与页面助手共用同一服务端会话（FR-011）。
 */
export function WorkbenchPage() {
  const fallback = useMemo(
    () => <PageState kind="loading" title="正在加载 Agent 工作台" />,
    [],
  );
  return (
    <section className="agent-workbench" aria-label="Agent 工作台">
      <Suspense fallback={fallback}>
        <Embedded />
      </Suspense>
    </section>
  );
}
