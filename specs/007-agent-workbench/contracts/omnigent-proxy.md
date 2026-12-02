# 契约：BFF → Omnigent 代理白名单与服务端拒绝清单

依据：research R1、R2、R6；`specs/004-web-shell/evidence/embed-boundaries.md`；Omnigent v0.18.0 路由（`omnigent/server/routes/**`）。

## 1. 入口与身份

- 浏览器入口：`/bff/v1/agent/omnigent/{path}`，覆盖 HTTP、SSE 与 WebSocket。`{path}` 对应 Omnigent 的 `/{path}`。
- 必须是织境已登录会话（Cookie）。HTTP 请求按 `require_web_context` 校验，WebSocket 在握手时另外校验 Origin，必须等于 `public_url`。
- BFF 删除请求中的这些头：`Authorization`、`Cookie`、`X-Forwarded-Email`、`X-Forwarded-User`、`X-Forwarded-Preferred-Username`、`X-Auth-Request-*`，以及 `OMNIGENT_AUTH_HEADER` 所配置的头。
- BFF 添加 `Authorization: Bearer <exchange(用户令牌, audience=contexture-omnigent)>`，同时注入 `traceparent`。
- 令牌不写进 URL，也不返回给浏览器。

## 2. 白名单（只有这些可以通过）

| 方法 | 路径（Omnigent） | 用途 |
| --- | --- | --- |
| GET | `/v1/info`、`/v1/me`、`/v1/branding/logo/{variant}` | 工作台启动、品牌 |
| GET | `/v1/agents` | Agent 列表（只读） |
| GET、POST | `/v1/sessions` | 会话列表、创建（BFF 删除请求体中的 `host_id`、`workspace`、`bundle`，只允许 `agent_id`、`title`，并强制 `host_type=managed`、`sandbox_provider=kubernetes`，research R8） |
| GET、PATCH | `/v1/sessions/{id}` | 读取、改标题 / 归档（PATCH 只允许 `title`、`archived`、`labels`） |
| GET | `/v1/sessions/{id}/items` | 快照 |
| POST | `/v1/sessions/{id}/events` | `type ∈ {message, interrupt}`，其他类型拒绝 |
| GET | `/v1/sessions/{id}/stream` | SSE |
| PUT | `/v1/sessions/{id}/read-state` | 已读状态 |
| GET、POST、PATCH | `/v1/projects`、`/v1/projects/{id}`、`/v1/projects/order`、`/v1/sessions/projects` | 按项目组织会话 |
| WS | `/v1/sessions/updates` | 侧栏实时更新 |

白名单之外的请求都返回 `403 {"code":"agent.capability_not_enabled"}`，并写一条结构化日志。

## 3. 服务端拒绝清单（Omnigent 启动模块的 ASGI 中间件，同样返回 403）

- `/v1/sessions/{id}/resources/terminals*`（含 `…/attach` WebSocket）
- `/v1/sessions/{id}/resources/environments*`（shell、filesystem、search、changes）
- `/v1/sessions/{id}/resources/files*`、`/v1/sessions/{id}/resources/github*`
- `/v1/scheduled-tasks*`
- `/v1/hosts*`（含 `/v1/hosts/{id}/mcp-servers`）
- `/v1/sessions/{id}/permissions*`、`/v1/sessions/{id}/owner`、`/v1/sharing*`
- `PUT /v1/sessions/{id}/agent`、`/v1/sessions/{id}/agent/mcp-servers*`、`/v1/sessions/{id}/mcp`
- `/v1/sessions/{id}/fork`、`/v1/sessions/{id}/switch-agent`
- `/v1/sessions/{id}/canvas*`、`/v1/canvas*`（未交付能力）

**例外（必须放行）**：runner 与主机的回调 `/v1/runners*`、`/v1/sessions/{id}/hooks/*`。这些只接受集群内 runner 的服务身份，并由 NetworkPolicy 限定来源。

## 4. 配置

- `OMNIGENT_SHARING_MODE=off`、`OMNIGENT_PUBLIC_SHARING=0`、`OMNIGENT_DEFAULT_PUBLIC_SESSIONS=0`
- `OMNIGENT_LOCAL_SINGLE_USER` 不设置；`admins:` 为空
- `branding: {app_name: 织境 Agent, logo: …}`

## 5. 契约测试

- 白名单与拒绝清单各自写成数据驱动的测试表，BFF 与中间件共用同一份清单：
  - BFF 单元测试：每条拒绝路径返回 403；
  - 集成测试：直接请求 Omnigent 时，每条拒绝路径返回 403；
  - 回调放行测试。
- 升级 Omnigent 版本时，必须比对 `openapi.json` 的路由差异；新增路由默认按拒绝处理，评审后才加入白名单。
