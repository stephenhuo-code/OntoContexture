// T058：Agent 工作台整页挂载官方嵌入 OmnigentApp（FR-002、FR-016）；二级栏收起；流量只经 BFF 代理
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "../App";
import { hostConfig } from "../features/agent/omnigent-embed";
import { stubAssets } from "./assets-fixtures";

const embed = vi.hoisted(() => ({
  props: [] as Record<string, unknown>[],
  configs: [] as unknown[],
}));
vi.mock("@omnigent/embed", () => ({
  EMBED_MISSING: false,
  setOmnigentHostConfig: (c: unknown) => embed.configs.push(c),
  OmnigentApp: (props: Record<string, unknown>) => {
    embed.props.push(props);
    return <div data-testid="omnigent-app">{String(props.basename)}</div>;
  },
}));
vi.mock("@omnigent/embed/style", () => ({}));

afterEach(() => {
  vi.unstubAllGlobals();
  embed.props.length = 0;
  embed.configs.length = 0;
});

it("/agents 跳到工作台，挂载 OmnigentApp 并使用 BFF 代理的 fetcher 与 WebSocket 地址", async () => {
  stubAssets([]);
  render(
    <MemoryRouter initialEntries={["/agents"]}>
      <App />
    </MemoryRouter>,
  );
  expect(await screen.findByTestId("omnigent-app")).toHaveTextContent(
    "/agents/workbench",
  );
  const props = embed.props[0];
  expect(typeof props.fetcher).toBe("function");
  expect(
    (props.resolveWebSocketUrl as (p: string) => string)(
      "/v1/sessions/updates",
    ),
  ).toBe("ws://localhost:3000/bff/v1/agent/omnigent/v1/sessions/updates");
  expect(embed.configs).toHaveLength(1);
  expect(screen.getByRole("region", { name: "Agent 工作台" })).toBeVisible();
});

it("工作台深链保持路径（会话页由嵌入工作台渲染）", async () => {
  stubAssets([]);
  render(
    <MemoryRouter initialEntries={["/agents/workbench/c/conv_a1"]}>
      <App />
    </MemoryRouter>,
  );
  expect(await screen.findByTestId("omnigent-app")).toBeVisible();
});

it("fetcher 只访问同源 BFF 代理并携带 Cookie，不带令牌", async () => {
  const fetchMock = vi.fn(async () => new Response("{}"));
  vi.stubGlobal("fetch", fetchMock);
  const config = hostConfig({
    protocol: "https:",
    host: "ctx.example.com",
    origin: "https://ctx.example.com",
  } as Location);
  await config.fetcher("/v1/sessions", { method: "GET" });
  expect(fetchMock).toHaveBeenCalledWith("/bff/v1/agent/omnigent/v1/sessions", {
    method: "GET",
    credentials: "same-origin",
  });
  expect(config.resolveWebSocketUrl("/v1/x")).toBe(
    "wss://ctx.example.com/bff/v1/agent/omnigent/v1/x",
  );
});
