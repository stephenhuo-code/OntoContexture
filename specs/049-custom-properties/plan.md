# Implementation Plan: 自定义属性定义与本人属性值

**Branch** `049-custom-properties` · **Date** 2026-12-18 · **Spec** [已澄清规格](spec.md) · **Input** specs/049-custom-properties/spec.md，提交 `14c66fc`

**状态** 方案提交 0d8680b、任务提交 89c9cc6 后的联审修订稿，待复核，尚未实施。公共决策以 741ff97 为准，当前分支不合入公共分支。两份联合稿与该基线相同。[统一设计](../phase2-prototypes/batch-1/review.html#properties)、[本分区细化](prototype/index.html#properties)、[负责人记录](../phase2-prototypes/batch-1/review.md) 和 [源码对照](om-parity.md) 随规格提交。新增定义存在实现阻断项，见 G2。

## Summary

049 仅导出自定义属性分区及本人资料插槽适配器，045 在外壳统一注册及注销。分别处理用户、表、术语的文本与整数定义，以及本人单项扩展值。033 自行读取 OM 既有表单，049 仅提供术语和术语库定义，050 暂缓。只改已有定义的显示名与描述，其他类型只读，禁止删除定义、编辑他人资料、增加表或术语值编辑页面。

浏览器只访问 /bff/v1/custom-properties 下的六项操作。BFF 通过当前会话核权并以本人身份使用公开 OM 接口。复用 045 的 EntityTag 条件写、042 的 WriteOutcome 与错误提示。缺乏安全写能力时只保留获权读取，未满足的验收项须显式登记。

## Technical Context

| 项目 | 方案 |
| --- | --- |
| 语言与版本 | Python 3.12、TypeScript 5.9.3、Node 22、pnpm 11.20.0。版本依仓库 pyproject.toml、uv.lock、pnpm-lock.yaml 和包清单 |
| 主要依赖 | BFF FastAPI 0.143.3、Pydantic 2.14.1、HTTPX 0.28.1。Web React 18.3.1、Vite 8.3.7、TanStack Query 5.101.2、现有 UI 及 ts-api |
| 存储 | OM Type、User.extension。复用现有会话，无 049 数据库、缓存服务、迁移或后台同步 |
| 测试 | pytest、契约与 JSON Schema、Vitest 与 Testing Library、真实 OM 与身份服务集成、Playwright 浏览器端到端 |
| 平台与形态 | 现有 Linux BFF 与浏览器 Web。桌面及窄屏复用公共弹窗，不新增部署单元或对外端口 |
| 性能目标 | 未授权时受限正文请求 0 次。每次只加载所选类别，搜索与清除不触发上游查询。值区一次读取完整可见投影，无逐行取值，重复提交有效写入最多一次。记录上游耗时、页数及读回耗时，未设新时延承诺 |
| 约束与规模 | 三个管理类别，两种可写类型，一个本人值区，两个创建只读目标。按现有 Type 完整属性数组处理，field 类型列表游标遍历。失败不把局部集合当完整。禁止给属性数量套用资产搜索窗口限制 |

### 开源服务清单

复用 docs/architecture/platform-architecture.md §4 与 deploy/components 下的锁定清单，不改变部署。未新增服务或第三方依赖。

| 组件 | 版本与许可 | 用途及位置 | 替代评估 |
| --- | --- | --- | --- |
| OpenMetadata | 服务端 2.1.1 Apache-2.0，锁定源码 69b4f421 | 独立 openmetadata-server，BFF 经公开 REST 读写元数据 | DataHub 不满足既定底座边界，保留 OM。UI 与采集源码仅作参考，不引入 CCL 代码 |
| Keycloak | 26.8.0 Apache-2.0，外部版本按平台清单 | 现有身份服务，BFF 会话及委托 | Zitadel 等需另行身份迁移，本期不替换 |
| OpenTelemetry Collector | 0.163.1 Apache-2.0 | 平台独立采集器，接收 BFF 日志、指标和追踪 | 同协议采集器可替换，禁止直接绑定后端 |

## Constitution Check

### 设计前门禁

| 宪法 | 结论和设计限制 |
| --- | --- |
| I 测试先行 | 通过规划准入。先提交失败契约测试及对应单元、集成、关键 E2E，再实现再重构。修复同样先红。新增修改行覆盖率至少 80% |
| II 服务及契约 | 通过。契约先行，仅现有 Web → BFF → OM 公开 API。兼容原路径，不跨库、不增服务 |
| III 许可与依赖 | 通过。复用锁定组件，禁止复制原型或 OM UI 代码。沿用 SBOM、许可证及漏洞扫描 |
| IV 权限与审计 | 通过设计准入。以本人委托、按操作及字段核权，缺失拒绝。业务库只读边界不变，不涉及 Agent 取数。真实授权待 G1 |
| V 可观测性 | 通过。共用 OTel，调用链携带 trace_id、tenant_id，结构化记录动作、主体、委托来源、授权依据、对象、字段标识与结果，agent_id 按受信上下文记录。禁记原值、姓名、凭证、请求正文和版本令牌 |
| VI 官方接口 | 通过。只调用已发布能力，无新增 OM 接口、扩展、补丁或直连存储。能力缺口通过禁写和验收记录处理 |
| VII 数据模型 | 通过。仅已有实体的投影及临时草稿，按会话和主体隔离。无额外事实来源 |
| 开发流程与部署 | 通过。原型与澄清已登记，首轮范围截止 BFF。遵从既有部署与交付限制，联调只在授权窗口进行 |

## Project Structure

### Documentation (this feature)

- [research.md](research.md) 记录 Phase 0 选择、源码证据及替代评估。
- [data-model.md](data-model.md) 描述身份、定义、值和状态。
- [contracts/custom-properties.yaml](contracts/custom-properties.yaml) 定义 6 个浏览器操作。
- [contracts/integration.md](contracts/integration.md) 规定容器协议、读写映射与失败处理。
- [quickstart.md](quickstart.md) 列出离线检查、实施后验证与手动验收路径。

### Source Code (repository root)

下列为实施期落点，本轮不修改。

| 所属 | 目录及责任 |
| --- | --- |
| 049 Web | apps/web/src/features/custom-properties/ 分区、值插槽、受控表单、只读投影与适配器导出。apps/web/src/__tests__/ 验证权限、交互与状态隔离 |
| 049 BFF | services/bff/src/contexture_bff/api/custom_properties.py 白名单路由，app/custom_properties.py 处理授权、校验、冲突及读回，adapters/om_custom_properties.py 固定 OM 路径与最小补丁。只提供本区路由增量，由主协调合入组合处 |
| 公共维护 | 045 负责 apps/web/src/shell/settings/、app/settings_access.py 和 adapters/om_client.py 的公共入口与受控条件写。049 按协议接入。047 只读成员详情无 049 写入 |
| 契约与测试 | contracts/openapi/bff.yaml 由协调顺序合入，packages/ts-api 生成。services/bff/tests/{unit,contract,integration}/ 和 tests/e2e/ 覆盖边界与真实依赖 |

**结构决定** 使用现有 Web 功能目录与 BFF 分层。跨区对象只认类型与 OM UUID，属性定位用所属类型与固定键。已核对 045、047 各自 contracts/integration.md，见接入文档。无需修改 042/006 公开路径，不依赖 050。

## Phase 0 研究与决策

- [研究 §1–2](research.md) 区分 Type 入口、类别读取、操作和实例权限。公开新增 PUT 有覆盖风险，校正早期对照表对重名拒绝的概括。
- [研究 §3–4](research.md) 识别 GET 与 PATCH 投影差异，复用 045 按本人同实体数值版本生成的 `W/"<version>"`。扩展值以精确文本跨浏览器边界，分开处理零、空值、超范围和未知值。
- [研究 §5](research.md) 确认 033 契约与 045 及 047 边界。产品问题已澄清，依赖能力待逐项举证，未将待实测事项写成已支持。

## Phase 1 设计与验收映射

| 条款 | 故事与设计 | 验证 |
| --- | --- | --- |
| FR-001、FR-002 | US1/2，045 注册、资格、直达、退出及失权清理 | SC-002，入口与权限矩阵 |
| FR-003、FR-004 | US1，仅三类定义、搜索、本类别权限、追加保护 | SC-001、SC-002、SC-007，六组合和授权拆分 |
| FR-005、FR-006 | US1，名称白名单、同类忽略大小写、显示名回退、描述必填、只改两项 | SC-001、SC-004、SC-007，重名、冲突和拒绝删除 |
| FR-007、FR-008 | US2，字段优先、本人单项、文本 Q7、零与清空 | SC-002、SC-003、SC-006、SC-008，读回及邻项隔离 |
| FR-009、FR-010 | US1/2，取消、重试、冲突、未知写结果、部分失败 | SC-002、SC-004、SC-007，失败保留草稿和显示真实结果 |
| FR-011、FR-012 | US3，049 两目标四状态，033 读取与校验 OM 既有表单 | SC-005，独立八组，联合回归另记 |
| FR-013 | US1/2，非支持类型只读、不可表达提示及失权隐藏 | SC-006，绕过控件也被拒绝 |
| FR-014 | US1/2，版本保护下仅修改目标，冲突重读 | SC-007，七组双窗口及实际并行请求 |
| FR-015 | US2，无损十进制、超限和精度保护 | SC-008，九组输入与已存超限值 |

### 交付顺序与责任

- 045 独占外壳及 App.tsx 组合、047 可见性注入、公共审计、目录领域规则与条件写。049 不改 main.tsx、App.tsx、042 导航或公共客户端。契约先行，主协调按 045 → 047 → 046 → 048 → 049 串行集成 contracts/openapi/bff.yaml、生成客户端及 BFF main.py，合并后重新生成。各区可并行开发，真实验证串行预约。
- 首次真实调用前，先提交本区审计失败测试，再接入 045 公共能力并验证读取、写回、拒绝全程可追溯。公共审计未到位不得实测。每故事单独确认红测、提交、最小实现转绿与重构，全套另验。
- G2–G4 的上游证据先由测试目录内独立用例经 045 受控条件写取得，不依赖尚未实现的 049 写路由。通过后才实现对应写分支，再以真实 BFF 和浏览器复验。步骤与阻断证据见 [验证指南 §3](quickstart.md)。
- 创建定义读取仅需受信会话及本人委托的 Type.ViewBasic 判定，见 [接入约定](contracts/integration.md)。049 八组由本区独验，033 就绪后单独联验场景 4–5，记录未完成项，不推定联合通过。

### 实施与验收门禁

| 编号 | 放行所需证据 | 失败处理 |
| --- | --- | --- |
| G1 身份与管理边界 | 045 完成本人与 Type 分区门禁，真实委托按类别和字段分别验证。ADR-0003 §5 确认已授权的业务配置边界，超出先更新 ADR | 未确认的操作不开放，不借管理账号回退 |
| G2 原子新增 | 公开路径证明只增、字段类型校验、同名并发仅一项成功，已有定义和值不受损。仅 Create 与同时持有 EditAll 分开 | 当前仅 Create 无已证明的安全路径。禁用该写，仅 Create 的 SC-002 正向验收阻断。若双权追加也未证明，SC-001/004/007 的新增场景同样阻断。双权成功不能替代仅 Create，须向负责人报告，不能合并为已验收 |
| G3 条件写 | 045 EntityTag 公共适配到位。Type 编辑、Type 追加、User.extension 单独验证版本推进、原子条件入库、事务失败回滚、跨副本重读及审批状态 | 任一目标未证明则该路径禁写并返回能力不足，不能降级为普通 PATCH |
| G4 完整性 | 证明扩展读取完整且不误用遮罩值，精度、单键清空、并发异字段、旧值及待审批读回均正确 | 保留安全读取，无法核实的字段不写，记录损失风险 |
| G5 工程与联合验收 | 契约生成、TDD 历史、CI、覆盖率、真实集成及桌面窄屏原型比对。本区故事独验后与 045 联调，033 后续联验独立排期，不阻塞 049 独验 | 前期仅留测试证据，全部自动化验证结束后单列编写 acceptance.md，不能用离线示例代替实测。负责人手验与独立 PR 评审通过后才可非 squash 合并 |

## Constitution Check · 设计后复核

I 对应六操作正反契约、四层用例与 G5。II 已给出版本化草案和公共复用点。III 未增加服务、许可证或交付依赖。IV 经 G1–G4 拒绝越权和不安全写入，读写与拒绝均审计。V 复用 BFF trace、metrics、结构化日志，按操作与结果统计时延、冲突、拒绝和读回失败，禁以属性名或用户标识作指标标签。VI 仅公开 OM 能力，不修改底座补齐。VII 仅临时投影。部署不变。设计层未发现需申请的宪法例外。G1–G5 尚未以运行证据放行，尤其 G2 阻断完整写入验收。

## Complexity Tracking

无新增服务、存储、跨库访问或宪法例外。上述风险保留为实施与验收门禁。任务见 [tasks.md](tasks.md)，本次未改生产代码。
