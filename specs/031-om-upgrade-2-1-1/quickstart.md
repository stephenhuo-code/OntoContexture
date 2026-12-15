# Quickstart: OpenMetadata 升级到 2.1.1 的验证

在开发机上执行；云端命令都通过 `--kubeconfig ~/.kube/doks.yaml` 的 DOKS 集群运行。带 ⚠ 的步骤会改动云端环境或对外发布，执行前须负责人确认。

## 0. 前置

- 当前分支 `031-om-upgrade-2-1-1`，工作区已提交。
- ⚠ 织境 OM 仓库已推送 `ctx/2.1.1`；⚠ 已对本分支提交触发 `make cloud-images`，DOCR 中有 `openmetadata-server:2.1.1-ctx.1`、
  `openmetadata-ingestion-airflow:2.1.1-ctx.1`。
- ⚠ `make cloud-start`，`make cloud-status` 显示全部组件就绪。

## 1. 静态检查（不需要集群）

```bash
make components-check && make patches-check          # 版本三处一致、补丁登记为空
tools/cloud/tests/render-compare.sh                   # local / lite 基线与渲染结果一致（基线已按 2.1.1 更新）
make cloud-unit                                       # 云端工具脚本单测
make cloud-lint
```

预期：全部通过；渲染结果中不再出现 `2.0.3-ctx` 与 `openmetadata-fuseki:6.2.0-ctx.0`。

## 2. 升级前：快照与备份（仍为 2.0.3）

```bash
make cloud-om-inventory ACTION=export OUT=before.json   # 快照写到 $CTX_OM_BACKUP_DIR
make cloud-om-backup                                    # openmetadata、airflow 两库 pg_dump + manifest.json
```

预期：`manifest.json` 中 OM 版本为 2.0.3；两份 dump 的大小非 0、SHA-256 已记录。

## 3. ⚠ 升级

```bash
make cloud-om-fuseki-reset        # 输入 yes；两版 Fuseki 的数据布局不同，RDF 为派生数据，下一步后重建
make cloud-deploy VERSION=git-<本分支提交前 12 位>
make cloud-om-post-upgrade        # 搜索索引全量重建 → RDF 重建 → 重新部署全部采集任务 → 触发一个采集任务 → MCP 检查
```

预期：
- OM `run-db-migrations` 初始化容器成功退出；`GET /api/v1/system/version` 为 2.1.1；全部组件冒烟测试通过（含服务端与采集编排版本一致）。
- `cloud-om-post-upgrade` 每步输出耗时，全部成功；RDF 状态不再是 REBUILDING；MCP 检查列出工具并完成一次 `search_metadata`。

## 4. 比对与回归

```bash
make cloud-om-inventory ACTION=export OUT=after.json
make cloud-om-inventory ACTION=compare BEFORE=before.json AFTER=after.json
make cloud-dev-metadata           # 006 开发态元数据（cloud-e2e 前提）
make cloud-test DIFF_BASE=main    # 单元、契约、集成（-m cluster）与变更行覆盖率 ≥ 80%
make cloud-e2e                    # 004、005、006 端到端
```

预期：比对报告 `missing`、`duplicated` 为空，`changed` 只含已登记的迁移改写，`added` 全部标明来自种子数据；测试全部通过。

负责人抽查（SC-007）：按 `specs/005-source-metadata-ingestion/quickstart.md`、`specs/006-asset-search-summary/quickstart.md` 的验收步骤操作，
另外以非管理员测试用户修改一个数据源的主机端口而不重填密码，看到“连接信息已变化，请重新输入密码”的提示，且密码框获得焦点。

## 5. ⚠ 回滚演练（SC-003）

```bash
make cloud-om-restore DIR=<备份目录> # 输入 yes；只做：OM、Airflow 缩到 0 → pg_restore 恢复两库
make cloud-om-fuseki-reset                # 输入 yes；旧 Fuseki 不能沿用 2.1 的数据卷
git worktree add ../ctx-rollback-203 main # main 上是 2.0.3 的部署配置（含旧 Fuseki），只用于回滚，不提交
CTX_CLOUD_ENV_FILE=$PWD/.env.cloud make -C ../ctx-rollback-203 cloud-deploy  # .env.cloud 不入库，工作树中没有；切回 2.0.3 的 Chart 与镜像
make cloud-om-post-upgrade                # 在 2.0.3 上重建搜索索引与 RDF、重新部署采集任务（如 2.0.3 无法接管 2.1 的索引，先删索引再重建）
git worktree remove ../ctx-rollback-203
make cloud-om-inventory ACTION=export OUT=rollback.json
make cloud-om-inventory ACTION=compare BEFORE=before.json AFTER=rollback.json
```

预期：OM 版本为 2.0.3，比对结果四类差异全部为空。随后重复第 3、4 步再次升级到 2.1.1。

## 6. ⚠ 收尾

```bash
make cloud-stop CONFIRM=yes
kubectl --kubeconfig ~/.kube/doks.yaml get nodes        # 0 个节点
doctl kubernetes cluster node-pool list <集群>           # 各池节点数为 0
```

结果、耗时、未能执行的项目（本地 kind 实际运行、完整离线包）如实写入 `acceptance.md`。
