---

description: "031 OpenMetadata 升级到 2.1.1 的实施任务清单"
---

# Tasks: OpenMetadata 升级到 2.1.1

**Input**：`specs/031-om-upgrade-2-1-1/` 下的 spec.md（FR-001–FR-018）、plan.md、research.md（R1–R15，C1–C4）、data-model.md、contracts/、quickstart.md

**Tests**：按宪法 I 测试先行。每个实现任务之前都有对应的失败测试任务（Red）。提交顺序为「测试提交 → 实现提交」，不 squash。

**通用约束**（适用于全部任务）：
- 不对 OM 打补丁（FR-014）。确需补丁时停下来报告负责人。
- 不新增服务、实体或持久化数据；不做任何 OM 界面复刻功能；不适配 007 分支。
- 标 ⚠ 的任务是对外操作或会改动云端环境，执行前须负责人逐次确认（research R15）。
- 凭证不进仓库、不打印；备份文件放在仓库外，权限 600。
- 集成测试（`-m cluster`）使用集群上真实的 OM、Airflow、Keycloak。`om_fake` 只用于单元测试和契约测试。
- 云端用完后执行 `make cloud-stop`，并确认 DO 与 k8s 两侧节点数均为 0。

## Format: `[ID] [P?] [Story] Description`

- **[P]**：可以并行（文件不同，不依赖未完成的任务）
- **[Story]**：所属用户故事（US1 原地升级、US2 回归、US3 全新部署与本地、US4 版本信息与调研核对）

---

## Phase 1: Setup（版本锁定与构建文件）

**Purpose**：仓库内的版本锁定与镜像构建切到 2.1.1。只改文件，不需要集群。

- [X] T001 ⚠ 在织境 OM 仓库 `stephenhuo-code/OpenMetadata` 上同步上游 tag `2.1.1-release`，基于它新建发布分支 `ctx/2.1.1` 并推送。
  - 不带任何织境提交。
  - 本仓库子仓库 `third_party/openmetadata/src` 切到该分支头（`69b4f4211cb35ae92d48a50c3f1d3da073520db7`）；`.gitmodules` 的 `branch` 改为 `ctx/2.1.1`。
  - 对应：FR-003、R1。
  - 完成判定：`git -C third_party/openmetadata/src rev-parse HEAD` 等于上游 tag 提交。
- [X] T002 [P] 更新 `third_party/openmetadata/UPSTREAM.yaml`（tag、commit、`release_branch`、`image_version: 2.1.1-ctx.1`）与 `third_party/openmetadata/PATCHES.md` 首段的版本。补丁表保持为空。
  - 对应：FR-013、data-model §1。
  - 完成判定：`make patches-check` 通过。
- [X] T003 [P] 修改 `third_party/openmetadata/build/Dockerfile.server`：Node 升到 22.23.5；UI 构建命令跟随上游（`yarn install --ignore-scripts`、`build-check`、`build:release`）；保留 alpine 运行阶段。
  - 对应：R3。
- [X] T004 [P] 修改 `third_party/openmetadata/build/Dockerfile.airflow`：
  - 依赖跟随上游：`setuptools>=83`；删除 cx_Oracle 预装，改用 `oracledb>=3.4.2,<4`；`datamodel-code-generator==0.83.0` 与 `ruff==0.15.22`；provider 保留名单加入 `smtp`；
  - 不引入 adbc-flightsql 构建阶段；
  - 版本注释改为 `ctx/2.1.1`。
  - 对应：R4。
- [X] T005 [P] 删除 `third_party/openmetadata/build/build.sh` 中的 `fuseki` 目标，同步修改 `third_party/openmetadata/build/README.md`；删除 `.github/workflows/cloud-images.yml` 中推导 Fuseki 版本和构建 Fuseki 的步骤。
  - 对应：R5。
  - 完成判定：`tools/cloud/tests/run.sh` 中镜像相关测试通过；如有断言 Fuseki 构建的测试，先改测试。

