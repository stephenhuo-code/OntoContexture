# Quickstart：验证身份与组织对齐

前置：`uv sync --all-packages`；集成测试需要 Docker（Testcontainers）；云端验证需向主协调会话预约集群。

## 0. 部署前置（管理员手工，另行初始化特性交付前）

部署本特性前，管理员在 Keycloak realm 中确认：

1. realm 已开启 Organizations，且存在别名等于 `CTX_KEYCLOAK_ORGANIZATION` 的组织。测试环境（含新建的 kind / lite）由 `make seed` / `make cloud-seed` 处理：realm 未开启 Organizations 时先开启，再建组织并加入测试账号（`tools/keycloak_test_org.py`，测试专用；PR #5 评审修正）。客户环境由管理员开启并建组织。
2. `organization` 客户端作用域可被 `contexture-bff` 请求：Keycloak 26.8.0 默认把它设为 `contexture-bff` 的可选作用域（research E4 第 2 项）；如被移除，需在客户端的 Client scopes 中加回为 Optional。
3. 需要同步成员的 OM 团队已按 [contracts/team-name-derivation.md](contracts/team-name-derivation.md) 预建。

未满足第 1、2 项时，所有用户登录都会被拒绝（`not_member`）。

## 1. 本地自动化（无需集群）

```bash
uv run pytest services/bff/tests/unit -k "identity or om_user_sync or organization"   # 派生规则、组织校验、同步范围
uv run pytest services/bff/tests/contract                                              # reason=not_member、审计 schema
make lint
```

预期：全部通过；新增与修改行覆盖率不低于 80%（`make test`）。

## 2. 集成测试（需云端工具箱：临时 Keycloak 用 Testcontainers；OM 侧用集群共享 OM）

```bash
uv run pytest services/bff/tests/integration/test_auth_flow.py            # 临时 Keycloak 26.8.0
uv run pytest -m cluster services/bff/tests/integration/test_identity_sync_cluster.py   # 集群 OM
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
