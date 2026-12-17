# 044 身份与组织对齐：验收文档

范围：spec US1–US3（组团队成员同步、组织校验、两页登录适配）。组织、组、团队与领域的正式初始化属于另立的初始化特性，不在本次验收范围（spec Out of Scope）。

## 1. 前置条件

| # | 条件 | 如何确认 |
| --- | --- | --- |
| P1 | 本分支已部署到验收环境（BFF、web、Keycloak 导入） | `kubectl -n contexture get deploy contexture-bff -o jsonpath='{.spec.template.spec.containers[0].image}'` 为本分支镜像 |
| P2 | BFF 已设置组织别名 | `kubectl -n contexture get deploy contexture-bff -o jsonpath='{.spec.template.spec.containers[0].env}' \| grep -o 'CTX_KEYCLOAK_ORGANIZATION[^}]*'` 显示 `demo-factory` |
| P3 | 部署前置（quickstart 第 0 节）：realm 已开启 Organizations，`demo-factory` 组织存在，`contexture-bff` 客户端可请求 `organization` 作用域 | 共享环境已于 2026-12-16 手工开启（research R8） |
| P4 | 已执行 `make cloud-seed`（realm 未开启 Organizations 时会先开启，PR #5 评审修正；共享环境已开启，不写）：测试账号 admin1、engineer1、user1 是 `demo-factory` 成员，`outsider1` 不是 | 输出含“Keycloak：组织 demo-factory（测试专用）……” |
| P5 | OM 中组织根团队 `demo-factory`（BusinessUnit）已于 2026-12-17 建立（第 4.4 节）；步骤 2–4 需要的组织团队须由管理员在其下预建（团队名规则见 `contracts/team-name-derivation.md`），未预建时步骤 2 只能看到职能团队 | OM 界面“设置 → 团队” |

## 2. 登录失败页文案（FR-009，负责人 2026-12-17 已确认）

- 标题：**无法登录织境**
- 说明：**你的账号不属于本部署的组织，请联系企业管理员。**
- 按钮：保留“重新登录”“返回首页”。

## 3. 验收步骤

| # | 操作 | 预期结果 | 对应 |
| --- | --- | --- | --- |
| 1 | 以 `engineer1` / `engineer1` 登录织境（登录页先输用户名，再输密码） | 两页都显示织境登录主题；登录后进入首页 | US2 场景 1、US3、SC-005 |
| 2 | 在 OM 中查看用户 `engineer1` 的团队 | 含职能团队 `ai-engineer`；如管理员已为其 Keycloak 组预建团队（团队名规则见 `contracts/team-name-derivation.md`），也含对应组织团队 | US1 场景 1、SC-001 |
| 3 | 在 Keycloak 中把 `engineer1` 换到另一个已有对应团队的组，退出织境后重新登录 | OM 中旧组团队移除、新组团队加入；`ai-engineer` 不变 | US1 场景 2、SC-002 |
| 4 | 把 `engineer1` 加入一个 OM 中**没有**对应团队的组，再登录 | 登录成功；BFF 审计中有一条 `reason` 为 `team_missing` 的记录：`kubectl -n contexture logs deploy/contexture-bff --since=10m \| grep '"team_missing"'` | US1 场景 4、SC-004 |
| 5 | 在 OM 中把 `engineer1` 手工加入一个不以 `demo-factory--` 开头、也不是 `admin` / `ai-engineer` 的团队，再登录 | 该团队成员关系保持不变 | US1 场景 5、SC-006 |
| 6 | 以 `outsider1` / `outsider1` 登录 | 停在登录失败页，显示第 2 节文案；OM 中没有用户 `outsider1` | US2 场景 2、SC-003 |
| 7 | 用 `engineer1` 登录后，在 Keycloak 中把它移出 `demo-factory` 组织；等待约 5 分钟（访问令牌过期）后刷新织境页面 | 会话结束，回到登录页；再次登录被拒绝（第 6 步同样的提示）。验收后用 `make cloud-seed` 恢复成员关系 | US2 场景 4、FR-011 |
| 8 | 步骤 6、7 后查 BFF 审计：`kubectl -n contexture logs deploy/contexture-bff --since=15m \| grep '"not_member"'` | 每次拒绝各有一条 `decision` 为 `deny` 的记录 | FR-009 |

US2 场景 3（同时属于多个组织）：共享环境只有一个组织，由单元测试 `test_auth_identity.py::test_callback_accepts_both_claim_shapes` 覆盖（令牌同时含其他组织时正常登录）；只请求本组织时令牌不含其他组织（research E4 第 3 项）。