---

## Phase 2: Foundational（部署配置与云端工具，阻塞所有用户故事）

**Purpose**：部署配置切到 2.1.1，并准备备份、清单、升级后步骤三类工具。先写测试再实现。

### 部署配置

- [X] T006 先修改 `deploy/components/openmetadata/tests/smoke.sh`，让它断言服务端和 managed-apis 的版本都是 2.1.1（FR-012）。再修改 `tools/cloud/tests/test_component_smoke.sh` 的夹具标签。
  - 在 2.0.3 环境下，该断言应失败（Red，由 T031 在集群上确认）。
- [X] T007 OM 与 Airflow 的部署配置改到 2.1.1：
  - `deploy/helmfile.yaml.gotmpl` 中 OM Chart 的 `version: 2.1.1`；
  - `deploy/components/openmetadata/component.yaml` 与 `values/base.yaml` 的镜像标签（含 truststore 初始化容器），改为 `2.1.1-ctx.1`；
  - `deploy/components/airflow/component.yaml` 与 `values/base.yaml` 的标签，改为 `2.1.1-ctx.1`；
  - `deploy/components/opensearch/component.yaml` 的注释。
  - 对应：FR-001、FR-002、R2、R6。
- [X] T008 Fuseki 改为上游发布镜像（负责人已确认）：
  - `deploy/components/fuseki/component.yaml`：`source: official`，refs 为 `openmetadata/fuseki:6.2.0-91a23ac@sha256:f1ea04940de6665b111c10a673d5aec0543034b7d65216391bab38a96b666aa2`；
  - `chart/Chart.yaml`、`chart/values.yaml`、`chart/templates/fuseki.yaml`：环境变量改为 `ADMIN_PASSWORD`、`FUSEKI_DATASETS`、`FUSEKI_UNION_DEFAULT_GRAPH=true`、查询与更新超时、`OPENMETADATA_EXTENSION_ENABLED=true`、`JVM_ARGS`；数据卷挂到 `/fuseki`，使用新卷；
  - `values/cloud.yaml.gotmpl`；
  - `tools/up.sh:105,111` 改为拉取锁定的镜像。
  - 如果 `deploy/components/fuseki/tests/smoke.sh` 依赖新镜像里没有的 `wget`，改为在新镜像中可用的探测方式【T030 实测】。
  - 对应：R5。
- [X] T009 用 `tools/cloud/tests/render-compare.sh` 的更新模式重新生成 `tools/cloud/tests/baseline/local.yaml` 与 `lite.yaml`，并人工检查差异。差异应只包括：OM 与 Airflow 的镜像和 Chart 版本、Fuseki 的镜像、环境变量与挂载、Chart 2.1.1 新增的默认字段。
  - 运行 `make components-check`、`make patches-check`、`make cloud-unit`。
  - 对应：FR-007、FR-013、R13。

### 云端运维工具（测试先行）

- [X] T010 [P] 写 `tools/tests/test_om_inventory.py`（Red）：
  - 导出：分页读取全量，按 FQN 排序；`tables` 的标签不含 `labelType=Derived`；`searchCounts` 记录各实体类型在搜索索引中的数量（FR-006）；输出符合 `specs/031-om-upgrade-2-1-1/contracts/om-inventory.schema.json`；
  - 比对：输出 `missing`、`duplicated`、`changed`、`added` 四类差异；`searchCounts` 数量不一致且差额不能由种子数据解释时计入 `changed` 并失败；已登记的迁移改写（术语关系类型标识、entityReference 自定义属性存储、Oracle scheme）不算失败；`added` 标注来源类别；`missing` 或 `duplicated` 非空时退出码非 0；
  - 用 fixture JSON，不连集群。
  - 对应：FR-004、FR-006、data-model §2。
