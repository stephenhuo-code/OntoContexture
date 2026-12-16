# 031 契约

| 契约 | 位置 | 变更 |
| --- | --- | --- |
| 元数据清单快照 | [om-inventory.schema.json](om-inventory.schema.json) | 新增（运维工具输出格式，非对外接口） |
| 织境 bff 接口 | `contracts/openapi/bff.yaml` | 0.3.0 → 0.3.1，**只增不改**：`PUT /sources/{id}` 与“对已有数据源测试连接”新增 400 错误码 `source.secret_required`——连接目标（主机端口、用户名、库）变化而密码仍为 `"*********"` 时返回（OM 2.1.1 `ConnectionSecretsGuard`，research C2）；`ConnectionInput.password` 的说明补充“仅在连接目标不变时可传掩码”。`x-source` 中的 OM 版本改为 2.1.1（24 类数据资产经核对未变，research R11） |
| 运维命令 | `Makefile` | 新增 `cloud-om-backup`、`cloud-om-restore`（须输入 yes）、`cloud-om-inventory`（`ACTION=export\|compare`）、`cloud-om-post-upgrade`、`cloud-om-fuseki-reset`（须输入 yes）；均不输出凭证值 |

前端：`apps/web` 的数据源编辑表单对 `source.secret_required` 显示“连接信息已变化，请重新输入密码”并聚焦密码框；
`packages/ts-api` 由契约重新生成。
