# Research: OpenMetadata 升级到 2.1.1

2026-12-15 · 只读调研，未运行集群。上游源码：`open-metadata/OpenMetadata` tag `2.0.3-release`（`b76076bf`）与
`2.1.1-release`（`69b4f4211cb35ae92d48a50c3f1d3da073520db7`），以 `git show` / `git diff` 读取；Chart 以 `helm pull
open-metadata/openmetadata --version 2.0.3 / 2.1.1` 解包比对。

**路径缩写**：`S` = `openmetadata-service/src/main/java/org/openmetadata/service`，`J` = `openmetadata-spec/src/main/resources/json/schema`，
`M` = `bootstrap/sql/migrations/native`。**标注**：未加标注 = 源码核实；【未核实】= 需在集群上实测。

---

## R1 目标版本与来源锁定

- **Decision**：上游 `2.1.1-release`，提交 `69b4f421…`；镜像版本 `2.1.1-ctx.1`；织境 OM 仓库新建发布分支 `ctx/2.1.1`
  （= 上游 tag，无织境提交），子仓库锁定到该分支提交；`PATCHES.md` 仍为空。
- **Rationale**：负责人 2026-12-15 决定（spec Clarifications）。ADR-0011 跟随策略：次版本升级基于新 tag 建发布分支，走 PR。
- **Alternatives**：2.0.11（2.0 线修复版）——负责人未选；2.1.x 后续修复版——实施期间若发布，由负责人决定是否跟随（spec 边界情况）。

## R2 依赖组件版本

| 组件 | 2.0.3 上游 | 2.1.1 上游 | 织境现锁定 | 结论 |
| --- | --- | --- | --- | --- |
| OpenSearch | 3.4.0（`docker/development/docker-compose-postgres.yml:46`） | 3.4.0（同上） | 3.4.0 | 不变，只改注释 |
| PostgreSQL | `postgres:15`（`docker/postgresql/Dockerfile_postgres`） | 同左 | CNPG 平台共享库 | 不变 |
| Airflow | 3.3.2（`ingestion/setup.py:27`） | 3.3.2（同上，constraints 内容有变） | 3.3.2 | 不变 |
| managed-apis | 2.0.3 | `2.1.1.0`（`openmetadata-airflow-apis/pyproject.toml:9`） | 随 ingestion-airflow 镜像 | 随镜像升级 |
| OM Chart | 2.0.3 | 2.1.1（`helm search repo`） | 2.0.3（`deploy/helmfile.yaml.gotmpl:240`） | 升到 2.1.1 |
| Fuseki | 6.2.0，自建于 `docker/rdf-store` | 6.2.0，上游发布镜像 `openmetadata/fuseki:6.2.0-91a23ac` | `contexture/openmetadata-fuseki:6.2.0-ctx.0` | 见 R5 |
| Java / Maven | 21 / ≥3.8 | 21 / ≥3.8 | — | 不变 |
| Node（UI 构建） | 22.17.0（`openmetadata-ui/pom.xml:113`） | 22.23.5（`openmetadata-ui/pom.xml:110`） | `Dockerfile.server:8` = 22.17.0 | 升到 22.23.5 |

- **Decision**：只有 OM 本体、managed-apis、Chart、Node 构建版本与 Fuseki 镜像来源变化；OpenSearch、Airflow、PostgreSQL 不动。

## R3 服务端镜像（`third_party/openmetadata/build/Dockerfile.server`）

- 上游 `docker/development/Dockerfile` 运行阶段改为 distroless + Corretto 21 jlink、uid 65532、bash 由 busybox 代替；UI 构建改为
  `yarn install --ignore-scripts`、`build-check`、`build:release`；`openmetadata-start.sh` 改为 `exec` 启动 JVM。
- **Decision**：保留织境自维护的 alpine + OpenJDK 21 运行阶段，只升 Node 版本并跟随上游 UI 构建命令。
- **Rationale**：现有 truststore 初始化容器（`deploy/components/openmetadata/values/base.yaml` `extraInitContainers`）依赖 `sh`、
  `readlink -f`、`command -v java`、`keytool`；`deploy/components/openmetadata/tests/smoke.sh` 依赖 bash `/dev/tcp`。改 distroless 会同时
  破坏这三处，且不是本次升级的必要条件。
- **Alternatives**：跟随 distroless——推迟，另立改进项。