- [X] T011 实现 `tools/om_inventory.py` 的 `export`、`compare` 子命令。
  - 接口见 research R10；令牌复用 `testdata/mockfactory` 的 provisioner 取令牌方式；
  - 日志用 `contexture_core.telemetry`，不打印令牌。
  - 完成判定：T010 通过。
- [X] T012 [P] 写 `tools/tests/test_om_upgrade_post.py`（Red）：
  - 依次调用：触发 SearchIndexingApplication 并等待完成、触发 RdfIndexApp 并等待完成、`bulk/deploy` 重新部署全部采集任务、触发一个指定的采集任务并等待完成；
  - 每步记录耗时；任一步失败即退出、非 0；
  - 用 httpx mock，不连集群。
  - 对应：FR-006、R9。
- [X] T013 实现 `tools/om_upgrade_post.py`。完成判定：T012 通过。
- [X] T014 [P] 写 `tools/tests/test_om_mcp_check.py`（Red）：
  - 按 MCP 协议依次执行 initialize、tools/list、调用 `search_metadata`；
  - 区分 404（MCP 应用未启用）、401（令牌不被接受）、成功三种结果，输出明确的结论文字；
  - 交换令牌得到 401 时，改用测试用户在 OM 中的个人访问令牌（PAT，从环境变量读取，不打印）重试一次，两种结果都输出；两种都失败时退出码非 0；
  - 对应：FR-011、R12。
- [X] T015 实现 `tools/om_mcp_check.py`，先以测试用户经令牌交换得到的令牌连接 OM 的 `/mcp`，被拒时按 T014 用 PAT 重试。两种都失败时 FR-011 判为未满足，写入 acceptance.md 交负责人决定，不改 OM。完成判定：T014 通过。
- [X] T016 [P] 写 `tools/cloud/tests/test_om_backup.sh`（Red）：
  - `backup`：在 `pg` 主实例 Pod 内对 `openmetadata`、`airflow` 两库执行 `pg_dump -Fc`，输出到 `$CTX_OM_BACKUP_DIR/<时间戳>/`（目录权限 700，文件 600），并生成 `manifest.json`（版本、镜像、Chart、大小、SHA-256）；
  - `restore`：要求输入 yes；只做两件事：把 OM 与 Airflow 缩到 0，重建 public schema 后执行 `pg_restore`（T035 实测改，原为 `pg_restore --clean`）。切回 2.0.3 与重建不在脚本内（见 T035、quickstart 第 5 步）；
  - 不输出凭证；
  - 用现有 `tools/cloud/tests/lib.sh` 的 kubectl 桩。
  - 对应：FR-005、data-model §3、R8。
- [X] T017 实现 `tools/cloud/om_backup.sh`，在 `tools/cloud/tests/run.sh` 中登记 T016。完成判定：T016 通过。
- [X] T018 在 `tools/cloud/toolbox.sh` 中增加目标 `om-inventory`、`om-post-upgrade`（后者最后一步运行 MCP 检查）；在 `Makefile` 中增加 `cloud-om-backup`、`cloud-om-restore`、`cloud-om-inventory`（ACTION、OUT、BEFORE、AFTER）、`cloud-om-post-upgrade`，附中文说明注释。
  - 先在 `tools/cloud/tests/test_toolbox_targets.sh`、`test_makefile_hint.sh` 中补测试。
  - 对应：contracts/README.md 运维命令。

**Checkpoint**：仓库内的版本与工具就绪，`make cloud-unit`、`make lint` 通过。

---

## Phase 3: User Story 2 - 已验收功能在新版本上回归通过（Priority: P1）

**Goal**：织境代码适配 2.1.1 的 4 处行为变化（C1–C4），保证 004、005、006 不退化。

**Independent Test**：在 2.1.1 环境运行全部自动化测试和端到端测试，全部通过；非管理员用户修改连接目标但不重填密码时看到 FR-018 的提示。

> 本阶段的单元测试和契约测试不需要集群，可以先于 Phase 4 完成；集成测试在 Phase 4 升级之后运行（T034）。

