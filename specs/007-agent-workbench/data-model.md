# 007 数据模型

宪法 VII：**本特性不新增持久化实体或表。** 下表列出各概念的正本位置，以及织境侧的 DTO / 投影。

| 概念（spec Key Entities） | 正本 | 织境侧形态 | 说明 |
| --- | --- | --- | --- |
| 会话 Session | Omnigent（PostgreSQL `omnigent` 库） | DTO `AssistantSession` | 会话所有权与访问授权由 Omnigent 负责（research R1）；织境不保存副本 |
| 消息 Message | Omnigent 会话条目（items） | DTO `SessionItem`（原样透传 + 解析） | 条目 ID 稳定，作为去重键（R4） |
| 页面上下文 Page Context | 写在用户消息正文的前缀里（Omnigent） | DTO `PageContext`；由 BFF 拼装、BFF 与前端解析 | 不单独持久化（R5） |
| 来源引用 Source Reference | 由工具调用条目推导（`function_call` 的参数 + `function_call_output`） | 结果类型 `source` | 只列 Agent 实际调用过的资产与数据源 |
| 结果 Result | 工具输出文本（Omnigent） | `contracts/schemas/result-types.json` | 前端适配，不持久化（R12） |
| Agent | Omnigent 预登记的 Agent YAML（仓库配置）+ Keycloak 客户端 | — | `genius` / `contexture-agent-default`（R14） |
| 委托身份 | Keycloak 签发的短期令牌 | 只在内存中 | 不落盘（R6） |
| 数据源 / 角色规则 | 平台默认：Toolbox `tools.yaml`、网关 `config.yaml`（只含平台工具）；业务库：环境配置（测试环境在 `testdata/deploy/agent-data/`） | — | 配置即代码（FR-034 / FR-040）；分层见 contracts/agent-data-tools.md §0（宪法 VIII） |
| 数据库 MCP 服务 | OM `mcpService` / `mcpServer` | — | 复用 OM 原生 AI 治理实体（R10） |
| 查询审计记录 | 网关访问日志（正本）→ OM `mcpExecution`（同步） | 同步作业的映射 | 不建织境审计库（R10） |

## 页面上下文前缀（R5）

用户消息正文 = 前缀行 + 空行 + 用户文字。前缀格式固定，便于工作台阅读，也便于解析：

```
[页面上下文] <实体类型中文名> <显示名> · <FQN>
```

例如：`[页面上下文] 数据表 生产工单 · mock-mes.default.mes.work_order`

- 由 BFF 根据 `MessageInput.context` 生成。`entity_type` 只接受 OM 实体类型清单（沿用 006 的 `EntityType`），FQN 长度不超过 1024 个字符，且不能包含换行，否则返回 422 `agent.invalid_context`。
- 解析：只有消息第一行完全匹配上述格式时才识别为上下文；用户自己输入的同样文字一律放在第二行之后，不会被误识别。
- 没有附带上下文时不加前缀；助手显示「未附带页面上下文」。

## 状态与生命周期

- **助手前端状态**（只在内存中）：当前会话 ID、是否附带上下文、正在生成 / 已停止、连接状态（正常 / 重连中 / 不可用 / 登录过期），以及「已见条目 ID」集合（用于去重）。
- **资产页选中项**：提升到 `AssetsCriteriaProvider`，与搜索条件一起保留在内存中（FR-013、research F5）；页面刷新后不保留，与 006 一致。
- **切换账号 / 退出**：清空 react-query 缓存与上述状态（FR-015）。
- **委托令牌缓存**：放在凭证提供器的内存中，以（用户 `sub`、受众）为键，有效期不超过令牌本身的过期时间；主体令牌接口返回 401 时立即清除。
