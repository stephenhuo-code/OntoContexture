# 契约：BFF → Omnigent 代理白名单与服务端拒绝清单

依据：research R1、R2、R6；`specs/004-web-shell/evidence/embed-boundaries.md`；Omnigent v0.18.0 路由（`omnigent/server/routes/**`）。

## 1. 入口与身份

- 浏览器入口：`/bff/v1/agent/omnigent/{path}`，覆盖 HTTP、SSE 与 WebSocket。`{path}` 对应 Omnigent 的 `/{path}`。
- 必须是织境已登录会话（Cookie）。HTTP 请求按 `require_web_context` 校验，WebSocket 在握手时另外校验 Origin，必须等于 `public_url`。
- BFF 删除请求中的这些头：`Authorization`、`Cookie`、`X-Forwarded-Email`、`X-Forwarded-User`、`X-Forwarded-Preferred-Username`、`X-Auth-Request-*`，以及 `OMNIGENT_AUTH_HEADER` 所配置的头。
- BFF 添加 `Authorization: Bearer <exchange(用户令牌, audience=contexture-omnigent)>`，同时注入 `traceparent`。
- 令牌不写进 URL，也不返回给浏览器。

## 2. 白名单（只有这些可以通过）

机器可读版本：`contracts/agent/omnigent-proxy-policy.yaml`（BFF 与中间件共用，T020）；真实路由表 `contracts/agent/omnigent-routes.json`（T021 由 v0.24.0 应用导出）。

| 方法 | 路径（Omnigent） | 用途 |
| --- | --- | --- |
| GET | `/v1/info`、`/v1/me`、`/v1/branding/logo/{variant}` | 工作台启动、品牌 |
| GET | `/v1/agents` | Agent 列表（只读；BFF 过滤响应，只保留已登记的默认 Agent，E6 实测上游 16 个内置 Agent 无法关闭） |
| GET、POST | `/v1/sessions` | 会话列表、创建（BFF 删除请求体中的 `host_id`、`workspace`、`bundle`，只允许 `agent_id`、`title`，并强制 `host_type=managed`、`sandbox_provider=kubernetes`，research R8） |
| GET、PATCH | `/v1/sessions/{id}` | 读取、改标题 / 归档（PATCH 只允许 `title`、`archived`、`labels`） |
| GET | `/v1/sessions/{id}/items` | 快照 |
| POST | `/v1/sessions/{id}/events` | `type ∈ {message, interrupt}`，其他类型拒绝 |
| GET | `/v1/sessions/{id}/stream` | SSE |
| PUT | `/v1/sessions/{id}/read-state` | 已读状态 |
| GET、POST / GET、PATCH / PUT / GET | `/v1/projects` / `/v1/projects/{id}` / `/v1/projects/order` / `/v1/sessions/projects` | 按项目组织会话（方法以 v0.24.0 真实路由为准，T021） |
| WS | `/v1/sessions/updates` | 侧栏实时更新 |

白名单之外的请求都返回 `403 {"code":"agent.capability_not_enabled"}`，并写一条结构化日志。BFF 转发前剥离浏览器请求中的 `Authorization`、`Cookie`、`X-Forwarded-*` 与 `X-Omnigent-Host-Token`（E3 实测：后者是托管主机的启动令牌头）。

## 3. 服务端拦截（Omnigent 启动模块的 ASGI 中间件，同样返回 403）

**v0.24.0 起改为允许清单**（2026-12-03，上游新增约 97 个接口，拒绝清单跟不上）：

- 用户请求只放行第 2 节列出的路径，以及 `GET /health`、`/api/version`、`/.well-known/omnigent.json`；
- 会话创建只允许这些字段：`agent_id`、`title`、`host_type`、`sandbox_provider`、`project_id`、`labels`；
- 事件只允许 `message`、`interrupt` 两种类型，且不得带 `tools`、`model_override`、`created_by`；
- 以下三类回调交给 Omnigent 自行校验：
  - runner 回调（`/v1/runners/*`、`/v1/sessions/{id}/hooks/*`）；
  - 带 `X-Omnigent-Host-Token` 的主机请求；
  - 带 runner 令牌的请求。

  生产实现应按 evidence/spike.md「v0.24.0 回归」第 3 条中 runner 实际使用的路径，收紧为允许清单。

下面是 v0.18.0 时的拒绝清单，保留作为测试用例来源：

- `/v1/sessions/{id}/resources/terminals*`（含 `…/attach` WebSocket）
- `/v1/sessions/{id}/resources/environments*`（shell、filesystem、search、changes）
- `/v1/sessions/{id}/resources/files*`、`/v1/sessions/{id}/resources/github*`
- `/v1/scheduled-tasks*`
- `/v1/hosts*`（含 `/v1/hosts/{id}/mcp-servers`）
- `/v1/sessions/{id}/permissions*`、`/v1/sessions/{id}/owner`、`/v1/sharing*`
- `PUT /v1/sessions/{id}/agent`、`/v1/sessions/{id}/agent/mcp-servers*`、`/v1/sessions/{id}/mcp`
- `/v1/sessions/{id}/fork`、`/v1/sessions/{id}/switch-agent`
- `/v1/sessions/{id}/canvas*`、`/v1/canvas*`（未交付能力）

