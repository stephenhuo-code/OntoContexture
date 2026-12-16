# 031 OpenMetadata 升级到 2.1.1：验收文档

- 分支：`031-om-upgrade-2-1-1`；合并方式：负责人 2026-12-15 决定本地合并到 `main`，不开 PR（C1）。
- 云端验证环境：DOKS（`~/.kube/doks.yaml`），2026-12-15 实测；部署镜像标签 `git-90d61a6c9a1a`，OM 镜像 `2.1.1-ctx.1`，Chart `openmetadata-2.1.1`。
- 升级操作的参照文档：[`docs/operations/OM升级说明.md`](../../docs/operations/OM升级说明.md)。

## 1. 前置条件

- 开发机已 `make cloud-start`，`make cloud-status` 全部就绪（验收结束后 `make cloud-stop CONFIRM=yes`，见第 8 节）。
- 云端环境当前为 2.1.1：已完成“升级 → 回滚演练 → 再次升级 → 空库全新部署 → 恢复原数据”，现有数据为恢复后的升级后数据。
- 测试用户：admin1 / engineer1 / business1（密码同用户名，仅测试环境）。

## 2. 预计用时

负责人抽查约 30 分钟（不含开集群约 15 分钟）。如要亲自重做升级或回滚演练，按升级说明第 1、2 节，各约 20–30 分钟。

## 3. 逐步验收（负责人）

### 3.1 版本与组件（US1、US3，FR-001、FR-012）

```bash
make cloud-status                       # 全部组件就绪
make ports                              # 或经云端域名访问 OM 界面
```

预期：OM 界面“关于”显示 2.1.1；`make cloud-deploy` 末尾的冒烟测试含“openmetadata 版本 2.1.1 OK”“OM → airflow OK”。

### 3.2 织境登录与数据资产（US2，SC-007）

1. 以 admin1 登录织境 → 数据资产：按表名（如 `work_order`）搜索，结果、高亮、来源与摘要正常；浏览树定位 Schema；进入表详情返回后保留条件。
2. 页头“数据源管理”→ 已有数据源列表正常；按 `specs/005-source-metadata-ingestion/quickstart.md` 的验收步骤新建一个 MES（MySQL）数据源，测试连接成功，运行一次采集成功。
3. 以 engineer1（非管理员）修改该数据源的主机端口而不重填密码，保存或测试时看到“连接信息已变化，请重新输入密码”，密码框获得焦点（FR-018）。

### 3.3 OM 中的元数据（US1，SC-001）

在 OM 界面查看本体对象、自定义属性、`ContextureSourcePolicy` 等织境配置仍在；搜索结果数量与升级前一致（种子数据新增见 5.1）。

### 3.4 文档（US4，SC-005、SC-006）

阅读 ADR-0011、`docs/architecture/platform-architecture.md` 的组件表、`docs/Phase1-特性列表与开发计划.md` 的 031 行，
以及两份调研文档中的“2.1.1 核对”标注；`docs/operations/OM升级说明.md`。

## 4. 与用户故事、成功标准的对应

| 成功标准 | 证据 | 结论 |
| --- | --- | --- |
| SC-001 元数据 100% 保留，新增可归因于种子数据 | 5.1 清单比对：升级、再次升级两次均缺失 0、重复 0、变化 0，新增 6 条全部为 2.1.1 种子 | 通过 |
| SC-002 已验收功能测试 100% 通过，变更行覆盖率 ≥ 80% | 5.2：单元、契约、集成全部通过，变更行覆盖率 90.91%；端到端各用例均已通过，整套并行运行时有 1 项受已有隔离问题影响、单独重跑通过 | 通过（附说明） |
| SC-003 回滚演练至少 1 次成功，恢复后与升级前 100% 一致 | 5.3：恢复 2.0.3 后比对四类差异全部为 0 | 通过 |
| SC-004 全新部署一次成功，冒烟全部通过，命令不变 | 5.4 | 通过（第一次暴露 Airflow 建用户竞态，修复后重做，见 5.4） |
| SC-005 调研文档受影响范围有核对结论与出处 | T042、T043 修订的两份调研文档 | 通过 |
| SC-006 仓库不再锁定 2.0.3 | `make components-check`、渲染基线；历史记录除外 | 通过 |
| SC-007 负责人抽查 | 第 3 节，待负责人签认 | 待验收 |

## 5. 自动化验证与云端实测记录

### 5.1 原地升级与清单比对（T031–T034）

