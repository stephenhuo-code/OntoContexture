# OpenMetadata 升级说明

适用：织境 OM 从 2.0.3 原地升级到 2.1.1（特性 031），以及之后同类的 OM 补丁 / 次版本升级。
依据：`specs/031-om-upgrade-2-1-1/`（spec、research、quickstart），2026-12-15 在 DOKS 云端环境实测。

OM 的数据库迁移**只能向前**：升级后无法在原库上降级，回滚只能“恢复升级前的备份 + 部署旧版本”。所以备份是升级的第一步，不是可选项。

## 1. 步骤与实测耗时

下表命令在开发机仓库根目录执行（云端命令经 `--kubeconfig ~/.kube/doks.yaml` 作用于 DOKS 集群）。
实测环境：OM 元数据约 200 条（4 个数据源、42 张表、9 个术语、20 个用户），1 个采集任务。

| # | 步骤 | 命令 | 实测耗时 |
| --- | --- | --- | --- |
| 1 | 升级前清单快照 | `make cloud-om-inventory ACTION=export OUT=before.json` | 约 1 分钟（含工具箱准备） |
| 2 | 备份 OM 与 Airflow 两库 | `make cloud-om-backup` | 4 秒（openmetadata 12.6 MB、airflow 0.3 MB） |
| 3 | 清空 Fuseki 数据卷（须输入 yes） | `make cloud-om-fuseki-reset` | 不到 1 分钟 |
| 4 | 部署新版本（含数据库迁移） | `make cloud-deploy VERSION=<镜像标签>` | 6～10 分钟；其中迁移 50～63 秒（2.0.3 → 2.1.0 → 2.1.1） |
| 5 | 升级后重建 | `make cloud-om-post-upgrade` | 约 2～2.5 分钟（不含首次工具箱准备）：搜索索引全量重建 50～60 秒、RDF 重建 20 秒、重新部署采集任务 4 秒、触发一次采集 30～52 秒、MCP 检查 |
| 6 | 升级后清单快照与比对 | `make cloud-om-inventory ACTION=export OUT=after.json`<br>`make cloud-om-inventory ACTION=compare BEFORE=before.json AFTER=after.json` | 约 1 分钟 |
| 7 | 回归 | `make cloud-dev-metadata`、`make cloud-test DIFF_BASE=main`、`make cloud-e2e` | 见 031 `acceptance.md` |

说明：

- 快照与备份默认写到 `~/.cache/contexture/om-backups/<UTC 时间>/`（目录 700、文件 600），可用 `CTX_OM_BACKUP_DIR` 改位置；
  `manifest.json` 记录 OM 镜像、Chart 与每个备份文件的 SHA-256。备份含连接凭证的密文，不要放进仓库或共享目录。
- 第 5 步按顺序执行，任一步失败即停止并以非 0 退出：搜索索引 → RDF → 采集任务重新部署 → 触发一个元数据采集并等待完成 → MCP 检查。
- 第 6 步的比对报告分四类：缺失、重复、变化（已登记的迁移改写单列）、新增。缺失、重复、未登记的变化须为空；
  新增须能对应到新版本的种子数据。2.1.1 实测新增 6 条，均为上游种子：角色 OntologyAuthor / OntologyReviewer 及其策略，
  RdfInferenceApp 安装时创建的机器人 `RdfInferenceAppBot` 与对应用户。
- 第 7 步的 `make cloud-dev-metadata` 在升级后第一次执行会报告“更新”若干条（实测 19 条，OM 对首次写入做字段规范化），
  第二次执行为 0 条更新；不是数据变化。

## 2. 回滚

```bash
make cloud-om-restore DIR=<备份目录>         # 输入 yes：OM、Airflow 缩到 0 → 校验 SHA-256 → pg_restore 恢复两库
make cloud-om-fuseki-reset                    # 输入 yes：旧版 Fuseki 不能沿用新版的数据卷
git worktree add ../ctx-rollback main         # 旧版本的部署配置，只用于回滚，不提交
CTX_CLOUD_ENV_FILE=$PWD/.env.cloud make -C ../ctx-rollback cloud-deploy   # .env.cloud 不入库，须指定
make cloud-om-post-upgrade                    # 在旧版本上重建索引与 RDF、重新部署采集任务
git worktree remove ../ctx-rollback
make cloud-om-inventory ACTION=export OUT=rollback.json
make cloud-om-inventory ACTION=compare BEFORE=before.json AFTER=rollback.json   # 四类差异须全部为空
```

回滚实测耗时见第 4 节。

