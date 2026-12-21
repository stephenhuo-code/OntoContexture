# Implementation Plan: 成员与团队

**Branch** `047-members` | **Date** 2026-12-18 | **Spec** [规格](spec.md) · `e0207d8`

**Input** 以 `specs/047-members/spec.md` 为验收依据。保留[分项原型](prototype/index.html)、[源码对照](om-parity.md)及公共基线 `741ff97` 的[联合决定](../phase2-prototypes/batch-1/review.md)。方案已联审，任务已提交。本轮已获用户授权实施只读扩展，待复核。

## Summary

在 045 设置容器内交付只读目录、团队树、成员与组资产详情。047 向 046 提供候选和共用详情，向 045 提供分权判断和团队定位。Web 经 BFF 以本人身份访问 OM 已发布接口。目录不受领域影响，资产取组所有权、可见性与 042 FR-058 范围的交集。仅遍历完整可见路径，成员跨组按 ID 去重。无法核实的搜索结果单独呈现。具体取舍及源码证据见[研究 D1–D6](research.md)。

## Technical Context

- **Language/Version**　Python 3.12、TypeScript 5.9.3、Node.js ≥22、pnpm 11.20.0，沿用仓库锁文件。
- **Primary Dependencies**　现有 FastAPI BFF、py-core、生成的 ts-api、React、公共 UI 与 045 分区协议。只复用 OM 服务端公开读取能力。
- **Storage**　复用 BFF 会话，OM 持有实体和关系。请求内去重，无新库、迁移、持久缓存或镜像。
- **Testing**　pytest、JSON Schema、Vitest、Playwright，真实依赖集成与端到端分开验收。
- **Target Platform / Project Type**　现有 Linux 容器及桌面和窄屏浏览器，单租户 Web + BFF。无 Agent 接口、业务库取数或后台同步。
- **Performance Goals**　默认 20 行，单页上限 100。按需加载子树和摘要，同一请求复用已核权的对象与邻接页。记录首末页、无匹配、深层定位、多父汇总的 p50/p95、上游调用数、峰值内存及取消情况。按下文 G3 的单请求截止时间实测，超时不能截断后报成功。规格未定新时延指标。
- **Scale/Scope / Constraints**　四个故事、八个 GET。目录最坏扫描全部候选，路径数量可超过节点数，续页重放前缀增加开销。必须检验大于 10,000 条资产的完整性。不得把 048 的浏览窗口作为 047 截断依据。

## Constitution Check

### Phase 0 前置核查

按宪法 v2.4.0 和 ADR-0003、0012、0013 核对，以下条件允许开展设计。

| 原则 | 设计前判断 |
| --- | --- |
| I 测试驱动 | 通过。规格有独立验收和可量化标准，后续按契约、失败测试、最小实现、重构保留提交顺序 |
| II 服务与契约 | 通过。既有 BFF 足以承担适配，版本化增量契约，不直连其他服务数据库 |
| III 开源合规 | 通过。只用已锁定依赖，不引入 OM UI、AI SDK 或新交付依赖 |
| IV 授权审计 | 通过。委托本人，租户来自已验签身份，所有读取和拒绝均须审计，无写回 |
| V 可观测性 | 通过。沿用 OTel 与现有 Collector，不新建观测服务 |
| VI 上游隔离 | 通过。锁定 OM 2.1.1，配置及公开接口集成，无源码修改或补丁 |
| VII 数据复用 | 通过。使用既有实体和关系，新增内容限于返回投影 |
| 部署与流程 | 通过。沿用配置注入、健康检查及客户离线交付链，负责人已确认原型和澄清 |

### 开源服务与组件清单

依据 `deploy/components/*/component.yaml`、`uv.lock`、`pnpm-lock.yaml` 及包清单。替换项表示隔离边界，本期无替换动作。