### C1 令牌受众

- [X] T019 [P] [US2] 新建集成测试 `services/bff/tests/integration/test_provisioner_audience_cluster.py`（Red，`-m cluster`）：用 `contexture-provisioner` 的令牌调用 OM，断言请求被接受。在 2.1.1 上未修复时应得到 401。
- [X] T020 [US2] 在 `deploy/components/keycloak/chart/templates/import-job.yaml` 中给 `contexture-provisioner` 加 `contexture-openmetadata` 受众映射，写法参照 contexture-bff 的映射，不扩大角色。
  - 重新生成渲染基线（同 T009）。
  - 对应：R11 C1、FR-009。

### C2 改连接目标须重填密码（FR-018）

- [X] T021 [P] [US2] 先改契约，`contracts/openapi/bff.yaml` 0.3.0 → 0.3.1，只增不改：
  - `PUT /sources/{id}` 与“对已有数据源测试连接”新增 400 `source.secret_required`；
  - `ConnectionInput.password` 的说明补充“仅在连接目标不变时可传掩码”；
  - 顶部错误码清单补充新错误码；`x-source` 中的 OM 版本改为 2.1.1。
  - 在 `services/bff/tests/contract/test_sources_contract.py` 中补契约测试（Red）。
  - 对应：contracts/README.md。
- [X] T022 [P] [US2] 在 `services/bff/tests/om_fake.py` 中模拟 OM 2.1.1 的 `ConnectionSecretsGuard`：非管理员、非 bot 的调用者在连接目标变化且密码为掩码时返回 400。
  - 在 `services/bff/tests/unit/test_source_mapping.py`（或新建 `test_source_secret_required.py`）中补单测（Red）：
    - 目标变化且未重填密码 → `source.secret_required`；
    - 目标不变 → 保持原行为；
    - 管理员 → 按 OM 实际行为放行。
- [X] T023 [US2] 在 `services/bff/src/contexture_bff/adapters/om_sources.py` 中把 OM 的这类 400 映射为 `source.secret_required`，不透传 OM 原文。重新生成 `packages/ts-api`。完成判定：T021、T022 通过。
- [X] T024 [P] [US2] 写 `apps/web/src/__tests__/source-wizard.test.tsx` 新用例（Red）：收到 `source.secret_required` 时显示“连接信息已变化，请重新输入密码”，并聚焦密码框。
- [X] T025 [US2] 在 `apps/web/src/features/sources/SourceWizardModal.tsx`（以及编辑入口所在组件）中实现 T024。文案以 spec FR-018 为准。
- [X] T026 [US2] 在 `services/bff/tests/integration/test_sources_cluster.py` 中补集成用例（`-m cluster`）：以非管理员测试用户修改主机端口但不重填密码，得到 `source.secret_required`；重填密码后保存成功。

### C3 继承标签

- [X] T027 [P] [US2] 写单测（Red），放在 `services/bff/tests/unit/test_governance.py` 与 `test_governance_detail.py`：
  - 表和 Schema 的 `tags` 中含 `labelType=Derived` 时，治理视图把它们标记为继承值，不当作本级的分级、标签或术语；
  - PATCH 请求体不包含 Derived 标签。
- [X] T028 [US2] 修改 `om_sources.py` 中的 `governance_view`、`_merge_tags`、`_tag_fqns`、`split_tags` 以通过 T027。同步更新 `services/bff/tests/om_fake.py`，在 2.1.1 模式下返回 Derived 标签。
  - 写入 Derived 标签时 OM 的实际行为在 T034 中核对，结论写入 research R11。

### C4 查询过滤

- [X] T029 [P] [US2] 在 `services/bff/tests/unit/test_search_criteria.py` 中补单测：BFF 生成的全部 `query_filter` DSL 都满足 OM 2.1.1 `QueryFilterShape.requireQueryDsl` 的形状要求（顶层是 `query` 对象，`must_not` 等是对象或数组）。
  - 更新 `services/bff/src/contexture_bff/adapters/om_search.py:4` 的注释（不合法时 OM 返回 400）。
  - 更新 `om_sources.py:173,983`、`apps/web/src/features/sources/format.ts:213` 中“按 OM 2.0.3 核实”的版本说明（核对结论见 research R11）。