## 4. 开发方验证

### 4.1 改动前基线（T001，2026-12-17，起点提交 `8414097`）

| 检查 | 结果 |
| --- | --- |
| `services/bff` 单元 + 契约测试 | 369 passed |
| `uv run ruff check .`、`ruff format --check .` | 通过 |
| `uv run pyright` | 0 errors（579 warnings，均为既有） |
| `corepack pnpm lint`（eslint + prettier） | 通过 |

### 4.2 实现后本机验证（T038，2026-12-17）

| 检查 | 结果 |
| --- | --- |
| `uv run ruff check .`、`ruff format --check .` | 通过 |
| `uv run pyright` | 0 errors（587 warnings；本特性未新增 warning，新增文件为 0 warning 或与既有同类） |
| `corepack pnpm lint`（eslint + prettier） | 通过 |
| `uv run pytest --cov`（即 `make test`，默认排除 `-m cluster`） | 685 passed；33 errors 均为本机没有 Docker（`FileNotFoundError` 连接 Docker 套接字）的 `-m integration` 用例：keycloak `test_realm.py` 10、bff `test_auth_flow.py` 18、testdata 集成 5 |
| 其中 `services/bff` 单元 + 契约测试 | 440 passed（基线 369） |
| `corepack pnpm --filter @contexture/web test:coverage` | 24 个文件 150 passed |
| `corepack pnpm --filter @contexture/ui test:coverage` | 24 passed |
| `tools.coverage_gate --base main`（新增与修改行覆盖率，门禁 80%） | 187/200（93.50%） |
| `tools/cloud/tests/render-compare.sh` | 通过（基线已按规则单独提交重新生成：`groups-full-path` 映射器、`outsider1`） |

说明：开发机 PATH 中没有 `pnpm`，`make lint` 的最后一步用 `corepack pnpm lint` 替代执行，结论相同。开发机没有 Docker，Testcontainers 集成测试（`-m integration`）与集群测试（`-m cluster`）在本机跳过，留待验收窗口。

### 4.3 待验收窗口运行（☁，T039）

| 测试 | 内容 |
| --- | --- |
| `services/bff/tests/integration/test_auth_flow.py`（Testcontainers，临时 Keycloak 26.8.0） | 成员令牌只含本部署组织、刷新后仍含组织（R13 待实测）；非成员 `not_member`；移出组织后下一次刷新结束会话；两页与单页登录；既有登录、刷新、角色矩阵用例在组织存在时仍通过 |
| `deploy/components/keycloak/tests/test_realm.py::test_login_token_has_full_group_paths` | 登录令牌 `groups` 为完整路径 |
| `services/bff/tests/integration/test_identity_sync_cluster.py`（`-m cluster`） | 组变化后 OM 团队成员随之变化、中文与空格团队名、缺团队跳过、范围外团队不动；`outsider1` 被拒绝且 OM 中不建档 |
| `make e2e` | 两页登录主题；`outsider1` 看到 `not_member` 提示；既有用例在两页登录下通过 |

### 4.4 验收窗口结果（T039，2026-12-17）

| 项 | 结果 |
| --- | --- |
| 部署 | 提交 `6e014c9c4882`，集群内构建（`tools/cloud/build.sh all`），镜像 `bff:ws-6e014c9c4882`、`web:ws-6e014c9c4882`；随后 `tools/cloud/deploy.sh`（沿用该稳定版本，同步 Keycloak 导入），冒烟全部通过；`CTX_KEYCLOAK_ORGANIZATION=demo-factory` |
| `cloud-seed` | 组织 `demo-factory` 已存在（新建 0），成员新增 admin1、engineer1、user1（3） |
| 第 0 步：OM 组织根 | 负责人 2026-12-17 在 044 会话批准；以 `experiments/t039_create_om_org_root.py` 建 `demo-factory`（BusinessUnit，上级 Organization，显示名“示例零部件厂”），登记见 research R8 |
| Testcontainers（工具箱内） | `test_realm.py` 10 passed（含 `groups` 完整路径）；`test_auth_flow.py` 18 passed——含成员令牌只带本部署组织、**刷新后令牌仍带组织（R13 待实测项已证实）**、非成员 `not_member`、移出组织后下一次刷新结束会话、两页与单页登录。首次运行 3 个新用例失败，原因是用例排在停启 Postgres 的故障用例之后（容器重启后映射端口变化），属测试顺序问题，已前移（提交 `654b367`）并重跑通过 |
| `-m cluster`（044） | `test_identity_sync_cluster.py` 2 passed：组变化后 OM 团队成员随之变化、中文与空格团队名按名读取正常、缺团队跳过、范围外团队不动；`outsider1` 被拒绝且 OM 中无档案 |
| e2e | Python 端到端 16 passed；浏览器端到端 27 passed、1 skipped、1 failed：sources US1（MES 首采）与“OM 不可用”用例并行时超时，属 030 A3 / 031 已登记的已知问题，单独重跑通过（1.1 分钟）。044 新增的两页登录主题与 `not_member` 用例通过。另手工运行了 `e2e:ui`（030 A1：云端无法运行，`cloud-e2e` 本就跳过），失败不计 |
| om-inventory 比对 | 240 → 241 条，唯一差异为新增团队 `demo-factory`；`t044-` 测试团队、测试用户与 e2e 测试服务均已清理 |
| realm 比对 | 全量快照（realm 设置、browser 流程、客户端、客户端作用域、默认作用域、组织、管理事件）前后一致；用户增加 `outsider1`（导入）；组织 `demo-factory` 成员由空变为 admin1、engineer1、user1；无残留组 |