| 组件和版本 | 许可 | 所在服务与用途 | 可替换方案 |
| --- | --- | --- | --- |
| OpenMetadata 2.1.1 / 2.1.1-ctx.1 | Apache-2.0 服务端 | OM 目录、关系、授权、搜索 API | 必选底座，适配器切换兼容上游版本 |
| OpenSearch 3.4.0 | Apache-2.0 | OM 后端索引 | OM 支持的兼容搜索后端 |
| Keycloak 26.8.0 | Apache-2.0 | 身份服务和委托 | 客户企业 OIDC 经既有身份代理接入 |
| PostgreSQL 17.6 | PostgreSQL License | 既有会话存储 | 兼容托管 PostgreSQL |
| OpenTelemetry Collector 0.163.1 / API 1.45.1 | Apache-2.0 | 平台采集 / BFF 埋点 | 兼容 OTLP 接收端和实现 |
| FastAPI 0.143.3 / Pydantic 2.14.1 | MIT | BFF 路由和投影 | ASGI 路由及 Schema 校验器 |
| HTTPX 0.28.1 | BSD-3-Clause | BFF 委托请求 | 兼容异步 HTTP 客户端 |
| React 18.3.1 / React Router 7.18.2 / TanStack React Query 5.101.2 | MIT | Web 视图、导航、请求管理 | 宿主适配器内替换视图与查询库 |
| TypeScript 5.9.3 / Vite 8.3.7 | Apache-2.0 / MIT | Web 类型与构建 | 兼容编译及打包工具 |
| openapi-typescript 7.13.0 / openapi-fetch 0.17.0 | MIT | ts-api 类型和请求 | 等价 OpenAPI 生成器与 fetch |
| pytest 9.1.1 / Vitest 5.0.5 / Playwright 1.64.1 | MIT / MIT / Apache-2.0 | BFF、Web、端到端测试 | 等价测试运行器及浏览器驱动 |

## Project Structure

### Documentation (this feature)

```text
specs/047-members/
├── spec.md
├── checklists/requirements.md
├── prototype/index.html
├── om-parity.md
├── plan.md
├── research.md
├── data-model.md
├── contracts/
│   ├── integration.md
│   └── members.yaml
└── quickstart.md
```

### Source Code (repository root)

以下为后续落点，本次不改这些目录。

```text
contracts/openapi/bff.yaml                 共享增量契约
packages/ts-api/src/bff.d.ts               生成类型
services/bff/src/contexture_bff/
├── api/members.py                         会话、校验、响应与审计
├── app/member_access.py                   分权判定，供 045 注入
├── app/members.py                         聚合、分页和授权投影
└── adapters/om_members.py                  OM 读取及 006 能力适配
services/bff/tests/{unit,contract,integration}/
apps/web/src/features/members/             分区、候选、详情及组件测试
apps/web/src/shell/settings/               045 持有的注册入口
tests/e2e/                                 跨入口验收
```

**Structure Decision**　047 持有分区及只读投影。045 持有公共会话、容器和共享客户端变更，046 持有关系编辑及 Persona 判重约定。048 与 047 联合复验所有权和混合领域条件。共享文件由主协调安排合入顺序，不复制容器或分叉 006、042 路由。

## 契约、授权与失败处理