**Checkpoint**：`make lint`、单元测试与契约测试全部通过（不需要集群）。

---

## Phase 4: User Story 1 - 云端现有环境原地升级且元数据不丢（Priority: P1）🎯 MVP

**Goal**：云端环境原地升级到 2.1.1，元数据无缺失、无重复；有备份并演练过回滚。

**Independent Test**：quickstart 第 2–5 步。

- [ ] T030 ⚠ [US1] 推送本分支，执行 `make cloud-images`，等待流水线产出 `openmetadata-server:2.1.1-ctx.1`、`openmetadata-ingestion-airflow:2.1.1-ctx.1`。
  - 流水线中的 SBOM、许可与漏洞扫描须通过。
  - Fuseki 用上游现成镜像，不经过本流水线：核实仓库现有的许可与漏洞扫描（`tools/license_check.py` 等）是否覆盖按 digest 锁定的官方镜像，参照 OpenSearch 的处理；未覆盖就补扫描步骤，并确认镜像内 Jena 与 OM 扩展为 Apache-2.0。
  - 构建失败（如 datamodel 生成、Oracle 依赖）时回到 T003、T004 修复。
  - 对应：FR-003。
- [ ] T031 ⚠ [US1] `make cloud-start`，确认 2.0.3 环境就绪、冒烟测试通过。T006 的新断言在 2.0.3 上应失败（记录 Red）。
  - 执行 `make cloud-om-inventory ACTION=export OUT=before.json` 与 `make cloud-om-backup`，核对 `manifest.json`。
  - 对应：FR-005、quickstart 第 2 步。
- [ ] T032 ⚠ [US1] 执行 `make cloud-deploy VERSION=git-<本分支提交前 12 位>` 升级。
  - 观察 OM 的 `run-db-migrations` 初始化容器日志，确认 `GET /api/v1/system/version` 为 2.1.1；
  - 全部组件冒烟测试通过（含版本一致断言、新 Fuseki 镜像）；
  - 核对 `SECURITY_CONFIG_SOURCE=AUTO` 下 Keycloak 配置仍生效（R6）；
  - 记录迁移耗时。
  - 对应：FR-001、FR-012。
- [ ] T033 ⚠ [US1] 执行 `make cloud-om-post-upgrade`：搜索索引与 RDF 重建、重新部署全部采集任务、触发一次采集、MCP 检查。
  - 记录每步耗时；确认 RDF 状态不再是 REBUILDING；MCP 检查的结论如实记录（R12）。
  - 记录 lite 环境下 Fuseki 内存是否够用。
  - 对应：FR-006、FR-011。
- [ ] T034 ⚠ [US1][US2] 导出 `after.json` 并与 `before.json` 比对，`missing`、`duplicated` 须为空。
  - 专项核对：术语关系（`hasProperty` 的关系类型与方向）、entityReference 类自定义属性的值、Oracle 服务 scheme。
  - 执行 `make cloud-dev-metadata`，然后执行 `make cloud-test DIFF_BASE=main`（含 T019、T026 等 `-m cluster` 用例，以及 T028 的 Derived 写入行为核对）和 `make cloud-e2e`。全部通过，变更行覆盖率不低于 80%。
  - 对应：FR-004、FR-009、FR-010、SC-001、SC-002。
