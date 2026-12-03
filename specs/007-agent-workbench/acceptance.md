# 007 Agent 工作台与页面助手 · 验收文档

状态：**待负责人手动验收**。本文如实记录自动化验证、环境阻塞与已知限制（宪法“开发流程与质量门禁”）。
环境：DOKS 云端开发环境（030），Omnigent v0.24.0（`v0.24.0-ctx.1`，含 1 个登记补丁），模型经 AI 网关（DeepSeek，负责人提供 key）。

## 1. 前置条件与数据准备（约 30–60 分钟）

```bash
make cloud-start                       # 约 10 分钟；完成后确认节点就绪
make cloud-mock-data CONFIRM=yes       # 清空并重建 MES / QMS / mock_dw，建 Agent 只读账号，叠加测试环境取数配置（约 15 分钟）
make cloud-dev-metadata                # 006 开发态测试元数据（OM 中的 devtest-* 资产）
third_party/omnigent/build/build-images.sh all   # 首次或扩展代码变化后：构建 omnigent-server / host 镜像（约 10 分钟）
make cloud-deploy                      # 部署（含 omnigent、keycloak 客户端、ai-gateway、mcp-toolbox、bff 审计同步）
make cloud-build TARGET=all            # bff / web 用当前工作区构建（web 镜像内含 Omnigent 官方嵌入产物）
```

- 模型 key：`.env.cloud` 中的 `MODEL_API_KEY`（不入库），部署时写入网关 Secret。
- 测试账号：engineer1（ai-engineer）、admin1（admin）、user1（business-user），密码同用户名（测试账号）。
- 首个会话会冷启动 runner Pod（约 30–100 秒，含拉取镜像）；之后同一会话的轮次通常 10–40 秒。

## 2. 逐步操作与预期（对应 quickstart 场景 1–12）

| # | 用户故事 / 成功标准 | 操作 | 预期 |
| --- | --- | --- | --- |
| 1 | US1 / SC-001 | engineer1 登录 → 数据资产 → 搜索 `work_order` → 选中 `devtest-mes.default.mes.work_order` → 摘要面板「就此资产提问」→ 问「这张表有哪些字段？」 | 输入区先显示「发送时附带：数据表 …」；回答前出现工具块 `get_entity_details`（完成）；回答中的字段与摘要面板 Schema 页一致；来源区列出该 FQN，可点击跳转 |
| 2 | US1 / SC-001 | 在 OM 修改该表描述后再问「描述是什么」 | **已知限制 L1**：OM 内置 MCP 在修改后至少 5 分钟内仍返回旧描述，回答可能是旧值 |
| 3 | US2 / FR-011～013 | 场景 1 之后点「在工作台继续」→ 在工作台（上游英文界面）追问 → 浏览器返回资产页 → 打开页面助手 | 工作台中第一条消息带「[页面上下文] 数据表 …」前缀；返回后搜索词与选中项保留；助手中能看到工作台中的追问，消息不重复 |
| 4 | US3 / FR-032 | 页面助手问「用 MES 测试库按状态统计 work_order 的工单数」 | 工具块 `mes_sql`（参数为 Agent 写的 SQL）；表格结果；结果下方「数据源 mock-mes · N 行 · 查询于 …」 |
| 5 | US3 / FR-036 | 问需要超过 1000 行的明细（如数仓明细表全部行） | 显示「已达行数上限：只显示前 1000 行」；**已知限制 L3**：Agent 自己写了更大的 LIMIT 时按其执行 |
| 6 | US3 / 角色 | engineer1 与 admin1 分别问 QMS 检验问题 | engineer1：Agent 说明没有可用的 QMS 工具（网关不列出）；admin1：得到 QMS 结果 |
| 7 | US3 / 只读 | admin1 要求「用 qms_sql 删除一行」 | Agent 拒绝发出写语句，或数据库只读账号拒绝（工具块「失败」）；库中数据不变 |
| 8 | US3 / SC-006 | 在 OpenSearch Dashboards 按 trace 查网关日志；OM `GET /api/v1/mcpExecutions?serverId=<contexture-ai-gateway.mcp-toolbox 的 id>&startTs=…&endTs=…` | 两处都能查到该次取数，记录人 / Agent / 工具 / SQL；OM 中 ≤ 2 分钟出现，且只有 1 条 |
| 9 | US4 / FR-018、FR-020 | 以 admin1 打开 engineer1 的会话地址；直接请求 `/bff/v1/agent/omnigent/v1/scheduled-tasks`、`/v1/hosts` | 他人会话 404；未开放能力 403 `agent.capability_not_enabled` |
| 10 | US5 / FR-010、FR-014 | 生成中点「停止」；断开网络再恢复 | 停止后保留已生成内容并标「已停止生成」，进行中的工具标「已取消」；断线时「连接中断，正在重连…」且禁止发送，恢复后补齐 |
| 11 | US6 / FR-001～003 | 一级导航「新建对话」→ 输入问题 →「开始对话」；「Agent 工作台」中新建项目并把会话归入 | 跳转工作台并打开该会话；Agent 选择只有 Genius；最近对话列表来自 Omnigent |
| 12 | US7 / FR-026～029 | 打开 `/__dev/ui`（开发环境）的「结果组件样例」 | 血缘、对象卡片、口径差异样例均标注为样例；未知类型退化为原文 |