## R4 采集镜像（`third_party/openmetadata/build/Dockerfile.airflow`，以上游 `ingestion/Dockerfile.ci` 为蓝本）

上游变化与对应调整：

| 上游 2.1.1 | 织境现状 | Decision |
| --- | --- | --- |
| managed-apis 构建依赖 `setuptools>=83` | 固定 `setuptools<81`（:60） | 跟随上游 |
| `datamodel_generation.py` 改用 `datamodel_code_generator.generate` API + `python -m ruff`；上游装 `datamodel-code-generator==0.83.0 ruff==0.15.22` | 固定 0.64.0（:68） | 跟随上游版本【构建实测】 |
| Oracle 依赖改为 `oracledb>=3.4.2,<4`（`ingestion/setup.py:438`），删除 cx_Oracle 预装 | 预装 cx_Oracle（:61） | 删除 cx_Oracle，用 oracledb |
| provider 保留名单加入 `smtp`（Airflow core 所需） | 名单不含 smtp（:86） | 加入 smtp |
| 新增 golang adbc-flightsql 构建阶段 | 只装 5 类连接器 | 不跟随（与 5 类连接器无关）【构建实测确认】 |

- **服务端要求采集端主次版本一致**（`S/.../PipelineServiceClient.java:155-171`），所以 Airflow 镜像必须与 OM 同时升级；冒烟测试改为断言 2.1.1。

## R5 Fuseki 镜像来源（负责人已确认）

- **事实**：2.1.1 删除了 `docker/rdf-store/` 下除 `kubernetes/` 以外的全部构建文件；上游 `docs/rdf-fuseki-image-release.md`：
  “This repository no longer builds a Fuseki image”，钉住 `openmetadata/fuseki:6.2.0-91a23ac`（index digest
  `sha256:f1ea04940de6665b111c10a673d5aec0543034b7d65216391bab38a96b666aa2`），镜像在 `open-metadata/jena` 仓库构建。
  现有 `build.sh fuseki`、`.github/workflows/cloud-images.yml` 的 Fuseki 步骤、`tools/up.sh:105,111` 在 2.1.1 下都会失败。
- **新镜像的运行要求**（上游 `docs/rdf-production-setup.md`）：环境变量 `ADMIN_PASSWORD`、
  `FUSEKI_DATASETS=openmetadata,openmetadata_a,openmetadata_b`、`FUSEKI_UNION_DEFAULT_GRAPH=true`、查询与更新超时、
  `OPENMETADATA_EXTENSION_ENABLED=true`、`JVM_ARGS`；数据卷挂到 `/fuseki`。旧变量 `FUSEKI_ADMIN_PASSWORD` 不再识别（容器启动即退出）；
  没有 union default graph 时 RDF 索引无法运行（`S/.../FusekiWriteCapabilities.java:30-32`）。
- **Decision（负责人 2026-12-15 确认）**：采用上游发布镜像，**按 digest 锁定**，`component.yaml` 的 `source` 改为 `official`，与 OpenSearch
  等官方镜像组件同样处理（SBOM、许可与漏洞扫描、纳入离线包）；Fuseki 数据卷新建为空，升级后用 RdfIndexApp 重建（R9）。
- **Rationale**：Fuseki 不再属于 OM 仓库，ADR-0011 “从织境维护的 OM 仓库构建”已无对象；织境不改 Fuseki，自建只增加流水线负担。
  RDF 数据可由 OM 全量重建，不需要迁移旧卷。
- **Alternatives**：从 `open-metadata/jena` 的 `release/6.2.0@91a23ac4` 自建——供应链更可控，但要新增构建流水线；保留旧自建镜像——
  不满足新环境变量与 union graph 要求，不采用。
- **实测结论**：上游发布镜像不保证带 `wget`，冒烟改由集群内 curl 探测 `/$/ping`（云端通过）。lite 环境内存（limits 896Mi）
  未实测：开发机没有 Docker 与 kind（见 R13），列为已知限制。
- **文档**：ADR-0011 补记 Fuseki 镜像来源变化。

## R6 OM Chart 与服务端配置

- Chart 2.0.3 → 2.1.1：新增 `podLabels`、secretsManager `kubernetes` 选项、omjobOperator 调度项、argoWorkflows customConfig；织境 values 用到的
  键没有改名或删除；迁移初始化容器、探针模板未变。