- [ ] T035 ⚠ [US1] 回滚演练：
  - 按 quickstart 第 5 步：`make cloud-om-restore DIR=<备份目录>` 恢复两个库；在 `main` 的临时工作树（2.0.3 部署配置，不提交）中执行 `make cloud-deploy` 切回 2.0.3 的 Chart、镜像与旧 Fuseki 配置；再执行 `make cloud-om-post-upgrade` 用 2.0.3 重建索引与 RDF、重新部署采集任务；
  - 导出 `rollback.json` 与 `before.json` 比对，四类差异须全部为空；
  - 记录每步耗时；如 2.0.3 无法接管 2.1 留下的索引，先删除索引再重建，并把这一步写入升级说明；
  - 然后重复 T032–T034，再次升级到 2.1.1。
  - 对应：FR-005、SC-003。

**Checkpoint**：云端环境为 2.1.1，比对与回归全部通过，回滚演练成功。

---

## Phase 5: User Story 3 - 全新部署与本地部署可用（Priority: P2）

**Goal**：空环境部署得到 2.1.1；本地 kind 配置与离线包清单同步。

**Independent Test**：quickstart 第 1 步，加上 T036 的空环境部署。

- [ ] T036 ⚠ [US3] 在云端验证全新部署：
  - 只针对 OM、Airflow、Fuseki 三个组件：备份后清空它们的数据（删 PVC 与 OM、airflow 两个库），重新部署并执行 `make cloud-seed`，全部冒烟测试通过，OM 版本为 2.1.1；
  - 验证完用 T031 的备份恢复原有数据，并重新比对清单；
  - 负责人 2026-12-15 已同意在云端环境上清空这三个组件的数据（先备份，验证后恢复）；执行前仍按 ⚠ 规则再确认一次。
  - 对应：FR-007、SC-004。
- [X] T037 [P] [US3] 本地 kind：确认 T009 的 `local`、`lite` 渲染基线中 OM 相关镜像与云端一致；`tools/up.sh` 的改动通过 `tools/tests` 中的相关测试。开发机没有 Docker，实际运行一项如实记入 acceptance.md。
  - 对应：FR-007、R13。
- [X] T038 [P] [US3] 运行 `tools/offline_package.py` 的清单生成（不打完整包），确认包含 `openmetadata-server:2.1.1-ctx.1`、`openmetadata-ingestion-airflow:2.1.1-ctx.1`、`openmetadata/fuseki@sha256:f1ea0494…` 与 OM Chart 2.1.1。
  - 如有断言版本的测试，在 `tools/tests/test_offline_package.py` 中同步。
  - 对应：FR-008。

---

## Phase 6: User Story 4 - 版本信息与调研结论同步更新（Priority: P3）

**Goal**：文档中的 OM 版本为 2.1.1；两份调研按 2.1.1 源码核对。

**Independent Test**：在仓库中检索 `2.0.3`，除历史记录外不再出现版本锁定；调研文档的受影响条目都有核对结论与出处。

- [X] T039 [P] [US4] 更新 `docs/adr/0011-OpenMetadata的构建与部署.md`：发布分支示例改为 `ctx/2.1.1`；补记 Fuseki 镜像改为上游发布镜像并按 digest 锁定（R5，负责人 2026-12-15 确认）。
  - 更新 `docs/architecture/platform-architecture.md` 第 4 节的组件清单。
  - 对应：FR-013。
- [X] T040 [P] [US4] 按 2.1.1 源码核对 `docs/research/OM治理与上下文中心复刻调研.md`。
  - 以第 6.1 节的差异表为清单，逐项核对：菜单与路由、上下文中心（含新增的 AI Context 与记忆状态）、治理工作流、指标、术语结构、RDF、权限接口；
  - 在原文对应位置写“2.1.1 核对”的结论与出处；
  - 修改文档开头的版本说明。
  - 对应：FR-015、SC-005、R14。
- [X] T041 [P] [US4] 按 2.1.1 源码核对 `docs/research/本体六要素存储与演进调研.md`：术语与关系（关系类型实体化）、自定义属性（entityReference 改存独立表）、RDF 与 SHACL（2.1 新增校验与推理配置）。修改版本说明。
  - 对应：FR-015、SC-005、R14。
