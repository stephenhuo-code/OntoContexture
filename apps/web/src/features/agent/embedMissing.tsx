import { PageState } from "@contexture/ui";

/**
 * 007：官方嵌入产物（apps/web/vendor/omnigent-embed，由 third_party/omnigent/build/build-embed.sh 构建）缺失时的替身。
 * 如实提示部署缺陷，不渲染任何仿冒的工作台内容。
 */
export const EMBED_MISSING = true;

export function setOmnigentHostConfig(_config: unknown): void {
  // 产物缺失时没有可配置的工作台
}

export function OmnigentApp(_props: Record<string, unknown>) {
  return (
    <PageState
      kind="error"
      title="工作台组件未随本版本构建"
      description="部署缺少 Omnigent 官方嵌入产物，请联系管理员重新构建 Web 镜像。"
    />
  );
}
