# Implementation Plan · 045 个人中心与设置

**分支** `045-personal-settings`　**日期** 2026-12-18　**输入** [已澄清规格](spec.md) · [产品依据](om-parity.md) · [联合决定](../phase2-prototypes/batch-1/review.md)

## Summary

复用 042 头像菜单、资格校验和会话服务，在原页面之上提供单一设置容器。045 交付本人资料（仅简介可写）、只读权限来源、紧凑偏好、独立导航入口和分区接入。统一的入口判断不授予具体操作权。保留 006 背景状态。跨区操作仍由所属特性负责。

设计依据为规格提交 16feafd、格式修订 d9588a1、联合基线 741ff97 和[本特性原型](prototype/index.html)。按规格验收，联合稿决定共同交互。只使用实际数据，原型代码、评审栏和示例不进产品。当前为方案评审稿，未开放任何写入。

## Technical Context

| 维度 | 选择 |
| --- | --- |
| 语言与运行 | Node 22、pnpm、TypeScript 5、React 18、Vite 8，Python 3.12、FastAPI、httpx，沿用锁文件 |
| 依赖与接口 | React Router、TanStack Query、现有 UI 与外壳。Web → 生成客户端 → BFF → 本人委托 OM REST。无业务取数、MCP 或 Agent 新入口 |
| 存储 | OM 现有 User、Persona、权限模型和 BFF 既有会话。浏览器仅持久化分用户布尔偏好，恢复意图限本标签页一次。无迁移 |
| 测试 | pytest、Vitest、Testing Library、OpenAPI 生成校验、真实依赖集成和浏览器 E2E |
| 平台与范围 | 现有容器化 Linux BFF 和桌面、窄屏 Web。单租户、每次一名已登录操作者，八个分区目标、一个资料插槽、四个新操作，五个故事 |
| 性能与约束 | 资料与偏好两击、权限三击内。按需挂载，未获权和未注册的业务请求为零。共享请求内身份解析，独立模块并行读取。采集耗时与请求数，避免按策略、成员逐项请求。无另定延迟承诺 |

开源服务复用[平台清单](../../docs/architecture/platform-architecture.md)，不新增依赖。客户 IdP 通过既有 Keycloak 联邦接入。替代项仅为架构评估。

| 服务与版本 | 许可 | 部署与职责 | 替代方案 |
| --- | --- | --- | --- |
| OpenMetadata 2.1.1 | 服务端 Apache 2.0 | openmetadata-server 本人元数据与授权。无 UI、采集 SDK 或 MCP 运行依赖 | DataHub，当前 OM 必选 |
| Keycloak 26.8.0 | Apache 2.0 | 独立 IdP，登录和委托 | Zitadel |
| PostgreSQL 17.6 / CloudNativePG 1.30.1 | PostgreSQL / Apache 2.0 | 各自独立库，BFF 只用自身会话存储 | 托管 PostgreSQL |
| OTel Collector 0.163.1 | Apache 2.0 | 网关收集日志、指标与追踪 | 替换导出器和后端 |

## Constitution Check

设计前按[宪法 2.4.0](../../.specify/memory/constitution.md)、ADR-0003、0009、0011、0012、0013 逐项检查。通过方案准入，实施及放行另有门禁。

| 原则 | Phase 0 前约束 | Phase 1 后核对 |
| --- | --- | --- |
| I 测试驱动 | 契约评审后先提交失败测试，缺陷先复现，红绿重构 | [验证指南](quickstart.md) 覆盖单元、契约、真实集成、E2E，变更行 ≥80% |
| II 边界 | 版本化兼容，禁止跨库 | [OpenAPI](contracts/settings.yaml) 仅增加 v1 设置操作，保留 042/006 路径。继续使用无状态 BFF、既有配置和健康检查 |
| III 许可 | 复用锁定服务，禁止引入 CCL UI 代码 | 上表列明版本及替代。CI 继续生成 SBOM、许可和漏洞扫描 |
| IV 权限审计 | 受信租户与本人，默认拒绝，单租户，禁止业务写回 | [授权协议](contracts/integration.md) 分开入口、目标与写权。仅本人 OM 元数据，禁止管理员代写和服务账号降级。引入业务写回或数据层授权须先修订阶段一例外 |
| V 可观测 | 使用既有 OTel 链路 | 每次读写及拒绝审计主体、租户、委托来源、Agent 不适用、授权依据、目标类型和标识、字段名、结果及 trace_id。结构化 JSON、链路和耗时、冲突、拒绝、部分失败指标经 Collector 输出。禁记凭据、简介、邮箱、标签值、策略正文和原始错误 |
| VI 上游隔离 | 仅公开接口，配置优先 | [调研](research.md) 只以源码核实行为，不依赖内部类或改上游，无补丁 |
| VII 数据复用 | 无重复目录、授权表或默认值库 | [模型](data-model.md) 复用实体与会话，状态按主体及代次隔离 |
| 流程与交付 | 原型确认后规格、澄清、计划 | 仅设计产物。保留现有镜像、Secret 注入、离线包及回滚路径。禁用未验证能力，不把设计审查当作验收 |

## Project Structure

### Documentation (this feature)

`specs/045-personal-settings/` 内的 plan.md 统筹范围，research.md 记录源码和取舍，data-model.md 定义状态，contracts/integration.md 定义宿主及内部适配，contracts/settings.yaml 定义浏览器投影，quickstart.md 规定验证。保留原规格、清单、原型及对照表。

