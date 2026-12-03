// 007 T061：Omnigent 官方嵌入（OmnigentApp）。产物由 vite 插件解析：存在 vendor/omnigent-embed 时使用官方产物，
// 否则解析为 embedMissing（如实提示部署缺陷）。浏览器流量一律经 BFF 代理（FR-016），令牌不进入浏览器。
export const AGENT_PROXY = "/bff/v1/agent/omnigent";
export const WORKBENCH_BASE = "/agents/workbench";

export interface HostConfig {
  fetcher: (path: string, init?: RequestInit) => Promise<Response>;
  resolveWebSocketUrl: (path: string) => string;
  serverIdentity: string;
}

export function hostConfig(location: Location = window.location): HostConfig {
  const ws = location.protocol === "https:" ? "wss:" : "ws:";
  return {
    fetcher: (path, init) =>
      fetch(`${AGENT_PROXY}${path}`, { ...init, credentials: "same-origin" }),
    resolveWebSocketUrl: (path) =>
      `${ws}//${location.host}${AGENT_PROXY}${path}`,
    serverIdentity: `${location.origin}${AGENT_PROXY}`,
  };
}

export const loadEmbed = () => import("@omnigent/embed");
