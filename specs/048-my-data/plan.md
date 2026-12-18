# Implementation Plan: 我的数据与关注

**分支** `048-my-data` · **日期** 2026-12-18 · **状态** Phase 1 设计待审

**输入** [规格与 Q6](spec.md) `9ddf4db`、[源码对照](om-parity.md)、[分项原型](prototype/index.html#assets)、[公共基线](../phase2-prototypes/batch-1/review.md) `741ff97`。遵循项目宪法、平台架构及 ADR 0003、0009、0011、0012、0013。以规格文字验收。原型只作视觉、交互和状态对照。

## Summary

在 045 的独立 assets 面板提供“我的数据”和“关注”。BFF 以本人委托查询 OM，复用 006 类型和摘要、042 领域约束及 047 的团队判据。对本人和团队共同拥有的同一资产只计一次。列按父表定位，拥有统计及关注排除列。仅表允许本人关注和取消。完整统计、浏览窗口与写后核对独立处理，未获证实的结果不作肯定展示。

## Technical Context

- **语言与平台** 既有 Linux 容器 BFF，Python 3.12、FastAPI 0.143.3、Pydantic 2.14.1、httpx 0.28.1。Web 采用 TypeScript 5.9.3、React 18.3.1、React Query 5.101.2、Router 7.18.2、Vite 8.3.7。沿用 Web 桌面及窄屏支持范围。
- **存储与边界** 浏览器只访问 BFF v1，OM 为元数据及关系权威来源。既有会话与 042 默认领域沿用原存储。无业务取数、业务库、Agent 工具、后台作业、新服务或新增持久化。
- **规模与性能** 24 类，23 个非列统计目标。Web 每页 25 项、最多 400 页，BFF 每次验证最多 10,000 个有序键的前缀，测量末页开销。统计独立请求，筛选不重算。只拉取当前选择摘要，取消过期查询，禁止逐页抓全库和逐项串行获取摘要。记录分页、计数、授权耗时和写后收敛分布，与 006 同夹具比较，不虚设时延承诺。
- **测试** pytest 9.1.1、JSON Schema、Vitest 5.0.5、Playwright 1.64.1。隔离环境使用真实身份和 OM 依赖，原型数值不作断言。见 [验证指南](quickstart.md)。

### 复用组件与替换边界

版本依据平台架构 `4、uv.lock、pnpm-lock.yaml 和包清单。下表仅列涉及的既有组件。替换须另行评审。

|组件及版本|许可|所在服务与用途|替代方案|
|---|---|---|---|
|OpenMetadata 2.1.1-ctx.1|Apache-2.0 服务端|OM 元数据、授权、关注|必选底座，仅通过适配层跟进兼容版本|
|OpenSearch 3.4.0|Apache-2.0|OM 内部搜索|由 OM 支持的兼容搜索后端替换|
|Keycloak 26.8.0|Apache-2.0|身份与本人委托，联邦企业 OIDC|支持同等交换能力的 IdP|
|PostgreSQL 17.6|PostgreSQL License|既有 BFF 会话|兼容 PostgreSQL 服务|
|OTel Collector 0.163.1|Apache-2.0|遥测汇聚|兼容 OTLP 接收器|
|FastAPI 0.143.3、Pydantic 2.14.1、httpx 0.28.1|MIT、MIT、BSD-3-Clause|BFF 接口、校验、委托请求|Starlette、JSON Schema、aiohttp|
|React 18.3.1、React Query 5.101.2、Router 7.18.2、Vite 8.3.7|MIT|Web 视图、查询、导航、构建|既有组件适配层可迁移至其他前端栈|
|TypeScript 5.9.3、openapi-typescript 7.13.0、openapi-fetch 0.17.0|Apache-2.0、MIT、MIT|Web 与 ts-api 类型及请求|兼容 OpenAPI 生成器和原生 fetch|

## Constitution Check

设计前逐条核对范围，设计后按研究结论、模型、契约及验证指南再核。通过表示方案符合原则，运行证据仍按下文门禁收集。

|原则|Phase 0 前|Phase 1 后|
|---|---|---|
|I 测试驱动|通过，规格场景独立可验|通过，V1–V6 分层验证。先提交已观察失败的契约和行为测试，再最少实现、重构。缺陷先提交复现，保留历史，不 squash|
|II 服务与契约|通过，沿用 Web/BFF/OM|通过，新增 v1 路径及生成客户端。BFF 无状态，沿用健康检查、配置注入与隔离存储，仅公开接口|
|III 许可|通过，无新依赖|通过，沿用锁定清单，CI 生成 SBOM 并执行许可及漏洞扫描，不引入 CCL UI 或 AI SDK|
|IV 最小权限|通过，阶段一单租户，唯一元数据变更为本人表关注及取消，切域走 042|通过，从签名身份限定租户和主体，委托受众限定 OM，逐请求授权。禁止提权和代办。读写拒绝均审计|
|V 可观测|通过，沿用平台采集|通过，OTel 贯通请求及上游调用，结构化 JSON 与 trace_id 关联，按动作和结果统计耗时、错误、未知统计及同步中次数。无高基数身份标签或敏感载荷|
|VI 服务集成|通过，只读锁定源码|通过，不复用上游实现、无补丁、无直接访问索引或 OM 数据库|
|VII 模型复用|通过，沿用 OM 关系|通过，仅临时投影与一次性恢复，无新增实体或迁移|

## Project Structure

### Documentation (this feature)

`specs/048-my-data/` 下保留规格、对照、原型与清单。Phase 0 [research.md](research.md) 含 R1–R10。Phase 1 产出本计划、[data-model.md](data-model.md)、[contracts/my-data.yaml](contracts/my-data.yaml)、[contracts/integration.md](contracts/integration.md) 和 [quickstart.md](quickstart.md)。

### Source Code (repository root)

以下为实施期归属，本轮未修改。

- `contracts/openapi/bff.yaml` → `packages/ts-api/`。先评审六个操作和错误契约，再生成浏览器客户端。
- `services/bff/src/contexture_bff/` 下 api/my_data.py、app/my_data.py、adapters/om_my_data.py 分担入口、规则和 OM 映射。复用 045 settings_access、042 om_client、006 om_search 和 om_assets。公共适配改动须与 045、047 统一评审。
- `apps/web/src/features/my-data/` 负责面板和状态，仅导出 assets 适配器，由 045 在 App.tsx 统一注册与注销，沿用现有 UI、领域选择器及 WriteOutcomeNotice。无独立路由外壳。
- `services/bff/tests/{unit,contract,integration}/`，Web 同目录组件测试及 `tests/e2e/` 覆盖以下场景。

### 联审分工与验证顺序

045 先交付公共审计、外壳及混合领域策略，独占 Web 组合、047 可见性注入和公共 OM 条件写。048 与 047 提供领域用例，048 不修改外壳和 042 接口。开发可并行，主协调按 045→047→046→048→049 串行集成正式 OpenAPI、生成客户端和 main.py，各区只提供自身增量。合并后重生成并校验。失败测试提交先于实现，故事分组通过与全套通过分别留证。真实验证之前先证明审计覆盖。全部自动化完成后单独编写手动验收文档，再交负责人验收。

## 需求、原型与验收映射

所有 V 场景均以 #assets 为入口，在桌面及窄屏按分项原型核对，失败与空态也须对照。每个对外操作均测成功、校验、权限和上游异常。

|需求|原型及验证|层次与成功标准|
|---|---|---|
|FR-001、FR-002、FR-013|V1 入口、逐层返回、拒绝，V5 审计|契约、集成、E2E · SC-005|
|FR-003、FR-004、FR-005|V2 归属、领域与列，V4 分页|单元、集成、E2E · SC-001、SC-002、SC-006|
|FR-006|V2 纯标签，V4 统计卡片与重试|契约、集成、组件 · SC-002|
|FR-007、FR-008、FR-009|V3 搜索、类型、选中和摘要|单元、契约、组件、集成 · SC-003、SC-005|
|FR-010、FR-011|V5 表星标、取消、同步与核对，V3 只读|契约、集成、E2E · SC-003、SC-004、SC-006|
|FR-012|V3 空态及失败，V4 超限及部分统计|组件、契约、E2E · SC-001、SC-002、SC-005|
|FR-014|V6 面板切域重载与恢复|集成、E2E · SC-006|

## 验证门禁与风险

- **G1 授权与协作** 045、047 对接和合同评审先行。验证 OM 搜索、计数和实体查看对同一用户的可见性一致，禁止泄露名称、数量或超限信号。核实默认 Organization 与实际团队边界。任一越权阻断相关路径。
- **G2 类型与领域** V2、V3 须逐行记录 R7 证据。验证实际语言映射、索引开启、授权裁剪、父表定位、混合查询与计数的无域例外。无样本不能签通过。
- **G3 精确性** V4 按对接约定验证全局唯一性、稳定补键、前缀重核与中断、完整统计和窗口独立。若公开契约无法证明完整性，按项标不可核实并阻断相应验收。
- **G4 写后核对与恢复** V5、V6 实证真实委托、延迟、超时、只读核对和六组重载，禁止重复提交及跨身份恢复。每次重读本人直接关注集合。非拥有表取消后的受信核对证明尚无可靠依据，该写入及范围外核对默认禁用，G4 未通过。
- **G5 交付** 所有 CI 检查、真实集成及关键 E2E 通过，新增及修改代码行覆盖率 ≥80%，独立评审核对红绿提交顺序。实施期先记 test-evidence.md，全部自动化后在 acceptance.md 逐项记录证据、阻塞和偏差，负责人手工验收后方可完成。

本轮设计完成，G1–G5 的实现和运行证明尚未取得。发现能力差异须报主协调及负责人，确认后同步规格与原型。禁止直接增设服务、底座接口、数据库、扩大权限或模拟成功。

## Complexity Tracking

无宪法例外申请。分页、统计和写后核对分别依赖不同证据，均在现有服务边界内完成。