**例外（必须放行，E3 / E4 实测）**：

- runner 回调：`/v1/runners*`、`/v1/sessions/{id}/hooks/*`；
- 托管主机回调：`/v1/hosts/{id}/tunnel`、`/v1/hosts/{id}/credentials/{provider}`，只在请求带 `X-Omnigent-Host-Token` 时放行，令牌由 Omnigent 校验（伪造返回 404）；
- 会话 MCP 代理 `POST /v1/sessions/{id}/mcp`：只放行 runner 令牌（`iss = contexture-omnigent-runner`，见第 6 节），用户令牌仍 403。工具调用的策略评估在 server，执行在 runner。

**会话创建请求体检查（E6 实测补充）**：中间件检查 `POST /v1/sessions` 的请求体，不符合以下要求时返回 403：

- `agent_id` 必须是已登记的默认 Agent（`genius`）；
- `host_type` 必须为 `managed`；
- 不得带 `host_id`、`workspace`、`workspaces`、`git`、`agent_bundle`、`initial_items`。

BFF 层同样裁剪，两层独立生效。

## 4. 配置

- `OMNIGENT_SHARING_MODE=off`、`OMNIGENT_PUBLIC_SHARING=0`、`OMNIGENT_DEFAULT_PUBLIC_SESSIONS=0`
- `OMNIGENT_LOCAL_SINGLE_USER` 不设置；`admins:` 为空
- `branding: {app_name: 织境 Agent, logo: …}`
- `OMNIGENT_BUILTIN_AGENT_DIRS` 指向默认 Agent 定义（`genius`）
- `OMNIGENT_SEEDED_AGENTS=""`（v0.24.0 官方配置）：上游打包的内置 Agent 不在 `GET /v1/agents` 中出现；它们仍被写入数据库，会话创建的请求体检查与 BFF 列表过滤继续生效
- 认证来源固定为织境启动模块（`OMNIGENT_AUTH_PROVIDER=contexture-keycloak`）：官方入口在未指定认证来源时会设置 `OMNIGENT_LOCAL_SINGLE_USER=1`，启动模块阻止这种情况
- 默认 Agent 定义的 `tool_groups` 全部设为 `false`（v0.24.0：browser、scheduled_tasks、comments、policies、agent_discovery、journal、projects、user_inbox、memory、gadgets 默认开启，files 默认关闭）
- runner 侧（`omnigent-creds`，E3 / E5 实测）：Agent 定义中 `${VAR}` 用到的变量与凭证提供器所需变量列入 `OMNIGENT_RUNNER_ENV_PASSTHROUGH`；`HARNESS_OPENAI_AGENTS_USE_RESPONSES=false`（网关只接受 Chat Completions）
- runner 的 ServiceAccount 设置 `imagePullSecrets`（kubernetes 提供方不支持配置拉取凭证）
- `tools.url`、`executor.model` 中的 `${VAR}` 不展开（E4 / E5 实测），非密值在部署时渲染进 Agent 定义

## 5. 契约测试

- 白名单与拒绝清单各自写成数据驱动的测试表，BFF 与中间件共用同一份清单：
  - BFF 单元测试：每条拒绝路径返回 403；
  - 集成测试：直接请求 Omnigent 时，每条拒绝路径返回 403；
  - 回调放行测试。
- 升级 Omnigent 版本时，用 `extensions/omnigent-plugins/scripts/dump_routes.py` 重新导出 `contracts/agent/omnigent-routes.json` 并评审差异（上游仓库根目录的 `openapi.json` 已过期，不含 WebSocket 等路由，不作依据）；新增路由默认按拒绝处理，评审后才加入白名单。契约测试断言策略中的每条路径都对应真实路由。

## 6. runner 令牌（E3 实测，`AuthProvider.mint_runner_token` 官方扩展点）

- 托管 runner 没有用户凭证，它的 HTTP 回调（取 Agent 定义、历史、MCP 代理）使用 server 签发的短期令牌。
- 签发：`KeycloakAuthProvider.mint_runner_token`，HS256，密钥只在 Omnigent server 的 Secret 中，`iss = aud = contexture-omnigent-runner`，`sub` 为会话所有者，有效期由 Omnigent 传入。
- 校验：`get_user_id` 先读取未验证的 `iss`，按 `iss` 选择校验方式：Keycloak 令牌只接受 RS256 与 JWKS，runner 令牌只接受 HS256 与上述密钥。不允许混用算法。
- 不实现时，runner 回调全部 401，会话无法运行。
