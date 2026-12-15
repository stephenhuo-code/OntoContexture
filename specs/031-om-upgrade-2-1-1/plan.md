# Implementation Plan: OpenMetadata 升级到 2.1.1

**Branch**: `031-om-upgrade-2-1-1` | **Date**: 2026-12-15 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/031-om-upgrade-2-1-1/spec.md`

## Summary

把 OM 及其配套镜像从 2.0.3 升到上游 2.1.1，Chart 升到 2.1.1。OpenSearch 3.4.0、Airflow 3.3.2、PostgreSQL 都不变（research R2）。

**镜像怎么改**
- 镜像版本为 `2.1.1-ctx.1`，从织境 OM 仓库新建的发布分支 `ctx/2.1.1` 构建；该分支没有补丁。
- 服务端保留织境自维护的 alpine 运行镜像，只升 Node（R3）。
- 采集镜像按上游 `Dockerfile.ci` 调整依赖（R4）。
- Fuseki 不再能从 OM 仓库自建，建议改用上游发布、按 digest 锁定的镜像，RDF 数据在升级后重建（R5，待负责人确认）。

**云端怎么升**
- 先导出清单快照并备份数据库。
- 原地升级：Chart 的迁移初始化容器自动执行数据库迁移。
- 迁移完成后依次：重建搜索索引和 RDF、重新部署采集任务、检查 MCP 服务。
- 最后比对快照，并完整演练一次回滚（R7–R10）。

**织境代码适配 2.1.1 的 4 处行为变化**（R11），都按测试先行处理：
- 导入服务账号令牌缺受众（Keycloak 配置）；
- 修改连接时须重填密码（契约只增不改）；
- 表和 Schema 返回继承来的标签；
- 不合法的查询过滤条件改为返回 400。

**最后**：按 2.1.1 核对两份调研文档（R14），本地 kind 只做渲染与静态检查（R13）。

## Technical Context

**Language/Version**：
- Python 3.12：BFF、py-core、tools；
- TypeScript：`apps/web`，只改数据源表单的一处错误提示；
- Bash：`tools/cloud`；
- Dockerfile：`third_party/openmetadata/build`。

**Primary Dependencies**：
- OM Server、managed-apis 与采集框架 2.1.1（`2.1.1.0`）；OM Helm Chart 2.1.1；
- Fuseki 6.2.0（`openmetadata/fuseki:6.2.0-91a23ac`，待确认）；
- 不变的组件：OpenSearch 3.4.0、Airflow 3.3.2、CNPG PostgreSQL、Keycloak。

**Storage**：
- OM 的数据库在 CNPG 平台共享库 `openmetadata` 中，按 OM 迁移原地升级。
- 备份放在开发机集群外，不进仓库。
- OpenSearch 索引和 Fuseki 数据集都由 OM 重建。

**Testing**：
- 现有 pytest（单元、契约，集成用 `-m cluster` 连真实 OM）、vitest，以及 `make cloud-e2e`（004/005/006）；
- `tools/cloud/tests/run.sh`：云端脚本单测，以及 `render-compare.sh` 渲染基线；
- 新增：清单比对工具的单测、令牌受众的集成测试、`source.secret_required` 的契约、单元与集成测试、继承标签的单测。

**Target Platform**：DOKS 云端环境（030），升级和验证都在这里做；本地 kind 只做配置渲染（开发机没有 Docker）。

**Project Type**：平台底座组件升级，加少量 Web 服务适配。

**Performance Goals**：不设新的性能目标；记录迁移、索引重建、RDF 重建的耗时，写进升级说明（FR-017）。

**Constraints**：
- 迁移只能向前，必须先备份；
- 不对 OM 打补丁（FR-014）；
- 对外操作逐次经负责人确认（R15）；
- 云端环境用完要停止，并确认节点为 0；
- 凭证不进仓库、不打印。

**Scale/Scope**：
- 1 套云端环境；元数据规模为 005、006 验收时建立的测试数据量；
- 涉及组件：OM、Airflow、Fuseki、Keycloak 配置；
- 代码改动集中在 `om_sources.py`、`om_search.py`、契约，以及 4 个新运维工具。

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*（宪法 v2.3.0）

| 条款 | 结论 | 依据 |
| --- | --- | --- |
| I 测试驱动 | PASS | 每处行为变化先写失败测试再修：C1 令牌受众用集成测试；C2 补契约测试、单测，并更新 `om_fake` 的行为；C3 继承标签、C4 查询过滤用单测。新工具（清单导出与比对、升级后步骤、MCP 检查）先写单测。回归使用真实依赖：集群上的 OM、Airflow、Keycloak。新增和修改代码的行覆盖率不低于 80%。保留测试先行的提交顺序 |
| II 微服务与契约优先 | PASS | 不新增服务。`bff.yaml` 从 0.3.0 升到 0.3.1，只增加错误码 `source.secret_required`，向后兼容；先改契约、写契约测试，再改实现并重新生成 `packages/ts-api`。只调用 OM 的公开 REST 接口。备份走 PostgreSQL 标准工具，由运维脚本在数据库 Pod 内执行，不是服务之间的数据访问 |
| III 开源优先与许可 | PASS（有一项待确认） | 只升级已有组件，不新增依赖。各组件许可不变：OM Server Apache-2.0；采集框架、MCP、UI 是 CCL，属已批准的例外（ADR-0011、0012）。Fuseki 由自建改为上游发布镜像（R5）：Jena 与 OM 扩展都是 Apache-2.0【构建时以镜像内 LICENSE 与 SBOM 核实】，按 digest 锁定，SBOM、许可与漏洞扫描照常执行。组件清单见下表 |
| IV 最小权限与审计 | PASS | C1 只给 `contexture-provisioner` 加受众映射，不扩大它的角色。C2 跟随 OM 收紧：非管理员修改连接目标时必须重填密码，比 2.0.3 更严格。备份文件权限 600，存放在仓库外，不外传 |
| V 可观测性 | PASS | 新工具使用 `contexture_core.telemetry` 输出结构化日志，每一步都记录耗时与结果；不输出凭证 |
| VI 以服务集成、定制分级 | PASS | 按上游镜像仓库方式，新建 `ctx/2.1.1`，内容等于上游 tag，没有织境提交，`PATCHES.md` 为空。CI 照常核对差异与登记一致。只调配置（values、Keycloak 导入），不打补丁；需要打补丁时停下来报告（FR-014）。宪法要求“升级上游版本走 PR 并附回归结果”，PR 和合入方式在验收时由负责人定 |
| VII 数据模型复用 | PASS | 不新增实体，也不新增持久化数据。清单快照和备份只是运维文件（data-model.md） |
| 部署约束（离线、升级可回滚） | PASS | 回滚方案是备份恢复，并且演练一次（R8，SC-003）。离线包由组件清单驱动，本次只做清单生成检查，不打完整包，记入 acceptance.md（R13） |
| 开发流程：原型先行 | PASS（说明） | 本特性没有新页面。唯一的界面变化是数据源表单上的一条错误提示，界面结构和交互都不变，所以不做 HTML 原型。提示文案写进 spec 和 acceptance.md 供负责人确认 |
| 开发流程：真实数据 | PASS | 清单比对与回归都基于集群上的真实 OM 数据，不造数据。做不到的部分如实写入 acceptance.md：本地 kind 实际运行、完整离线包，以及 MCP 是否接受交换令牌（如果不接受） |
| 开发流程：acceptance.md | PASS | tasks 最后阶段编写，先完成全部自动化验证 |

**Post-design re-check（Phase 1 后）**：结论不变。
- 契约只增加一个错误码；数据模型不新增持久化内容；quickstart 不使用示例数据。
- 唯一待确认项是 Fuseki 镜像来源（R5）。负责人如果选择自建，第 III、VI 条结论不变，只是 tasks 要增加 jena 构建流水线。

### 开源服务与组件清单（宪法 III，本特性涉及部分）

| 组件 | 版本（升级后） | 许可 | 用途 | 部署单元 | 可替换方案 |
| --- | --- | --- | --- | --- | --- |
| OpenMetadata Server | 2.1.1（`2.1.1-ctx.1`） | Apache-2.0（UI、MCP 为 CCL，已批准例外） | 元数据、本体与治理底座 | `openmetadata` | DataHub、Apache Atlas |
| OM 采集框架 + managed-apis（Airflow 镜像） | 2.1.1 / 2.1.1.0 | CCL 1.0（已批准例外） | 采集编排与执行 | `airflow` | — |
| Apache Airflow | 3.3.2 | Apache-2.0 | 采集编排 | `airflow` | — |
| OpenSearch | 3.4.0 | Apache-2.0 | OM 搜索索引 | `opensearch` | Elasticsearch（许可另评） |
| Apache Jena Fuseki（OM 发布镜像） | 6.2.0（`6.2.0-91a23ac`，按 digest 锁定） | Apache-2.0【构建时核实】 | OM 的 RDF 存储 | `fuseki` | QLever |
| OM Helm Chart | 2.1.1 | Apache-2.0 | OM 部署 | — | — |

升级后同步更新 `docs/architecture/platform-architecture.md` 第 4 节。

## Project Structure

### Documentation (this feature)

```text
specs/031-om-upgrade-2-1-1/
├── spec.md
├── plan.md              # 本文件
├── research.md          # R1–R15
├── data-model.md        # 版本锁定、清单快照、备份
├── quickstart.md        # 验证步骤
├── contracts/           # om-inventory.schema.json、契约变更说明
├── checklists/requirements.md
├── tasks.md             # $speckit-tasks 生成
└── acceptance.md        # 实施最后阶段编写
```

### Source Code (repository root)

```text
third_party/openmetadata/
├── UPSTREAM.yaml, PATCHES.md          # 版本与发布分支改为 2.1.1 / ctx/2.1.1
├── src/                               # 子仓库指向 ctx/2.1.1
└── build/
    ├── build.sh, README.md            # 删除 fuseki 目标
    ├── Dockerfile.server              # Node 22.23.5，UI 构建命令跟随上游
    └── Dockerfile.airflow             # oracledb、datamodel-code-generator 0.83.0 + ruff、setuptools>=83、保留 smtp