- `conf/openmetadata.yaml` 新增 `configSource.security: ${SECURITY_CONFIG_SOURCE:-AUTO}`（界面改过的安全设置优先）、RDF 推理与 SHACL
  （默认关闭或 REPORT）、credentialVerification 等，都有默认值；ES 连接池默认值调大；**无新的必填环境变量**。
- **Decision**：values 只改镜像标签与 Chart 版本；`SECURITY_CONFIG_SOURCE` 保持默认，升级后核对 Keycloak 配置是否生效【实测】。

## R7 数据库迁移

- **执行方式**：Chart 的初始化容器 `run-db-migrations` 执行 `openmetadata-ops.sh migrate`（Chart 2.1.1 `templates/deployment.yaml:43-50`，
  `_helpers.tpl:112-121`）。`migrate` 依次做系统数据迁移、Flowable 表结构升级、更新索引与模板、清理孤立索引、修正 secrets
  （`S/util/OpenMetadataOperations.java:1348-1376`）。服务启动时有未执行的迁移就拒绝启动（`S/OpenMetadataApplication.java:401-403`）。
  **没有降级命令，两个版本的 ops 都没有 backup / restore 命令。**
- **要跑的迁移**：`M/2.0.4` … `M/2.0.10`、`M/2.1.0` 有内容；`M/2.1.1` SQL 为空，只有一个 Java 步骤。改写数据的主要是 2.1.0：
  - 结构：`user_entity` 删 isBot 列后重建；Oracle 服务 scheme `oracle+cx_oracle` → `oracle+oracledb`；`DROP TABLE data_quality_dimension`；
    删除未发布的 ontology axiom。
  - 数据：context_memory `status` → `entityStatus`；metric 补 `entityStatus=Approved`；术语关系补 `relationshipId` 与 `relationshipTypeId`；
    删除各服务的 `sampleDataStorageConfig`；停用由应用定义创建的告警。
  - Java（`postgres/v210/Migration.java`）：术语关系设置转为 `relationship_type_entity`（OntologyMigration）；**entityReference 类自定义属性
    移到 `custom_property_reference`**；旧线程表改名为 `thread_entity_archived`；认证与 webhook 密钥加密。
- **对织境的影响**：`deploy/components/openmetadata/config/ontology-schema.yaml:31,35` 定义了 entityReference 类型的自定义属性，
  `tools/om_config.py:60-75` 写入了术语关系设置。两者都在迁移范围内，必须在升级后的清单比对中专门核对（R10）。
- **Decision**：迁移只能向前；回滚的唯一可靠方式是恢复升级前的数据库备份（R8）。

## R8 备份与回滚

- **现状**：PostgreSQL 由 CNPG 管理（Cluster `pg`，单实例），每个组件一个库（openmetadata、airflow、langfuse、bff、keycloak）；
  未配置 barman 或 ScheduledBackup；`tools/cloud/lifecycle.sh` 只做休眠。
- **Decision**：
  - 备份：升级前在 `pg` 主实例 Pod 内对 `openmetadata`、`airflow` 两个库执行 `pg_dump -Fc`，拷到开发机集群外的目录
    （不在仓库内，权限 600；备份内含 OM 加密后的连接凭证，不提交、不外传）。记录各镜像、Chart 版本与清单快照。
  - 回滚：OM、Airflow 缩到 0 → 重建 public schema 后 `pg_restore` 恢复两个库（`--clean` 按备份逐个删除时与新版本迁移改动过的约束、分区冲突，T035 实测）→ helmfile 切回 2.0.3 的 Chart 与镜像（含旧 Fuseki）→ 用 2.0.3 重建
    搜索索引与 RDF → 重新部署采集任务 → 清单比对。
  - OpenSearch、Fuseki 不备份，由 OM 重建（R9）。
  - **演练**：在云端环境上完整执行一次“备份 → 升级 → 回滚到 2.0.3 → 比对 → 再次升级”（spec SC-003）。
- **新增工具**：`tools/cloud/om_backup.sh`（backup / restore，入口 `make cloud-om-backup`、`make cloud-om-restore`；restore 须输入 yes 确认）。
- **待实测**：`pg-1` 内本地免密登录方式；恢复时 CNPG 的 Database 资源是否干扰；2.0.3 能否干净接管 2.1 留下的索引（若不能，回滚时先删索引）。
- **Alternatives**：CNPG `volumeSnapshot` 备份——DOKS 是否有 VolumeSnapshotClass【未核实】，且离线环境通用性差，不采用为主方案。

## R9 升级后的重建步骤

