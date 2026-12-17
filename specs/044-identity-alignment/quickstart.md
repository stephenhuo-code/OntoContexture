# Quickstart：验证身份与组织对齐

前置：`uv sync --all-packages`；集成测试需要 Docker（Testcontainers）；云端验证需向主协调会话预约集群。

## 1. 本地自动化（无需集群）

```bash
uv run pytest services/bff/tests/unit -k "identity or om_user_sync or organization"   # 派生规则、组织校验、同步范围
uv run pytest services/bff/tests/contract                                              # reason=not_member、审计 schema
make lint
```

预期：全部通过；新增与修改行覆盖率不低于 80%（`make test`）。

## 2. 集成测试（Testcontainers：临时 Keycloak 26.8.0 + 临时 OM 2.1.1）

```bash
uv run pytest services/bff/tests/integration -k "identity" 
```

覆盖：
- 已开启组织的 realm 两页登录（`tests/support/keycloak.py` `submit_login`）。
- 组织成员与非成员登录（FR-008~011）。
- 组团队的加入、移出、`team_missing`、`team_not_group`、范围外团队不变（FR-001~007）。
- 中文、空格名称按名读取（contracts/team-name-derivation.md 待实测项）。

测试自行准备组织、组与团队（FR-013），用后清理。

## 3. 云端 / kind 端到端（需集群）

```bash
make seed            # 或 make cloud-seed：测试模式下建立示例组织并加入测试账号
make e2e
```

预期：
- `engineer1` 等测试账号两页登录成功（SC-005）。
- 非组织成员账号登录后看到“不属于本部署组织”提示，OM 中没有为其建档（SC-003）。
- 按 quickstart 第 2 节同样的断言在共享环境复核团队成员关系。前提是另行特性或管理员已预建对应团队；未预建时只验证“跳过并审计”。

## 4. 审计核对

在 BFF 日志（`contexture_bff.audit`）中按 trace_id 查找 `action=login` 事件，核对 `reason` 与 `resource`（contracts/changes.md）。