| 步骤 | 实测 |
| --- | --- |
| 快照（2.0.3） | 192 条 |
| 备份 | 4 秒；openmetadata.dump 12,588,784 字节、airflow.dump 274,091 字节，SHA-256 记入 manifest |
| 清空 Fuseki 卷 | 2 秒 |
| 部署 2.1.1 | 6～10 分钟；数据库迁移 50～63 秒（2.0.3 → 2.1.0 → 2.1.1） |
| 升级后重建 | 约 2 分钟：搜索索引 50～60 秒、RDF 20 秒、部署采集任务 4 秒、触发采集 30～52 秒、MCP 检查 |
| 比对 | 198 条；缺失 0、重复 0、变化 0；新增 6：`users:rdfinferenceappbot`、`roles:OntologyAuthor`、`roles:OntologyReviewer`、`policies:OntologyAuthorPolicy`、`policies:OntologyReviewerPolicy`、`bots:RdfInferenceAppBot`，均为 2.1.1 种子数据 |
| MCP（FR-011） | admin1 经 Keycloak 令牌交换得到 OM 受众令牌，`/mcp` 列出 21 个工具，`search_metadata` 调用成功 |
| `make cloud-dev-metadata` 幂等 | 升级后首次 19 项更新（2.1.1 回写的默认字段），再次执行 0 项 |

### 5.2 回归测试（T034、T035、T045）

| 项目 | 结果 |
| --- | --- |
| `make lint`、`make cloud-lint` | ruff、ruff format、pyright（0 errors）、eslint 通过；prettier 只报负责人未跟踪的 `OntoContexture.code-workspace`（不属于本特性，未改动），因此命令退出码非 0 |
| `make cloud-unit` | 全部通过 |
| `make components-check`、`make patches-check` | 通过（补丁登记为空，FR-014） |
| `tools/cloud/tests/render-compare.sh` | local、lite 与基线一致；cloud 结构断言通过 |
| `make cloud-test DIFF_BASE=main` | pytest 627 passed（总覆盖率 90.19%），web 149 + 24 passed；变更行覆盖率 430/473（90.91%） |
| 集群集成测试（`-m cluster`，005/006 与 testdata） | 37 passed（再次升级后，21 分 51 秒；Airflow api-server 0 次重启） |
| `make cloud-e2e`（OpenSearch 堆调整后，恢复后的数据） | Python 端到端 16 passed；浏览器端到端 25 passed、1 skipped、1 failed：sources US1（首采）在 006 的“OM 不可用”用例把 OM 缩到 0 的同时运行而超时，单独重跑通过（1.5 分钟），属于已有的并行隔离问题（见第 7 节）。SC-003 性能：搜索 p95 1548 ms、筛选 p95 396 ms、翻页 p95 277 ms，环境失败 0 |

### 5.3 回滚演练（T035，SC-003）

| 步骤 | 实测 | 结果 |
| --- | --- | --- |
| 恢复两库 | 42 秒（含缩容） | 成功 |
| 清空 Fuseki 卷 | 2 秒 | 成功 |
| 部署 2.0.3（`main` 工作树） | 712 秒 | 冒烟全部通过 |
| 在 2.0.3 上重建 | 101 秒 | 成功；MCP 15 个工具 |
| 比对 `before.json` ↔ `rollback.json` | — | 缺失、重复、变化、新增均为 0 |
| 再次升级到 2.1.1 | 部署 612 秒、重建 131 秒 | 比对通过（新增同为 6 条种子数据） |

第一次回滚尝试失败，暴露两个问题（见第 6 节第 5、6 项），修正后重新恢复并部署，上表为修正后的结果。

### 5.4 空库全新部署（T036，SC-004）

负责人 2026-12-15 再次确认后执行。先备份当前 2.1.1 数据（`om-backups/20261215T221420Z`）并导出快照 `pre036.json`（198 条），
再清空 openmetadata、airflow 两库与 `airflow-dags`、`logs-airflow-triggerer-0`、`data-fuseki-0` 三个卷。

- 第一次：`make cloud-deploy` 790 秒，OM 初始配置全部新建，OM 版本 2.1.1；冒烟 “OM → airflow” 失败——Airflow 中没有 openmetadata 账号（第 6 节第 8 项）。修复后再次清空重做。
- 第二次：`make cloud-deploy` 914 秒，20 个组件冒烟全部通过，OM 版本 2.1.1；`make cloud-seed` 249 秒成功。命令与升级前相同。
- 空库上的端到端（附加检查）：先 `make cloud-dev-metadata`（新建 50 项）。Python 端到端 16 passed；浏览器端到端首次 1 项失败，
  原因是 OpenSearch 不在清空范围内，索引里仍有已删除实体的文档，搜索首条卡片指向不存在的表。以 `make cloud-om-post-upgrade`
  重建索引后 28 passed，剩余 1 项 SC-003 性能测试在整套并行运行时（同时进行采集类测试）超过 300 秒的用例上限；单独运行通过：
  搜索 p95 1692 ms、筛选 p95 309 ms、翻页 p95 242 ms，环境失败 0。
- 验证后恢复原数据：`make cloud-om-restore`（21 秒）→ 清空 Fuseki 卷 → `make cloud-deploy`（637 秒，冒烟全部通过）→
  `make cloud-om-post-upgrade`（全部成功，MCP 21 个工具）→ `make cloud-seed`（重写 BFF 的 OM 机器人令牌）。
  比对 `pre036.json` ↔ `post036.json`：198 条，缺失、重复、变化、新增均为 0。