- 2.1.0 post 迁移（`M/2.1.0/postgres/postDataMigrationSQLScript.sql:43-68`）删除 SearchIndexingApplication 与 RdfIndexApp 的运行记录，
  并注明需要重跑一次搜索索引；64 个索引映射与 `indexMapping.json` 都有变化，新增 `relationshipType` 等索引。RDF 状态在 RdfIndexApp
  成功运行前一直是 REBUILDING。
- 采集编排：织境设置 `deployPipelinesConfig.enabled: false`，DAG 与生成配置在 airflow-dags PVC 上；升级后需要重新部署全部采集任务。
- **Decision**：升级流程在 OM 就绪后依次执行：
  1. `POST /v1/apps/trigger/SearchIndexingApplication`（全量）并等待完成；
  2. `POST /v1/apps/trigger/RdfIndexApp`（recreate）并等待完成；
  3. `POST /v1/services/ingestionPipelines/bulk/deploy` 重新部署全部采集任务；
  4. 手动触发一个已有采集任务，确认完成。
  封装为 `tools/om_upgrade_post.py`（在集群内工具箱运行，入口 `make cloud-om-post-upgrade`），每步记录耗时，写入升级说明（FR-017）。
- **Alternatives**：Chart 自带的 `cron-reindex` CronJob（默认挂起）——只覆盖搜索索引，不覆盖 RDF 与采集任务重新部署。

## R10 元数据清单快照与比对

- 仓库中没有现成的清单导出工具。可复用：`testdata/mockfactory/__main__.py` 的 `_om_token`、`om_import/writer.py` 的 transport、
  `tools/cloud/toolbox.sh` 的集群内运行方式。
- **Decision**：新增 `tools/om_inventory.py`：
  - `export`：按 data-model.md 的范围分页读取全量，按 FQN 排序输出 JSON 快照（格式见 `contracts/om-inventory.schema.json`）；
  - `compare`：比对两份快照，输出缺失、重复、新增三类差异，并对迁移改写的项目做专项核对（术语关系的类型、entityReference 类自定义属性的值）。
  - 入口 `make cloud-om-inventory`（集群内工具箱运行）。
- **比对规则（修订 spec FR-004 / SC-001 的口径）**：升级前已有的实体**不得缺失或重复**；升级后新增的实体只允许来自 OM 2.1.1 的
  种子数据（如新增的系统角色、策略、关系类型），并须在比对报告中逐项列出与说明。2.1 启动时 SeedDataGate 会补齐缺失的种子数据
  （post SQL :606 注释），“数量完全相等”不现实。
- 所用接口两版都存在：`GET /v1/system/version`、`/v1/system/entities/count`、`/v1/services/databaseServices`、`/v1/databases`、
  `/v1/databaseSchemas`、`/v1/tables?fields=columns`、`/v1/glossaries`、`/v1/glossaryTerms?fields=extension,relatedTerms`、
  `/v1/classifications`、`/v1/tags`、`/v1/users`、`/v1/teams`、`/v1/roles`、`/v1/policies`、`/v1/bots`、`/v1/services/ingestionPipelines`、
  `/v1/metadata/types/name/glossaryTerm?fields=customProperties`、`/v1/domains`。

## R11 织境调用 OM 的兼容性

逐项核对了 `services/bff`、`packages/py-core`、`apps/web`、`contracts/`、`tools/` 中对 OM 接口、字段、枚举与行为的假设。
不兼容或可能不兼容的项（C1–C4 为升级前源码核对；C1b、C1c、C5–C8 为 2026-12-15～16 云端升级实测发现）：

