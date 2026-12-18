# Implementation Plan: 046 Persona 管理

**Branch** `046-personas` · **Date** 2026-12-18 · **Spec** [规格及两项澄清](spec.md) · 输入提交 `ed6862a`（公共文件与 `741ff97` 一致）。

## Summary

通过 045 设置容器提供 OM 管理员列表、详情、新建、显示名和描述编辑、直接成员及系统默认。042 独立导航仍按织境管理员授权。复用 047 成员多选和详情。浏览器仅到 BFF，业务数据继续只读。管理配置写入按下述门禁分别开放。规划稿止于 Phase 1，未授权开放写入。

## Technical Context

| 项目 | 决策 |
| --- | --- |
| 类型和目标 | 既有 Web + BFF，桌面和窄屏浏览器、Linux 容器、阶段一单租户。沿用配置、健康检查和发布单元。 |
| 语言与依赖 | Python 3.12，FastAPI 0.143.3、Pydantic 2.14.1、httpx 0.28.1。Node ≥22、pnpm 11.20.0、TypeScript 5.9.3、React 18.3.1、React Query 5.101.2、Vite 8.3.7。以 uv.lock、pnpm-lock.yaml 和现有包清单锁定。 |
| 存储与集成 | OM 2.1.1 唯一事实来源。复用会话、用户委托、公开 REST 与原生导航文档。无表、迁移、持久化草稿或平行目录。 |
| 测试 | pytest 9.1.1、Vitest 5.0.5、Playwright 1.64.1。契约夹具只用于单元与契约，集成用真实 OM 与 Keycloak。 |
| 性能与规模 | 100 项一批验证 100/101/200/201 边界，稳定集合覆盖率 100%，无重复。记录逐页耗时、请求数、峰值内存、鉴权与失败，避免逐人查询和跨身份缓存。沿用 042 切换时延验收。规模样例不作容量限制。 |
| 限制 | 仅使用现有服务。禁止读取底座数据库、提升授权、复制 OM UI、把原型或示例数据带入实现。禁止新增删除、改名、落地页及角色授权。 |

## Constitution Check

### 设计前（Phase 0 入口）

依据[项目宪法 2.4.0](../../.specify/memory/constitution.md)，此处评估能否开展只读研究与契约设计。与产品授权分离的架构、能力验证见文末。

| 原则 | 设计前判定 |
| --- | --- |
| I 测试驱动 | 通过。先评审契约，提交失败测试，再提交最小实现，保留历史。分页缺陷也须先复现。 |
| II 服务与契约 | 通过。复用 Web、BFF 和版本化契约，无新服务。 |
| III 开源与许可 | 通过。无新增依赖，沿用组件锁定、SBOM、许可和漏洞扫描。 |
| IV 最小权限 | 有条件。分开 OM 管理员、织境管理员、用户查看权和目标写权。管理边界、并发和审计必须先核实。 |
| V 可观测性 | 通过。复用 JSON 结构化日志与 OTel Collector，按 trace_id 串联。 |
| VI 上游隔离 | 通过。只读锁定源码，不新增上游补丁或接口。 |
| VII 复用模型 | 通过。只使用已有 Persona、User、Group 关系与定制文档。临时投影不落库。 |
| 部署与流程 | 通过。隔离模拟数据，保持单租户，环境验证另行授权。负责人已批准原型及 Q3、Q4，仍须独立评审及人工验收。 |

## Project Structure

### Documentation (this feature)

在 specs/046-personas/ 保留已提交的 [spec](spec.md)、[原型](prototype/index.html)、[源码对照](om-parity.md) 和 [质量清单](checklists/requirements.md)。本轮交付本计划、[调查及替代方案](research.md)、[投影与状态](data-model.md)、[浏览器契约](contracts/personas.yaml)、[接入约定](contracts/integration.md) 和 [验证指南](quickstart.md)。任务拆分另行授权。

### Source Code (repository root)

拟在现有 Web 与 BFF 分层实现，以下均为后续范围。

| 路径 | 责任 |
| --- | --- |
| contracts/openapi/bff.yaml、packages/ts-api/ | 先合并 046 路由与兼容字段，做契约测试后生成类型，拒绝手写第二份客户端 |
| services/bff/src/contexture_bff/api/personas.py、app/personas.py | 会话路由、授权、输入校验、增删意图、读回与审计。静态路径先注册 |
| services/bff/src/contexture_bff/adapters/om_personas.py、om_shell.py | 提取共用 after 遍历及授权范围内的展示投影，管理和独立导航分别取数。沿用 045 管理的 om_client.py 与 app/settings_access.py |
| apps/web/src/features/personas/、apps/web/src/shell/ | 注册管理分区，复用 045 容器、047 名单与详情，042 首选、菜单、PersonaNavEditor 使用同一命名规则。沿用现有设计组件、焦点和返回行为 |
| services/bff/tests/{unit,contract,integration}/、apps/web/src/、tests/e2e/ | 覆盖协议、权限、两写者竞争、游标故障、交互与真实依赖。夹具仅进测试 |

## 交付顺序与追踪