- [X] T042 [P] [US4] 在 `docs/Phase1-特性列表与开发计划.md` 中登记 031：编号、名称、依赖（001、005、006、030）、暂估工期、与后续复刻特性的关系。
  - 对应：FR-016。
- [X] T043 [US4] 在全仓库检索 `2\.0\.3`，逐处判断：历史记录（已关闭特性的文档、调研来源说明）保留；版本锁定和现行说明全部改为 2.1.1。
  - 对应：SC-006。

---

## Phase 7: Polish & 验收

- [ ] T044 新建 `docs/operations/OM升级说明.md`：备份、升级、索引与 RDF 重建、采集任务重新部署、清单比对、回滚各步骤的命令与实测耗时（取自 T031–T035），以及已知坑（Fuseki 环境变量、令牌受众、迁移只能向前）。
  - 对应：FR-017。
- [ ] T045 运行全部自动化验证：`make lint`、`make cloud-test DIFF_BASE=main`（含覆盖率）、`make cloud-e2e`、`make cloud-unit`、`make components-check`、`make patches-check`。结果全部通过，或如实记录环境原因。
- [ ] T046 编写 `specs/031-om-upgrade-2-1-1/acceptance.md`，内容包括：
  - 前置条件、预计用时、逐步可复制的命令与预期结果（对应 US1–US4、SC-001–SC-007）；
  - 自动化验证结果，以及清单比对、回滚演练、MCP 检查的实测记录；
  - 已知限制：本地 kind 未实际运行、未打完整离线包、MCP 令牌结论、Fuseki lite 内存；
  - 回归结果汇总（作为宪法 VI“升级附回归结果”的记录），并注明合并方式为负责人决定的本地合并、不开 PR；
  - 验收记录表。
- [ ] T047 ⚠ `make cloud-stop`，用 `kubectl --kubeconfig ~/.kube/doks.yaml get nodes` 与 `doctl` 确认 DO 与 k8s 两侧节点数均为 0，并把结果写入 acceptance.md。

---

## Dependencies & Execution Order

- **Phase 1** → **Phase 2**：部署配置依赖版本锁定。T001 是对外操作，但 T002–T005 可以先在本地改。
- **Phase 3 中不需要集群的部分**（T020–T025、T027–T029）只依赖 Phase 2 完成，可与 Phase 6 并行。
- **Phase 4** 依赖 Phase 1–3 中不需要集群的部分全部完成：一次构建镜像就带上全部适配。
  - T030 → T031 → T032 → T033 → T034 → T035，严格按顺序执行。
- **Phase 5**：T036 依赖 Phase 4；T037、T038 只依赖 Phase 2。
- **Phase 6** 只读源码，Phase 1 之后即可开始。
- **Phase 7** 最后执行；T047 必须是最后一个任务。

### 用户故事之间

- US1（升级）与 US2（回归）都是 P1，但 US2 的代码适配必须在升级之前完成，集成验证在升级之后（T034）。
- US3、US4 不阻塞 US1，可以并行。

## Parallel Example

```text
# Phase 2 中可同时进行：
T010 test_om_inventory.py   T012 test_om_upgrade_post.py   T014 test_om_mcp_check.py   T016 test_om_backup.sh
# Phase 3 中可同时进行：
T019 受众集成测试   T021 契约   T022 om_fake 与单测   T024 Web 测试   T027 继承标签单测   T029 查询过滤单测
# 与上面并行：
T040 / T041 调研核对   T042 Phase 1 计划登记
```

## Implementation Strategy

- **MVP**：先完成 Phase 1–3 中不需要集群的部分（T001–T029）；集中做完对外操作，然后一次性开集群完成 Phase 4（T030–T035），减少集群运行时间。
- 开集群这一段同时做 T036。全部云端工作结束后，再写升级说明和 acceptance.md，最后停集群（T047）。
- 构建失败或回归失败时，回到对应任务修复并重新构建；云端停留超过一天时，中途先停集群。