1. 先评审[正式浏览器契约](../../contracts/openapi/bff.yaml)、[接入协议](contracts/integration.md)和[模型](data-model.md)。将八个 GET 合入 BFF v1 时复用 session 和 Error，调整外部引用相对位置。先写每个操作的失败契约测试，覆盖成功、非法参数、拒绝、过期和上游失败。生成客户端，校验存量调用兼容性。
2. BFF 先核 045 personal，再按 User、Team 分权和对象逐层复核。以本人委托读取，默认拒绝，不能依赖浏览器传入的角色、领域、路径或候选。仅团队可见时连摘要内个人引用也不返回。无跨请求授权缓存。返回 no-store，切身份清栈、取消及隔离旧响应。044 的建档同步和服务账号不参与。
3. 目录按 after 读取，过滤和去重后分页。团队按路径展开，成员按唯一获准组汇总。混合资产查询在索引过滤后再核对同一条 owner、类型、域和 ID。摘要通过当前组范围定位后单体读取。重放的前缀变化返回 409，未知搜索完整性返回 unverified，已知失败返回错误。拒绝或撤权清除受影响内容。
4. 读取、失败和拒绝按 `contracts/schemas/audit-event.json` 留痕，使用 read、authz_deny 及对应结果。记录 trace_id、已验证租户、人、调用客户端、令牌来源及标识、source_service、授权依据、规范化路由、获准对象类型与 UUID、返回行数。未认证请求走既有认证失败记录，不虚构身份。045 先测试、实现并交付读取、写入及拒绝公共审计，047 只复用读取及拒绝路径。现有 `audit.py:19–38` 构造写事件，`api/assets.py:37–66` 的日志也不足以证明读取审计，须先验证读事件及关联链路。
5. 结构化日志、追踪和请求耗时、错误、上游调用量、不可核实次数等指标经 OTel 汇集，按操作和结果聚合。访问日志、异常与 span 禁止保留原始 URL 查询、姓名、简介、凭证和响应体。审计身份与对象仅在受控审计记录中保留，指标不带实体标签。

### 联审整改的交付依赖

- G1 由主协调按 045 → 047 → 046 → 048 → 049 串行集成公共 OpenAPI、生成客户端和 BFF main.py，合并后按正式契约重生成。各分区只提供本区增量，开发可并行，最多三个特性，真实验证串行预约。047 只导出适配器、候选、详情、判定函数和本区路由。045 独占 Web 外壳、App.tsx 注册与注销及 047 可见性注入，负责 042 外壳、om_shell.py 和 api/shell.py 导航装配。046 持有 Persona 完整游标、重名逻辑、管理和导航专项测试，修改直接成员后主动使 047 详情失效并重取，见[接入协议](contracts/integration.md)。
- G1/G2 必须先验收 045 公共审计及 042 公共客户端规则增量。045 牵头条件写、目录无浏览域、混合查询的无域页面例外。047 和 048 提供反例，047 不使用条件写。禁止本地另拼过滤、豁免权限或改共享入口。公开能力、判重依据、公共策略或审计未证实时，关闭受影响能力并记录未验收。
- G3 按[模型](data-model.md)从受信请求期限和批准的 BFF 聚合上限中取有效最早截止点。无法确定有限预算时阻断相应聚合，禁止用单次网络超时替代。G4 以全部候选的可见集合判空，检查非零候选全部合法排除与证据缺失的区别。503 状态按[错误码](contracts/integration.md)呈现。

## FR / SC 映射

| 需求 | 故事与设计 | 复验 |
| --- | --- | --- |
| FR-001、FR-002、FR-003 | US1，045 容器、分权及返回栈 | SC-001，V1 |
| FR-004、FR-005 | US2、US3、US4，异源建档、中文搜索、全页游标 | SC-002、SC-004、SC-005，V2、V4、V5 |
| FR-006、FR-007、FR-008 | US2，共用成员详情、关系分列和 Q3 | SC-003，V3 |
| FR-009、FR-010、FR-016 | US3，多父树 Q5、成员并集、组默认值 | SC-003、SC-004，V3、V4 |
| FR-011、FR-012、FR-015 | US4 及全局只读，归属、列、领域与摘要 | SC-005，V5 |
| FR-013、FR-014、FR-018 | 全故事，局部失败、竞态、搜索真实性 | SC-006，V6 |
| FR-017 | US1、US3、US4，人数及引用保护 | SC-001、SC-004，V1、V4、V5 |

## 实施门禁

以下均为后续放行条件，验证步骤见[快速验证](quickstart.md)。