## 6. 升级中发现并修复的问题

均先提交失败测试再修复（测试先行的提交顺序见 `git log main..031-om-upgrade-2-1-1`）。

| # | 现象 | 原因 | 修复 |
| --- | --- | --- | --- |
| 1 | 升级后导入任务 401 | 2.1 检查外部令牌受众须含 OM clientId（C1） | Keycloak 导入服务账号加 OM 受众 |
| 2 | 修复 1 后仍 401 | 2.1 拒绝 `email_verified=false` 的令牌（C1b） | 导入服务账号 `emailVerified: true` |
| 3 | 升级后织境登录失败（e2e） | 同 2：BFF 服务账号在 OM 建档被拒 | 织境 realm 配置为 `service-account-contexture-bff` 设 `emailVerified: true` |
| 4 | 冒烟 “OM → airflow” 失败 | managed-apis `health-auth` 要求认证（C1c） | 冒烟以 OM 容器内的 Airflow 账号 Basic 认证 |
| 5 | 新建数据源部署采集任务失败，api-server OOM | 2.1.1 managed-apis 在 api-server 进程内解析 DAG（C5） | api-server 内存 requests 1Gi、limits 3Gi |
| 6 | 恢复备份时 `pg_restore --clean` 失败 | 迁移改动过的约束、分区与备份冲突 | 恢复前重建 public schema |
| 7 | 回滚后 2.0.3 报错，库被再次迁移到 2.1 | 启动时启停逻辑恢复了全部 CronJob，含默认暂停的 OM `cron-reindex`（030 遗留缺陷） | 只恢复由停止操作暂停的 CronJob（以注解标记） |
| 8 | 空库部署后 OM 无法认证 Airflow | Airflow 建用户任务与迁移任务并行，空库上先于建表失败，又被 `\|\| true` 吞掉（005 遗留缺陷） | 先 `airflow db check-migrations` 等待迁移，失败不再吞掉 |
| 9 | 升级后重建某步“秒完成” | OM 应用状态接口忽略 `startTs`，返回上一次运行 | 以运行 timestamp 等待本次触发的运行 |
| 10 | 搜索计数聚合名、超窗口状态码变化（C6、C7） | 2.1.1 行为变化 | BFF 已兼容；更新测试夹具与断言 |
| 11 | 资产搜索偶发 429 / 500，SC-003 性能用例超时 | OpenSearch 堆 512m，2.1.1 的搜索聚合与日志索引 `ctx-logs`（约 736 万条）争用，触发断路器（C8） | 按 2.1.1 上游 compose 将堆提高到 1g（requests 1536Mi、limits 2Gi） |

## 7. 已知限制

- 本地 kind 未实际运行：开发机没有 Docker 与 kind，本地部署以渲染基线比对代替（research R13）；lite 环境 Fuseki 内存（limits 896Mi）未实测。
- 未打完整离线包：只核对离线清单中的镜像与 Chart 版本（FR-008）。
- 本地手工创建的导入服务账号须在 Keycloak 中勾选“邮箱已验证”（升级说明第 3 节）。
- Oracle 数据源未在云端测试（模拟源只有 MySQL）。
- 回滚到 2.0.3 时，部署期间 Airflow api-server 启动阶段重启 3 次后就绪（2.0.3 仍为 1Gi 配置），不影响结果。
- lite 环境 OpenSearch 仍为 512m 堆（lite.yaml 单独设置），低于 2.1.1 上游的 1g，未实测。
- 浏览器端到端的并行隔离：006 的“OM 不可用”用例与 005 的“OM 不可用”场景会把 OM 缩到 0，与其他 worker 上的采集类用例重叠时，后者偶发超时
  （本次 T045 一次：sources US1；更早一次：demo 第 1–2 步，单独重跑均通过）。这是 005 / 006 用例设计的已有问题，不在 031 范围内，建议后续把这类用例改为串行。
- 平台日志索引 `ctx-logs` 无保留期限，持续增长（本次约 2.2 GB），与 OM 共用 OpenSearch；建议后续特性设置保留策略。

## 8. 收尾（T047）

负责人要求“直接验证”，云端环境**保持运行**，供第 3 节抽查使用；T047 待负责人验收后执行：

```bash
make cloud-stop CONFIRM=yes
kubectl --kubeconfig ~/.kube/doks.yaml get nodes            # 期望：No resources found（0 个节点）
doctl kubernetes cluster node-pool list <集群>               # 期望：各池节点数为 0
```

清理（可选）：备份与快照在开发机 `~/.cache/contexture/om-backups/`、`~/.cache/contexture/om-031/`，不入库。

## 9. 验收记录

| 日期 | 验收人 | 范围 | 结果 | 备注 |
| --- | --- | --- | --- | --- |
|  |  | 第 3 节 |  |  |
