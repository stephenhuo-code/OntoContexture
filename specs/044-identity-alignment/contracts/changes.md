# 契约改动（向后兼容）

## `contracts/openapi/bff.yaml`

- `/bff/v1/auth/callback` 失败重定向的 `reason` 枚举新增 `not_member`：签名令牌中没有本部署组织（FR-009）。
  pattern 改为 `^/auth/error\?reason=(cancelled|invalid_response|unavailable|internal|not_member)(&|$)`。
- 会话刷新时组织校验不通过：沿用刷新失败的现有处理（`api/deps.py` 中 `InvalidToken` 分支：删除会话并返回现有的无效令牌响应），不新增错误码。用户重新登录时命中 `not_member`。

## `contracts/schemas/audit-event.json`（v1 内向后兼容）

- `resource.kind` 枚举新增 `team`。
- 新增可选顶层字段 `reason`（string）：机器可读的原因码。

044 写入的事件（`source_service=bff`，`action=login`）：

| 场景 | `resource` | `decision` | `reason` | `policy_refs` |
| --- | --- | --- | --- | --- |
| 组织校验拒绝（FR-009） | `{kind: api, ref: "organization:<alias>"}` | `deny` | `not_member` | `["organization:<alias>"]` |
| 组没有对应团队（FR-006） | `{kind: team, ref: "<组路径>"}` | — | `team_missing` | — |
| 对应团队不能放成员 | `{kind: team, ref: "<组路径>"}` | — | `team_not_group` | — |
| 组名派生不合法 | `{kind: team, ref: "<组路径>"}` | — | `invalid_group_name` | — |
| 令牌无 `groups` 声明 | `{kind: api, ref: "groups"}` | — | `groups_claim_missing` | — |

`token_id` 取令牌 `jti`，`user_id` 取 `sub`，`agent_id` 取 `azp`，`tenant_id` 取部署常量（与现有审计一致）。
FR-010：只请求 `organization:<alias>` 时令牌只含本组织（research E4 第 3 项），BFF 无从得知其他组织，因此不记录（spec 已更正，research R13）。