| # | 变化 | 证据 | 影响 | Decision |
| --- | --- | --- | --- | --- |
| C1 | **外部令牌受众检查**：非 OM 签发的令牌，`aud` 必须包含 OM 配置的 clientId，否则 401；2.0.3 不检查 | `S/security/ProviderTokenValidator.java:26,76-85`（2.0.3 无此类） | 令牌交换得到的令牌与 contexture-bff 服务账号令牌带 `aud=contexture-openmetadata`，可通过；**`contexture-provisioner` 客户端没有受众映射**（`deploy/components/keycloak/chart/templates/import-job.yaml:24-31`），`tools/om_config.py`、`tools/seed.py` 的 provisioner 令牌大概率被拒【实测】 | Keycloak 导入给 contexture-provisioner 加 `contexture-openmetadata` 受众映射；先补失败的集成测试 |
| C1b | **邮箱未验证的令牌被拒**（2026-12-15 云端升级实测发现，C1 修复后仍 401：`email 'service-account-contexture-provisioner@contexture.local' is not verified by the identity provider`）：令牌带 `email_verified=false` 时拒绝；缺省该声明则放行 | `S/security/SecurityUtil.java:299-318`（`validateEmailVerifiedClaim`） | Keycloak 服务账号无邮箱，令牌带 `email_verified=false`；OM 按主体域拼出邮箱后拒绝。测试用户已是 `emailVerified: true`，不受影响 | Keycloak 导入给 `service-account-contexture-provisioner` 设 `emailVerified: true`（导入任务名计入标记以重新导入）；本地手工创建的导入服务账号须在 Keycloak 中同样勾选“邮箱已验证”。云端 e2e 又发现 BFF 登录时以 `service-account-contexture-bff` 在 OM 建档同样被拒（织境无法登录），织境 realm 配置同样为它设 `emailVerified: true` |
| C1c | **managed-apis 的 `health-auth` 要求认证**（2026-12-15 云端升级实测：未带认证返回 `Authentication required to access this resource`） | `openmetadata-airflow-apis/.../routes/health_auth.py:52-55`（`requires_access_decorator`） | OM 自身以 Basic 认证调用（`AirflowRESTClient.java:195-201`），不受影响；织境 OM 冒烟测试原先不带认证 | 冒烟测试在 OM 容器内用 `AIRFLOW_USERNAME` / `AIRFLOW_PASSWORD` 做 Basic 认证 |
| C2 | **修改连接需重填密码**：调用者不是 admin 也不是 bot、连接目标（host、用户名、库等）变化、密码仍是掩码时，返回 400 | `S/secrets/masker/ConnectionSecretsGuard.java`（2.0.3 无此类） | 织境“编辑数据源”与“对已有数据源测试连接”允许以掩码保留密码（`contracts/openapi/bff.yaml` `ConnectionInput.password`） | 契约新增错误码（连接目标变化时须重新输入密码），BFF 映射 OM 的 400；契约测试、单测与 `om_fake` 先行；admin 与非 admin 各测一次 |
| C3 | **表与 Schema 返回继承标签**：上级标签以 `labelType=Derived` 合并进本级 tags | `S/jdbi3/DatabaseSchemaRepository`、`TableRepository` `setInheritedFields` 新增 `inheritTags` | `om_sources.py` 的 governance 视图（`_merge_tags`、`_tag_fqns`、`split_tags`）会把继承标签当作本级；PATCH 时可能把继承标签写回本级 | 读取时区分 Derived；PATCH 前过滤 Derived；单测先行，集群上核对【OM 对写入 Derived 的处理未核实】 |
| C4 | `query_filter` 不合法时由静默忽略改为 400 | `QueryFilterShape.requireQueryDsl` | BFF 自己构造 DSL，风险低 | 更新 `om_search.py:4` 注释；补单测确认现有 DSL 通过 |
| C5 | **managed-apis 部署采集任务时在 api-server 进程内解析 DAG**（2026-12-15 云端集成测试实测：新建数据源时部署失败 `Failed to deploy pipeline ... due to [null]`，api-server `OOMKilled`） | `openmetadata-airflow-apis/.../operations/deploy.py:141-203`（`DagBag.process_file`，Airflow 3 下再同步等待 DAG 注册最多 60 秒） | api-server 空闲约 530 MiB，部署一次即超过原 1Gi 上限；重启期间 OM 部署 / 触发报 ConnectException | api-server 内存 requests 1Gi、limits 3Gi（放宽到 2Gi 时连续部署峰值约 2 GiB，含页缓存） |
| C6 | `/search/entityTypeCounts` 的聚合名由 `sterms#entityType` 改为 `entityType`（2026-12-15 实测；`/search/query` 仍带 `sterms#` 前缀） | 云端实测 | BFF 自 006 起两种键名都接受（`om_search.py:492`），`tools/om_inventory.py` 同样；只有夹具与一条直连 OM 的集群用例写死旧键名 | 夹具按 2.1.1 返回 `entityType`；集群用例两种键名都接受 |
| C7 | 搜索结果窗口超限（from + size > 10000）由 500 改为 400（2026-12-15 实测，消息同为 Result window is too large） | 云端实测 | BFF 先行返回 `search.window_exceeded`（422），不受影响 | 更新 006 的实测用例 |
| C8 | 搜索引擎堆：2.1.1 上游 compose 为 `-Xms1024m -Xmx1024m`，织境原为 512m（2026-12-16 云端 e2e 实测：与日志索引 `ctx-logs` 共用时 2.1.1 的搜索聚合触发 OpenSearch 断路器，返回 429 / 500，资产搜索超时） | `docker/docker-compose-quickstart/docker-compose.yml:45`、`docker/development/docker-compose.yml:53` | 资产搜索偶发失败 | base 堆改为 1g（requests 1536Mi、limits 2Gi）；lite 仍为 512m，列为已知限制 |

