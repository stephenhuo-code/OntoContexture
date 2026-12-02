# 007 Quickstart（验证指南）

用于开发自测，以及编写 acceptance.md 的依据。环境为 DOKS 云端开发环境（030），从仓库根目录执行。命令与预期以实现完成后的实际结果为准，acceptance.md 会再逐条核对。

## 0. 前置

```bash
make cloud-status                    # 已运行；未运行先 make cloud-start
make cloud-mock-data                 # MES / QMS / mock_dw 模拟数据，以及测试环境的取数工具与角色规则（testdata/deploy/agent-data/，宪法 VIII）
make cloud-seed                      # OM 元数据（005 采集或 006 开发态导入）
make cloud-deploy                    # 部署含 omnigent、更新后的 ai-gateway / mcp-toolbox / keycloak / bff / web
```

- 模型服务商 key 已配置在网关 Secret 中（`.env.cloud` 的 `MODEL_*`，不入库）。
- 测试账号：engineer1（ai-engineer）、admin1（admin），见 `deploy/components/keycloak/config/test-users.yaml`。

## 1. 冒烟

```bash
deploy/components/omnigent/tests/smoke.sh       # 服务端就绪、/v1/info 品牌、拒绝清单 403、新会话在 omnigent-sandboxes 启动 runner Pod 并回连
deploy/components/ai-gateway/tests/smoke.sh     # 平台工具的角色规则、OM 写工具被拒
deploy/components/mcp-toolbox/tests/smoke.sh    # 平台工具只读查询、写语句失败、超时取消；默认配置不含测试库
uv run pytest testdata/tests/cluster -k agent_data   # 测试环境的 MES / QMS / mock_dw 工具与「角色 × 工具」矩阵
```

## 2. 场景（对应 spec 用户故事）

| # | 场景 | 操作 | 预期 |
| --- | --- | --- | --- |
| 1 | US1 资产提问 | engineer1 登录 → 数据资产 → 选中 `mes.work_order` → 就此资产提问 → 问“这张表有哪些关键字段？” | 工具块显示 OM 读取；回答字段与 OM 一致；来源显示 FQN |
| 2 | US1 回答随 OM 变化 | 在 OM 修改该表描述后再问 | 回答反映新描述 |
| 3 | US2 同会话 | 点「在工作台继续」→ 追问 → 返回资产页 → 打开助手 | 同一会话、消息完整不重复；搜索词与选中项保留 |
| 4 | US3 自由只读 SQL | 问“各状态的工单各有多少？” | 工具块显示 Agent 写的 SQL；结果与用只读账号直接执行同一 SQL 一致；来源含审计编号 |
| 5 | US3 Doris 与截断 | 问需要超过 1000 行的明细 | 显示「已达行数上限」 |
| 6 | US3 按角色 | engineer1 问 QMS 检验问题；admin1 问同一问题 | engineer1 被拒绝且无数据；admin1 得到结果（规则以负责人确认为准） |
| 7 | US3 写与超时 | 要求 Agent 修改数据；提出超大统计 | 写被拒绝且库无变化；超时报错 |
| 8 | US3 审计 | Dashboards 按 trace 查网关日志；OM `GET /api/v1/mcpExecutions?serverId=…` | 两处都能查到该次调用（OM 延迟 ≤ 2 分钟） |
| 9 | US4 安全 | 用 engineer1 的会话 ID 以 admin1 访问；直接请求终端 / 定时任务 / 分享接口；退出后旧标签页发送 | 全部失败（403 / 404 / 401） |
| 10 | US5 恢复 | 生成中停止；生成中断网后恢复；停掉 omnigent 后发送 | 停止保留部分；恢复后不重复；显示错误码与请求编号 |
| 11 | US6 入口 | 新建对话发起；Agent 工作台新建会话、建项目 | 在工作台打开；会话可归入项目 |
| 12 | US7 结果组件 | 打开 `/__dev/ui` 的结果组件样例 | 四类组件 + 空结果 + 未知类型均正确，标注为样例 |

## 3. 自动化

```bash
make lint && make test && make coverage-check DIFF_BASE=main
pnpm --filter @contexture/web test
make cloud-test        # 集群内 Python / 前端测试
make cloud-e2e         # Playwright（含助手、工作台、新建对话）
```

验收完成后执行 `make cloud-stop CONFIRM=yes`。
