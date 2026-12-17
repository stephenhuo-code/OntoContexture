# Data Model：身份与组织对齐

**结论（宪法 VII）**：不新增持久化实体，不改 BFF 数据库。全部复用 Keycloak 的组织、realm 组、realm 角色和 OM 的团队、用户、团队成员关系。
本文只定义运行时的派生规则与同步范围。

## 输入：签名访问令牌中的声明（Keycloak → BFF）

| 声明 | 来源 | 用途 |
| --- | --- | --- |
| `sub` / `preferred_username` / `jti` / `azp` | 现有 | 用户标识、OM 用户名、审计 |
| `organization` | 请求作用域 `organization:<alias>` 时出现；默认映射器给出 alias 列表 `["demo-factory"]`，开启 id/属性选项时为以 alias 为键的对象（research E4 第 2 项） | 组织校验：两种形状都接受，判断 `alias` 是否在其中 |
| `groups` | `contexture.yaml` 中 `contexture-bff` 的组成员映射器，完整路径（research E1） | 计算应在的组织团队 |
| `realm_access.roles` | 现有 | 计算应在的职能团队 |

## 派生：应在的团队

```text
wanted_org   = { team_name(alias, p) for p in groups if valid(team_name(alias, p)) }   # contracts/team-name-derivation.md
wanted_func  = roles ∩ {admin, ai-engineer}                                         # 005 现状
scope(team)  = team.name startswith alias + "--"  or  team.name in {admin, ai-engineer}
```

## 同步（每次登录回调与会话刷新；组织校验通过后）

1. 用户在 OM 中不存在：`wanted_org ∪ wanted_func` 非空才建档（与 005 一致：无需入任何团队则不建档）。
2. 读取用户当前团队（`GET /users/name/{u}?fields=teams`）。
3. **加入**：对 `wanted_org ∪ wanted_func` 中用户尚未加入的团队，按名读取团队：
   - 404 → 跳过，审计 `team_missing`（仅组织团队；职能团队缺失沿用 005 报错 `auth.om_provision_failed`）；
   - `teamType != Group` → 跳过，审计 `team_not_group`；
   - 否则加入（JSON Patch，权限 team `EditUsers`，005 现有）。
4. **移出**：对用户当前团队中 `scope(team)` 为真且不在应在集合中的团队，移出（`DELETE /teams/{id}/users/{userId}`，同为 `EditUsers`）。范围外团队永不改动（FR-004）。
5. OM/Keycloak 不可用、写入失败 → 登录或刷新失败（005 语义，FR-007）。重复加入或移出按幂等处理（并发登录）。

## 组织校验状态

| 令牌 | 结果 |
| --- | --- |
| `organization` 含 `alias` | 通过 → 同步 |
| 缺少 `organization` 或不含 `alias` | 拒绝：回调 → `/auth/error?reason=not_member`；刷新 → 删除会话（沿用 `InvalidToken` 处理）。不建档，审计 `not_member` |

## 审计事件

见 [contracts/changes.md](contracts/changes.md)。

## 测试专用：示例组织成员关系

`tools/keycloak_test_org.py`（由 `tools/seed.py` 在测试环境调用）以已有的 `contexture-provisioner` 服务账号：
组织 `CTX_KEYCLOAK_ORGANIZATION` 不存在则创建，并把 `test-users.yaml` 中的测试账号加为成员；幂等，只增不删。
不预建 OM 团队、默认值或 Persona（另行特性）。
