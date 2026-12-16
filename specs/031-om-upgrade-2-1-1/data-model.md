# Data Model: OpenMetadata 升级到 2.1.1

本特性不新增 OM 实体，也不新增织境的持久化数据（宪法 VII）。下面三类都是运维过程中的文件或配置，不进入任何数据库。

## 1. OM 版本锁定（配置，存在于仓库）

| 字段 | 位置 | 2.0.3 现值 | 2.1.1 目标值 |
| --- | --- | --- | --- |
| 上游 tag / 提交 | `third_party/openmetadata/UPSTREAM.yaml` `upstream.tag` / `commit` | `2.0.3-release` / `b76076bf…` | `2.1.1-release` / `69b4f4211cb35ae92d48a50c3f1d3da073520db7` |
| 发布分支 | `UPSTREAM.yaml` `mirror.release_branch`；`.gitmodules` `branch`；`PATCHES.md` 首段 | `ctx/2.0.3` | `ctx/2.1.1` |
| 子仓库锁定提交 | `third_party/openmetadata/src`（gitlink） | `ctx/2.0.3` 头 | `ctx/2.1.1` 头（= 上游 tag 提交） |
| 镜像版本 | `UPSTREAM.yaml` `image_version`；`deploy/components/{openmetadata,airflow}/component.yaml`、`values/base.yaml` | `2.0.3-ctx.1` | `2.1.1-ctx.1` |
| Chart 版本 | `deploy/helmfile.yaml.gotmpl`（openmetadata release） | `2.0.3` | `2.1.1` |
| Fuseki 镜像 | `deploy/components/fuseki/component.yaml` 等 | `contexture/openmetadata-fuseki:6.2.0-ctx.0`（self-built） | `openmetadata/fuseki:6.2.0-91a23ac@sha256:f1ea0494…`（official，research R5，负责人已确认） |

**一致性规则**：`make components-check` 与 `make patches-check` 通过；`UPSTREAM.yaml`、子仓库、组件清单三处版本一致；
补丁登记为空且与发布分支差异一致（发布分支 = 上游 tag）。

## 2. 元数据清单快照（JSON 文件，存在开发机集群外，不进仓库）

格式见 [contracts/om-inventory.schema.json](contracts/om-inventory.schema.json)。

| 字段 | 说明 |
| --- | --- |
| `om_version` | `GET /v1/system/version` 的 `version` |
| `taken_at` | 导出时间（ISO-8601） |
| `collections.<类别>` | 每类一个按 FQN 排序的数组；条目含 `fqn` 与该类的关键属性（下表） |

| 类别 | 来源接口 | 关键属性 |
| --- | --- | --- |
| `databaseServices` | `/v1/services/databaseServices` | `serviceType` |
| `databases` / `databaseSchemas` | `/v1/databases`、`/v1/databaseSchemas` | — |
| `tables` | `/v1/tables?fields=columns,tags` | 列名清单（有序）、本级标签（不含 `labelType=Derived`，research C3） |
| `glossaries` / `glossaryTerms` | `/v1/glossaries`、`/v1/glossaryTerms?fields=extension,relatedTerms` | `entityStatus`、自定义属性值（`extension`）、相关术语及关系类型 |
| `customProperties` | `/v1/metadata/types/name/glossaryTerm?fields=customProperties` | 属性名、类型 |
| `classifications` / `tags` | `/v1/classifications`、`/v1/tags` | — |
| `users` / `teams` / `roles` / `policies` / `bots` | 同名接口 | 用户的角色与团队 |
| `domains` | `/v1/domains` | — |
| `ingestionPipelines` | `/v1/services/ingestionPipelines` | `pipelineType`、所属服务、调度 |
| `searchCounts` | `GET /v1/search/entityTypeCounts?index=dataAsset&q=*`，再加 `glossary_term`、`tag` 等织境页面用到的索引 | 每条 `fqn` 为实体类型（如 `table`），`attrs.count` 为索引中的数量（FR-006） |

**比对规则**（spec FR-004、research R10）：
- 升级前已有的条目：按 `fqn` 匹配，不得缺失、不得重复；关键属性须一致，下列已知迁移改写除外，且须在报告中列出：
  术语关系补上关系类型标识、`entityReference` 类自定义属性改存独立表（值须一致）、Oracle 服务 scheme 改为 `oracle+oracledb`。
- 升级后新增的条目：只允许来自 OM 2.1.1 种子数据，报告逐项列出并标明来源类别。
- `searchCounts`：同一实体类型的数量须与升级前一致；不一致时计入 `changed` 并使比对失败，除非差额等于该类型在 `added` 中的种子数据条数。
- 输出：`missing`、`duplicated`、`changed`、`added` 四类差异；`missing`、`duplicated` 非空或 `changed` 中有未登记的改写时，比对失败（退出码非 0）。

## 3. 数据库备份（文件，存在开发机集群外，不进仓库）

| 字段 | 说明 |
| --- | --- |
| 目录 | `$CTX_OM_BACKUP_DIR/<时间戳>/`（默认在开发机持久卷，仓库外；权限 700，文件 600） |
| `openmetadata.dump`、`airflow.dump` | `pg_dump -Fc` 的输出 |
| `manifest.json` | 时间、OM 版本、各镜像标签与 Chart 版本、两个库的大小与 SHA-256、对应的清单快照文件名 |

**状态流转**：创建（升级前）→ 用于回滚演练（恢复）→ 升级验收通过后由负责人决定保留期限。备份含 OM 加密后的连接凭证，不提交、不外传。