先对齐 045 身份、条件写及 047 候选协议。先以契约和红测复现 042 offset 问题，再复用遍历完成目录、重名及只读详情。按操作验证底座后分别实现创建、资料、成员和默认，最后联验 042 导航与重登。独立故事均可从预置数据开始。不得用前一故事写成功代替下一故事的测试准备。

| 范围 | 可复验路径 | 达标证据 |
| --- | --- | --- |
| US1 FR-001、FR-002 | V1 入口、本人授权与直达 | SC-001 五组身份越权为零 |
| US1 FR-003、FR-004 | V2 目录、计数与 Q3，V4 关系 | SC-002、SC-004 全量 ID 相等、无重复、计数准确 |
| US2 FR-005、FR-006 | V3 创建与编辑 | SC-003 边界、清空、重读与非目标字段 |
| US3 FR-007、FR-008 | V4 047 双入口与双写者 | SC-004 四类来源，无覆盖 |
| US4 FR-009、FR-010、FR-011 | V5 Q4 与 042 回退 | SC-005 依次 1、1、0，过期确认零生效 |
| US5 FR-012、FR-013 | V1、V6 042 独立与预选 | SC-001、SC-006 双重权限、可访问模块与未知项 |
| 全部 FR-014、FR-015 | V7 异常、读回与审计 | SC-007 误报为零，提交结果记录 100% |

## 复用组件与许可

沿用锁文件和 deploy/components 下已有清单，不引入分叉。实施前按实际锁定产物复核许可与安全报告。

| 组件及版本 | 许可 | 用途、位置与取舍 |
| --- | --- | --- |
| OM 2.1.1-ctx.1、Keycloak 26.8.0 | Apache-2.0 | deploy/components 下元数据和委托身份，避免复制授权与关系 |
| OTel Collector contrib 0.163.1、OpenTelemetry API 1.45.1 | Apache-2.0 | 现有部署与 BFF 链路，避免新增日志服务 |
| Python 3.12、FastAPI 0.143.3、Pydantic 2.14.1、httpx 0.28.1 | PSF、MIT、MIT、BSD-3-Clause | services/bff 复用请求生命周期、验证与委托适配，避免第二套客户端 |
| TypeScript 5.9.3、React 18.3.1、React Query 5.101.2、Vite 8.3.7 | Apache-2.0、其余 MIT | apps/web 复用外壳和查询，避免新框架 |
| openapi-typescript 7.13.0、openapi-fetch 0.17.0 | MIT | packages/ts-api 由同一契约生成类型，避免手写漂移 |
| pytest 9.1.1、Vitest 5.0.5、Playwright 1.64.1 | MIT、MIT、Apache-2.0 | 现有测试链，避免新增运行时 |

## Constitution Check 设计后（Phase 1 出口）

| 原则 | 复核及放行条件 |
| --- | --- |
| I | 设计符合。实施保留失败测试、最小实现、重构的提交顺序，契约先行，真实依赖、覆盖率与人工验收见验证指南。 |
| II | 设计符合。Web 仅访问 BFF，七项新操作仅 session。复用 042 公开路径，045 统一维护公共适配。无新服务或数据库。 |
| III | 设计符合。复用锁定组件，发布须 SBOM、许可和漏洞核验，禁止移植 OM UI。 |
| IV | **ERROR，写入未放行**。D1 管理边界须明确。单体 PATCH 只用 045 EntityTag 受控生成的 `W/"<version>"`，不得透传头。V4、V5 必须证明条件执行与失败回滚。 |
| V | 设计符合。用既有 trace_id 关联审计与结果，核查每项提交及脱敏。 |
| VI | 设计符合。保持原锁定版本，不新增底座接口、补丁或数据库操作。 |
| VII | 设计符合。复用 OM 原生 Persona、APPLIED_TO、Group、DEFAULTS_TO 和 docStore。模型只作投影。跨记录默认能力不足不建立影子默认。 |
| 流程与交付 | 设计待审。阶段一单租户，沿用部署。实施后须独立 PR 复核、保留测试提交、不 squash，记录 acceptance.md，负责人手动验收。 |

## Complexity Tracking 与门禁

没有获准的宪法例外。以下阻断项保留原验收要求，不以按钮禁用视为交付。

- **G1 架构** 按 D1 由架构负责人核定 ADR-0003，未明确前不开放新增管理写。若越界须先修订 ADR，禁止借用 042 的导航授权。
- **G2 按写路径验证** 新建须证实同名并发唯一和初始成员失败回滚。资料和直接关系分别验证版本前进、落库条件、事务回滚及审批阶段条件仍有效。若只能保护部分路径，仅允许经证实且通过 G1 的路径。当前默认项的其他编辑还须排除 prepare 清错默认的影响。
- **G3 系统默认** 当前静态证据无法保证比较旧默认和修改多条记录原子完成。设置、替换、取消全部禁写，含无默认起点。仅真实验证公开能力覆盖所有写入者后重评，否则 SC-005 及整体验收阻塞。
- **G4 集成** 045、047 及 042 复验，完整关系、身份和授权不确定时拒绝相关动作。真实 OM 验证、测试与验收尚未执行。本轮不进入任务或实施。