- **G1 协作与契约**　045 分权注入、公共客户端领域策略、047 候选与 046 判重、048 归属口径和八个操作通过联合评审。验证共享 OpenAPI 兼容、类型生成无漂移。
- **G2 身份安全**　真实委托验证个人资格、权限三态、对象与关系裁剪、撤权及读审计。未证实可见性前封闭对应读取。不能以管理员补读。
- **G3 树与分页**　验证父子及组关系、空中间页、稳定排序、路径失效、无环和前缀重放预算。不可完整遍历或成本超预算时记录差距，阻断受影响场景。
- **G4 资产**　验证实际 dataAsset 混合域过滤和页面例外、跨窗口 search_after、精确总数、分片与降级、摘要归属。不可核实可降级展示，不能据此宣称完整性通过。
- **G5 工程质量**　按红、绿、重构保留提交，缺陷先提交复现测试。单元、逐接口契约、真实集成、关键 E2E、审计及观测均通过，新增和修改行覆盖率 ≥80%。CI 生成 SBOM，执行许可、漏洞与离线交付检查。
- **G6 放行**　前期仅留脱敏测试证据。所有自动化验证完成后单列编写完整 acceptance.md，逐条附 SC 证据、能力差异和阻塞。独立评审、负责人手验通过后再合并，保留测试先行历史。失败时撤回分区注册和相关调用，回退对应 Web、BFF 版本，协调 045、046 同步移除入口，不涉及数据回滚。

## Constitution Check · Phase 1 后复核

I 已映射 18 条 FR 和 6 条 SC 到分层验证及 G5。II 七条只读契约与宿主边界具备评审输入。III 版本、许可和替换边界已列明。IV 本人核权、受限投影与审计缺口纳入 G2。V 指标、追踪及日志脱敏纳入 G5。VI 只依赖公开接口，能力差异由 G3、G4 阻断。VII 模型无持久化变更。部署和流程沿用现有链路与 G6。设计复核通过，尚未执行实现和环境验收。

## Complexity Tracking

无宪法例外申请。前缀重放和可见路径遍历的代价在 G3 实测，超出既有能力时返回评审。

## 2026-12-21 只读扩展与 Constitution Check

US1–4、FR-019–022、SC-007 以五图和用户确认字段为界。保留 e0207d8 的 HTML 基准和原 18 场景，追加双屏管理员、组织及详情断言，跨区另测。新增行为与旧标签布局的差异由负责人在原手验中一次裁决。

- I、II 先提交契约与失败测试，后实现及重生成客户端。listMemberUsers 增加可选 adminsOnly=true，在分页前按 OM isAdmin 过滤并隔离续页上下文。省略仍为全部。新增 GET /bff/v1/members/organization（getMemberOrganization）。旧响应仍有效。
- III、VI、VII 复用上文组件清单、OM User、Team 和组织根及其公开接口。仅新增可选响应投影，无新增服务、许可、补丁、存储或同步。字段映射按 data-model.md。
- IV、V 沿用本人会话、单租户、请求预算、审计和追踪。组织读取须核团队权及对象权限，关系逐项裁剪。禁止把联系方式写入遥测。未核实计数省略，失败不得回退示例。
- 设计复核无新增例外。离线仅验证契约与界面，真实权限、计数、覆盖率和跨区一致性仍按原门禁核验。

## 独立团队详情 · 53841cd 后续增量

按 FR-023–025、SC-008 复用设置壳导航与已有团队查询。组织页面保存筛选、已展开路径、翻页和焦点。详情按有序团队 ID 路径标识，面包屑只使用获准名称，点击祖先取对应前缀。成员详情和资产摘要关闭后恢复原团队页签，跨区来源沿用设置返回栈。UI 状态仅在当前身份的设置会话内有效。

**Constitution Check**　I、II 先提交失败浏览器和组件测试，再实现。无 API 变更。III、VI、VII 复用现有 Web、BFF、OM 与上文组件清单，无新增依赖、补丁、持久化模型或服务。IV、V 保留会话授权、逐路径核权、计数保护及现有审计，测试只使用离线夹具。初审无新增例外。保留原型与历史签字，重新采集本版双屏差异和交互，由负责人独立判定。