## 5. 已知限制（spec Known Limitations）

- 成员关系只在登录与会话刷新时同步：从未登录的员工不在团队中；组或角色变更在下次登录或刷新前不反映到 OM。
- 新增或改名的组在 OM 中补建对应团队前被跳过，期间成员缺少该组带来的角色与 Persona。
- 组改名或删除后，旧团队不会自动删除，由管理员清理。
- 用户离开团队后，其残留的默认 Persona 仍可通过请求头切换并读取其上下文（research R5.11 P2）。
- 组织与 realm `organizationsEnabled` 在共享环境中仍是 2026-12-16 的手工改动（research R8），脚本化由另立的初始化特性完成；`tools/keycloak_test_org.py` 只为测试环境维护示例组织与测试账号成员关系。
- `not_member` 文案暂放 `apps/web/src/i18n/zh-CN.ts`；042 拆分 i18n 后需迁移（042 合入前同步清单）。
- 没有任何组的用户，令牌中可能不带 `groups` 声明，此时每次登录都会记一条 `groups_claim_missing` 审计与告警日志（行为上与空组一致：移出组织团队、保留职能团队）；令牌是否省略该声明待下次开窗实测（PR #5 独立评审）。
- 组织校验只在登录回调与会话刷新时进行；直接以 Bearer 令牌调用 BFF 时不校验组织（PR #5 独立评审）。
- 被以 `not_member` 拒绝的用户，其 Keycloak SSO 会话仍保留，BFF 不结束它（PR #5 独立评审）。

## 6. 验收记录

| 步骤 | 结果（通过 / 不通过） | 验收人 | 日期 | 备注 |
| --- | --- | --- | --- | --- |
| 1 | 通过 | stephenhuo-code | 2026-12-17 | |
| 2 | 通过 | stephenhuo-code | 2026-12-17 | |
| 3 | 通过 | stephenhuo-code | 2026-12-17 | |
| 4 | 通过 | stephenhuo-code | 2026-12-17 | |
| 5 | 通过 | stephenhuo-code | 2026-12-17 | |
| 6 | 通过 | stephenhuo-code | 2026-12-17 | |
| 7 | 通过 | stephenhuo-code | 2026-12-17 | |
| 8 | 通过 | stephenhuo-code | 2026-12-17 | |

**验收结论**：第 3 节步骤 1–8 全部通过，第 2 节文案确认。负责人 stephenhuo-code，2026-12-17。

## 7. 独立评审后的追加修正（PR #5，2026-12-17，验收签字之后）

| 项 | 修正 | 验证 |
| --- | --- | --- |
| 新建 kind / lite 环境 realm 未开启 Organizations，`make seed` 建组织失败，所有人登录 `not_member` | `tools/keycloak_test_org.py` 先确保 realm `organizationsEnabled=true`（幂等；共享环境已开启，不写），再建组织 | `tools/tests/test_keycloak_test_org.py` 新增用例（先红后绿）；共享环境下为空操作，未改变已验收行为 |
| 同一用户首次并发登录，后到请求建档得 409 被当作失败（`reason=internal`） | `om_users.py` 建档遇 409 时重读已有用户继续同步 | `test_om_user_sync.py::test_concurrent_first_login_409_rereads_existing_user`（先红后绿） |
| 评审指出的三项行为 | 只登记为已知限制（第 5 节），不改代码 | — |