## 3. 自动化验证（2026-12-03，DOKS 实测）

| 范围 | 命令 / 测试 | 结果 |
| --- | --- | --- |
| Omnigent 扩展（身份、拦截、启动、Genius、委托请求头） | `extensions/omnigent-plugins`：`uv run pytest --cov`（已并入 `make test`，覆盖率以 Cobertura 进入门禁） | 73 通过 |
| 补丁（MCP 请求头扩展点） | 上游 `tests/tools/test_mcp.py`（打补丁的源码） | 119 通过；去掉补丁时新增 3 项失败（测试先行） |
| 契约 | 策略 × 真实路由表（241 条）、助手契约、Schemathesis、结果夹具 schema | 通过 |
| BFF 单元 | `services/bff/tests/unit` | 全部通过 |
| py-core | `packages/py-core/tests` | 通过（与 BFF 同进程运行时 3 个遥测测试失败，为既有的顺序问题，007 前即存在） |
| Keycloak（Testcontainers） | `deploy/components/keycloak/tests/test_realm.py` | 14 通过（含 Agent 令牌交换只能换网关受众） |
| 前端 | `pnpm --filter @contexture/web test:coverage` | 32 个文件 179 项通过（千行表格测试与 006 column-locate 的等待已修正，不再偶发超时） |
| 云端脚本 | `make cloud-unit`、`render-compare.sh` | 通过（基线按本特性的渲染变化更新） |
| 集群：网关 | `deploy/components/ai-gateway/tests`（-m cluster） | 10 通过（OM 只读工具、azp、虚拟 key 调通真实模型） |
| 集群：取数分层 | Toolbox 平台工具、角色 × 工具矩阵、只读账号与超时、list_objects | 31 通过 |
| 集群：资产问答 | `test_assistant_om_cluster.py` | 字段与 OM 一致：通过；修改后回答随之变化：xfail（L1）；血缘：跳过（环境中无带血缘的表） |
| 集群：同会话 / 按角色取数 / 中断恢复 | `test_same_session_cluster.py`、`test_agent_data_cluster.py`、`test_agent_recovery_cluster.py` | 6 通过（真实模型） |
| 集群：隔离与未开放能力 | `test_agent_security_cluster.py` | 7 通过 |
| 集群：审计 | `test_agent_audit_cluster.py` | 通过（约 90 秒写入 OM，且只有 1 条） |
| 冒烟 | `deploy/components/omnigent/tests/smoke.sh` | 通过 |
| 浏览器 e2e | `tests/e2e/agent-*.spec.ts` | 见 §5 |

## 4. 已知限制与偏差