.gitmodules                            # branch = ctx/2.1.1
.github/workflows/cloud-images.yml     # 去掉 Fuseki 自建步骤
deploy/
├── helmfile.yaml.gotmpl               # OM Chart 2.1.1
└── components/
    ├── openmetadata/{component.yaml,values/base.yaml,tests/smoke.sh}
    ├── airflow/{component.yaml,values/base.yaml}
    ├── fuseki/{component.yaml,chart/**,values/**}   # 官方镜像、新环境变量、/fuseki 挂载
    ├── opensearch/component.yaml      # 只改注释
    └── keycloak/chart/templates/import-job.yaml     # contexture-provisioner 受众映射
tools/
├── up.sh                              # Fuseki 改为拉取锁定镜像
├── om_inventory.py                    # 新增：清单导出与比对
├── om_upgrade_post.py                 # 新增：索引与 RDF 重建、重新部署采集任务、触发一次采集
├── om_mcp_check.py                    # 新增：MCP initialize / tools/list / search_metadata
├── tests/                             # 上述工具的单测
└── cloud/
    ├── om_backup.sh                   # 新增：backup / restore
    ├── toolbox.sh                     # 新增目标 om-inventory、om-post-upgrade
    └── tests/{baseline/*.yaml,test_om_backup.sh,...}
Makefile                               # cloud-om-backup / -restore / -inventory / -post-upgrade
contracts/openapi/bff.yaml             # 0.3.1：source.secret_required
packages/ts-api/                       # 重新生成
services/bff/src/contexture_bff/adapters/{om_sources.py,om_search.py}
services/bff/tests/{om_fake.py,unit/*,contract/*,integration/*}
apps/web/src/features/sources/         # 错误码提示与密码框聚焦
docs/
├── adr/0011-OpenMetadata的构建与部署.md       # 版本示例与 Fuseki 来源
├── architecture/platform-architecture.md      # 组件清单
├── operations/OM升级说明.md                   # 新增：备份、升级、重建、验证、回滚步骤与耗时（FR-017）
├── research/OM治理与上下文中心复刻调研.md     # 2.1.1 核对
├── research/本体六要素存储与演进调研.md       # 2.1.1 核对
└── Phase1-特性列表与开发计划.md               # 登记 031
```

**Structure Decision**：
- 沿用现有目录：运维工具放 `tools/`（Python）和 `tools/cloud/`（Bash），复用工具箱的集群内运行方式；BFF 与 Web 只改现有适配器和表单。
- 不新增服务。
- 升级说明新建在 `docs/operations/`（目录不存在则新建），作为今后 OM 升级的参照。

## 实施顺序（供 tasks 参考）

1. **不需要集群**
   - 版本锁定、构建文件、部署配置与渲染基线；
   - C1–C4 的测试和修复；
   - 新工具的单测与实现；
   - 文档核对（R14），可以并行。
2. **⚠ 对外操作**：推送 `ctx/2.1.1`，触发镜像流水线。
3. **⚠ 云端**（按 quickstart 第 2–5 步）：启动 → 快照与备份 → 升级 → 升级后步骤 → 比对与回归 → 回滚演练 → 再次升级 → 回归。
4. 编写 acceptance.md 和升级说明 → ⚠ 停止集群并确认节点为 0 → 负责人验收。

## Complexity Tracking

没有违反宪法的条款，不需要填写。