### Source Code (repository root)

下列为后续落点。本轮不修改这些路径。

| 路径 | 责任 |
| --- | --- |
| contracts/openapi/bff.yaml、packages/ts-api | 合入经评审的路径、组件与错误复用，转换本地引用为主契约内部引用，生成并校验客户端，禁止手改生成物 |
| services/bff/src/contexture_bff/ | api/settings.py 挂载会话路由，app/settings_access.py 提供 require_personal 与 resolve_access，adapters/om_settings.py 投影资料、授权与写入。045 独占 adapters/om_client.py 的条件扩展 |
| apps/web/src/shell/ | ShellLayout 保持背景挂载，settings/index.ts 提供宿主、分区和插槽协议。UserMenu、PersonaPicker、PersonaNavEditor、DomainPicker、useCollapse 和现有会话提供器复用 |
| services/bff/tests、apps/web/src、tests/ | 路由与客户端契约、适配器测试、相邻组件测试、跨功能 E2E |

保留现有 Web + BFF 两端结构。服务端按会话校验和原同源保护接入，纯 Bearer 无会话拒绝。046–049 分别维护自己的业务路径与检查。045 在应用组合点独占各区注册与注销，不直接依赖其内部状态。042 ShellSession、领域应用请求分别兼容增加 loginInstance、expectedLoginInstance，按接入协议更新契约并回归旧客户端。042 PersonaRef 兼容增加可选 fixedName、disambiguate，保留 name 的展示语义，联审后随主契约生成。

## 需求、设计与验收映射

| 故事及条款 | 验证目标 | 指南 |
| --- | --- | --- |
| 1 · FR-001、FR-002、FR-003、FR-004、FR-005 | 入口、四种管理身份、外层与独立导航、背景、键盘、退出 | V1 · SC-001、SC-002、SC-007、SC-008 |
| 1 · FR-006、FR-007 | 深链、层级返回、焦点、失权与草稿隔离 | V2 · SC-001、SC-002、SC-009 |
| 2 · FR-008、FR-009、FR-010、FR-011 | 资料、邮箱、扩展插槽、仅简介条件写 | V3、V7 · SC-003、SC-009 |
| 3 · FR-012、FR-013 | 来源与统计、部分失败、撤权及迟到响应 | V4 · SC-004、SC-011 |
| 4 · FR-014、FR-015、FR-016、FR-017 | 当前、默认、系统回退、同名与重登 | V5 · SC-005、SC-011 |
| 1、4 · FR-018、FR-021 | 切域重载、标签、目录、资产例外 | V6 · SC-007、SC-010 |
| 5 · FR-019、FR-020 | 窄屏、临时展开与偏好隔离 | V6 · SC-006 |

## 放行条件与风险

1. 主协调确认 045–049 注册、权限、重名字段和契约合并归属后才能实施共享变更。保持 042 默认保存、导航及 006 原公开路径回归。本人 ViewAll、可编辑权、字段完整性及授权全集分页均须真实核实。
2. OM 2.1.1 仅从本人同一实体数值版本构造 `W/"<version>"`。新增 OM 条件写路径逐项通过 V7，既有 042 导航、选择和切域沿用既有授权并分别核实读回，单目标版本不证明系统默认跨记录保护，也不证明定义追加安全。未证实的操作禁写，不以读后覆盖或升权替代。
3. 跨登录恢复、邮箱来源、读取被净化的简介、审批延迟结果及各方完整联验若未通过，相关成功标准保持未通过。禁止以空结果冒充成功。故障回退可撤回分区注册并关闭新增写入口，保留原外壳，已提交的元数据不能靠回滚客户端撤销。
4. 方案评审后另行授权下一阶段。实现后执行全部自动化，交付 acceptance.md 如实登记限制及复验。合并须 PR、CI 全绿、独立评审记录与产品负责人手验通过，保留测试先行历史，禁止 squash。

## 联审后的实施依赖

1. 045 先提供 audit.py 的 audit_operation 和拒绝审计、OmClient 的受控条件写、目录及混合索引范围策略。公共失败测试先提交，最小实现通过后才允许其他特性复用或进入真实联验。047、048 贡献范围反例。045 注入 047 可见性，负责 App.tsx 的注册与注销和外壳变更。046–049 只导出分区适配器与逻辑，046 提供完整游标、判重、导航及管理需求和专项测试，045 在 om_shell.py、api/shell.py 及 Web 接入。成员改动由 046 触发 047 候选与详情失效重取。
2. 按[接入协议](contracts/integration.md)由主协调串行集成公共 OpenAPI、生成客户端和 main.py，顺序 045 → 047 → 046 → 048 → 049。各区只提供本区增量，开发按依赖并行。每次集成按合并版本重新生成校验。不能提前引用未合入模块。
3. profile 增加 personalDefault 独立结果，权限按每条策略路径投影允许和拒绝操作。导航保存须本人独立读回原始可编辑配置。切域恢复要求服务端登录实例连续性，缺失证据不恢复。均见[数据模型](data-model.md)和[验证指南](quickstart.md)。
4. 各故事仅核对本增量红绿与证据。真实分项验证、跨区补验与全套回归分别记录。完整自动化结束后单列编写验收文档，随后才交负责人手验。

## Complexity Tracking

设计前后均未引入宪法例外。无新增服务、数据库、底座接口或权限提升。