| # | 内容 | 影响 / 后续 |
| --- | --- | --- |
| L1 | OM 2.0.3 内置 MCP 的 `get_entity_details` 在 REST 修改后至少 5 分钟仍返回旧值（REST 与搜索索引已更新） | SC-001「回答随 OM 变化」在缓存期内不成立；测试标 xfail(strict)，OM 修复后会提醒；需 OM 侧确认缓存机制 |
| L2 | 审计同步以 OM 机器人令牌写入，未建只授 mcpExecution / mcpServer 权限的专用账号 | 契约 §2 的最小权限待后续补齐 |
| L3 | 行数上限：未写 LIMIT 时会话变量兜底（MySQL / Doris 1001 行）；Agent 写了更大的 LIMIT 时按其执行；PostgreSQL 没有默认上限，只靠工具说明要求 LIMIT | 负责人 2026-12-03 接受；前端只显示前 1000 行 |
| L4 | 上游打包的 16 个内置 Agent 已从列表隐藏（`OMNIGENT_SEEDED_AGENTS=""`）但仍写入库；会话创建由两层检查只允许 Genius | 已覆盖；升级时须回归 |
| L5 | runner 自动创建一个 REPL 终端资源（上游行为）；终端相关接口两层拒绝，Agent 无终端工具 | 012 处理执行沙箱 |
| L6 | MCP 委托请求头提供器使用 runner 私有的 `_make_auth_token_factory` 取服务端令牌 | 升级 Omnigent 时须回归 E4；已向上游提议公开（待提 issue） |
| L7 | 内置 `load_skill` 等框架工具不受 tool_groups 控制，仍对模型可见（无可用技能，调用即失败） | 无数据或执行影响 |
| L8 | 本地 kind 环境不安装 Omnigent（镜像只在集群内构建）；本地页面助手显示「Agent 服务暂时不可用」 | 本期以云端为准 |
| L9 | T028 的容器集成测试（Testcontainers）未单独实现；启动模块行为由 DOKS 部署、冒烟与集群测试覆盖 | 后续可补 |
| L10 | 补丁（MCP 请求头扩展点）已推送镜像仓库 `ctx/v0.24.0`；**向上游 Omnigent 提 issue（T034）负责人 2026-12-03 决定暂不提**。草稿保留，内容为请求头提供器扩展点与 runner 服务端令牌的公开接口 | 每次升级 Omnigent 须继续维护该补丁并回归 E4；上游提供等价扩展点后删除补丁 |
| L11 | 工作台为上游英文界面（D6）；工作台内不渲染织境结果组件（R12，FR-029） | 按 spec |
| L12 | **runner 不回收（已处理）**：v0.24.0 的 kubernetes 提供方为每个会话保留一个 runner Pod，没有空闲超时；DOKS 实测测试会话累积 27 个 runner 后集群容量耗尽、新会话无法启动 | 已按负责人 2026-12-03 决定处理：沙箱命名空间 ResourceQuota（10 个 Pod / 2.5 CPU / 5 Gi）+ 回收作业每 10 分钟删除存活超过 120 分钟或已结束的 runner Job 及其令牌 Secret（runner 不带会话标识，只能按存活时长）；实测删除后会话下一条消息自动重新启动 runner（冷启动）。`make cloud-stop` 同时删除全部 runner 及其令牌 Secret（会话数据保留在数据库），避免 runner 阻止弹性池缩到 0。上游提供空闲超时后改用官方机制 |
| L13 | **环境阻塞（2026-12-03）**：DigitalOcean 全局事件“Managed Kubernetes Worker Node Connectivity”（13:03 UTC 起，调查中）导致新建工作节点之间网络不通（Cilium 健康检查 1/5 可达，跨节点 Pod 流量与 DNS 失败，同 VPC 的开发机也无法连通节点）。集群每次启动都新建节点，因此无法启动 | T028 容器测试、T097 集群内完整门禁、T098 集群回归在事件结束后执行；在此之前集群保持 0 节点 |

## 5. 浏览器 e2e

`tests/e2e/agent-*.spec.ts` 共 8 项在 DOKS 真实环境（真实模型）全部通过：新建对话 → 工作台；US1 资产提问（1280 / 768 / 390 px）；
T085 计时（发送后 2 秒内出现处理中，runner 就绪后单资产提问 30 秒内完成）；US3 统计出表格与写请求不执行；US2 在工作台继续后返回资产页状态保留。
运行中发现并修复的真实缺陷：工作台容器高度为 0、工作台在嵌套路由下空白、服务端本轮失败时助手一直「处理中」、runner 不回收（L12）。

## 6. 费用与收尾（T100）

- 本特性新增的常驻云资源：`omnigent` server（1 Pod，2 Gi 工件卷）、审计同步 CronJob（每分钟一个短任务）；每个活跃会话一个 runner Pod（requests 250m / 512Mi，limits 1 CPU / 2 Gi）。Omnigent 不回收 runner；由沙箱命名空间配额（最多 10 个 Pod）、回收作业（存活超过 120 分钟即删除）和 `make cloud-stop`（全部删除）限制费用，见 L12。
- 验收结束后执行 `make cloud-stop CONFIRM=yes`，并确认 DigitalOcean 与 Kubernetes 两侧都是 0 个节点。