兼容项（两版一致或只有新增）：dataAsset 下 24 类实体（`indexMapping.json`）、搜索与聚合参数、`entityTypeCounts` 的计数（聚合名变化见 C6）、
采集任务全部接口与 `pipelineState` 枚举、5 类连接器的连接 schema 与测试连接步骤、32 个实体接口路径与字段、血缘、
`ontology.py` 用到的术语接口参数、`jwtPrincipalClaims`（已标过时但仍可用）。只需改版本注释：`contracts/openapi/bff.yaml:1306`、
`apps/web/src/features/sources/format.ts:213`、`om_sources.py:173,983`。

**需实测**：`hasProperty` 关系经 OntologyMigration 后读回的关系类型与方向；种子术语初始状态仍为 Approved（`initialEntityStatus`
规则变化）；登录建档流程（新增 TeamGrantAuthorizer）；`entityTypeCounts` 计数；Oracle 采集（scheme 改为 oracledb）。

## R12 OM 内置 MCP 服务

- 路径仍为 `/mcp`；2.1.1 新增 `McpAvailabilityFilter`：MCP 应用未安装或不活跃时返回 404；新增 `GET /v1/system/mcp/tools`；
  工具名是 2.0.3 的超集（原 15 个不变，新增 6 个）。
- **Decision**：FR-011 的检查脚本 `tools/om_mcp_check.py`：以测试用户经令牌交换取得的令牌连接 `/mcp`，执行 initialize、tools/list，
  再调用 `search_metadata` 做一次只读查询；入口并入 `make cloud-om-post-upgrade` 的最后一步。
- **实测结论（2026-12-15 云端，T033、T035）**：MCP 接受经 Keycloak 交换给 OM 受众的用户令牌；升级后 MCP 应用默认可用，
  admin1 列出 21 个工具并成功调用 `search_metadata`。回滚到 2.0.3 后同一检查列出 15 个工具，同样成功。

## R13 本地 kind 与离线包

- 开发机没有 Docker 与 kind。**Decision**：本地部署以 `tools/cloud/tests/render-compare.sh` 重新生成 `baseline/{local,lite}.yaml` 并检查差异、
  `make components-check`、`make patches-check` 验证；`tools/up.sh:105,111` 的 Fuseki 自建逻辑改为拉取锁定的官方镜像。
  离线包由 `tools/offline_package.py` 依据组件清单生成，组件清单更新后自动包含新镜像；本次只做清单生成检查，不打完整包【记入 acceptance.md】。

## R14 调研文档核对（FR-015）

- **Decision**：以《OM治理与上下文中心复刻调研》第 6.1 节的差异表为清单，逐项读 2.1.1 源码（菜单与路由、上下文中心与记忆、
  治理工作流、指标、术语结构、RDF、权限接口），在原文对应位置加“2.1.1 核对”结论与出处；《本体六要素存储与演进调研》核对术语、
  关系（关系类型实体化，R7、R11）、自定义属性（entityReference 改存独立表）、RDF 与 SHACL（2.1 新增 SHACL 校验与推理配置，R6）。
  两份文档的版本说明改为 2.1.1。本项只读源码，可与环境工作并行。

## R15 对外操作与执行环境

以下操作都需要负责人逐次确认后执行：
1. 在 `stephenhuo-code/OpenMetadata` 推送 `ctx/2.1.1` 发布分支（同步上游 tag）；
2. 推送本仓库特性分支并触发 `cloud-images` 流水线，构建 `2.1.1-ctx.1` 的 server 与 ingestion-airflow 镜像；
3. 启动云端集群；工作结束后停止并确认 DO 与 k8s 两侧节点数均为 0；
4. 升级云端环境与回滚演练（会改写云端 OM 数据库；有备份）。

DeepSeek 密钥失效不影响本特性（不调用大模型）。