## 3. 已知坑

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| 升级后 `tools/om_config.py`、`make seed` 等工具 401：`Token audience ... does not include a client configured for this deployment` | 2.1 起 OM 校验外部令牌的 `aud` 必须包含 OM 的 OIDC clientId（`ProviderTokenValidator`） | Keycloak 导入给 `contexture-provisioner` 加 `contexture-openmetadata` 受众映射（031 已加，云端随导入生效） |
| 加了受众映射后仍 401：`email '...' is not verified by the identity provider` | 2.1 起令牌带 `email_verified=false` 即拒绝；Keycloak 服务账号没有邮箱，令牌恰好带 false | 导入给 `service-account-contexture-provisioner` 设 `emailVerified: true`（031 已加）。**本地**的导入服务账号由负责人手工创建，须在 Keycloak 中同样勾选“邮箱已验证” |
| 升级后织境登录失败，BFF 日志“登录回调处理失败”，OM `/users/name/...` 401 | 同上：BFF 以 `service-account-contexture-bff` 在 OM 建档用户 | 织境 realm 配置为该服务账号设 `emailVerified: true`（031 已加） |
| OM 冒烟测试“OM → Airflow”一项失败，Airflow 返回 `Authentication required to access this resource` | 2.1.1 的 managed-apis 对 `health-auth` 要求认证 | 冒烟测试与 OM 一样用 Basic 认证（031 已改）；OM 本身不受影响 |
| 部署后 Fuseki 起不来或 RDF 一直重建 | 2.1 起改用上游发布的 Fuseki 镜像，数据目录布局与挂载路径不同，旧数据卷不能沿用 | 升级、回滚部署前都执行 `make cloud-om-fuseki-reset`；RDF 是派生数据，第 5 步重建 |
| 非管理员修改数据源的主机 / 端口 / 用户名 / 库后保存或测试连接，提示“连接信息已变化，请重新输入密码” | 2.1 起连接目标变化时不再接受掩码密码（`ConnectionSecretsGuard`） | 预期行为：重新输入密码即可；管理员与机器人不受此限 |
| 表与 Schema 的标签里出现上级（服务、库）的标签 | 2.1 起读取时合并上级标签，`labelType=Derived` | 织境治理视图已区分继承标签，保存时不写回本级 |
| 自定义 `query_filter` 返回 400 | 2.1 起不合法的查询 DSL 不再静默忽略 | 织境自己构造 DSL，已逐项核对通过 |
| 新建数据源时报 `Failed to deploy pipeline ... due to [null]`，Airflow api-server 反复重启（`OOMKilled`） | 2.1.1 的 managed-apis 部署采集任务时在 api-server 进程内解析 DAG，空闲约 530 MiB，部署一次即超过原 1Gi 上限 | api-server 内存 requests 1Gi、limits 3Gi（031 已改）；重启期间 OM 删除采集任务会留下孤立 DAG 文件，冒烟测试会报“首轮遗留 DAG”，按名称删除 dags 卷中对应的 `.py` 与 `generated_configs/*.json` |
| 恢复时 `pg_restore` 报约束已存在或不能删除继承约束 | 新版本迁移改动过的约束与分区与备份不一致，`pg_restore --clean` 按备份逐个删除时失败 | `make cloud-om-restore` 已改为先重建 public schema 再恢复（031 T035） |
| 回滚后旧版本 OM 报错（如角色列表 JSON 解析失败），库里又出现新版本的表与种子数据 | 部署时启停逻辑把 OM 的 `cron-reindex` 定时任务从默认暂停改为运行；回滚部署更新它之前，它以新版本镜像运行 `openmetadata-ops.sh reindex`，把刚恢复的库再次迁移 | 启停只恢复由停止操作暂停的定时任务（031 已改）；若已发生，重新执行第 2 节的恢复与部署 |
| `make cloud-om-post-upgrade` 某步“秒完成” | OM 的应用运行状态接口忽略 `startTs`，返回上一次运行 | 工具已改为按运行的 timestamp 等待本次触发的运行（031 T035） |
| 空库全新部署后冒烟“OM → airflow”失败，Airflow 中没有 `openmetadata` 账号 | 不用 Helm 钩子时建用户任务与迁移任务并行，空库上先于建表执行失败，原脚本又以 `\|\| true` 吞掉失败 | 建用户任务先 `airflow db check-migrations` 等待迁移（031 已改）；旧环境可重跑建用户任务 |
| 清空 OM 数据库后搜索结果里出现已不存在的资产 | OpenSearch 中仍有旧索引文档 | `make cloud-om-post-upgrade`（搜索索引以 recreate 方式全量重建）；无采集任务时最后一步“找不到采集任务”可忽略 |
| 想在原库上直接切回旧版本 | 迁移只能向前，旧版本不认新表结构 | 只能按第 2 节从备份恢复 |

## 4. 回滚演练实测（2026-12-15，DOKS）

| 步骤 | 命令 | 实测耗时 | 结果 |
| --- | --- | --- | --- |
| 恢复两库 | `make cloud-om-restore DIR=…/20261215T111121Z` | 42 秒（含 OM、Airflow 缩到 0） | 成功（首次用 `pg_restore --clean` 失败，改为先重建 schema，见第 3 节） |
| 清空 Fuseki 数据卷 | `make cloud-om-fuseki-reset` | 2 秒 | 成功 |
| 部署 2.0.3 | 在 `main` 的工作树执行 `cloud-deploy` | 约 12 分钟 | 全部冒烟测试通过，OM 版本 2.0.3 |
| 在 2.0.3 上重建 | `make cloud-om-post-upgrade` | 约 1.5 分钟 | 成功；MCP 为 2.0.3 的 15 个工具 |
| 比对 | `ACTION=compare BEFORE=before.json AFTER=rollback.json` | — | 缺失、重复、变化、新增均为 0 |
| 再次升级到 2.1.1 | 第 1 节第 2–6 步 | 部署约 10 分钟（迁移 50 秒）、重建约 2 分钟 | 比对通过（新增同为 6 条种子数据） |

第一次回滚尝试暴露了第 3 节中“恢复方式”“定时任务”两个问题，修正后重新恢复并部署，以上为修正后的结果。
