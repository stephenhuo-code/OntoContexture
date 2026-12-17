---
description: "044 身份与组织对齐的任务清单"
---

# Tasks: 身份与组织对齐

**Input**: `specs/044-identity-alignment/` 中的 plan.md、spec.md、research.md（R12、R13）、data-model.md、contracts/、quickstart.md

**Tests**: 宪法原则 I 要求测试先行。每个实现任务之前都有对应的失败测试任务，提交顺序须先测试后实现。

**运行环境**：
- 本机能跑单元、契约、lint、web 测试；开发机没有 Docker。
- 标 ☁ 的任务需要云端：Testcontainers 测试在工具箱里跑，`-m cluster` 测试和 e2e 用共享集群。
- ☁ 任务先写好代码、不运行，留到验收窗口向主协调会话预约集群后统一运行（主协调会话 2026-12-16 安排）。

**共享环境规则**：集群测试只建、改、删本特性的测试对象：
- Keycloak 组名和用户名以 `t044-` 开头。
- OM 团队名以 `demo-factory--t044-` 开头。

删除前按精确前缀列出核对，不按 ID 或通配符批量删除。

## Format: `[ID] [P?] [Story] Description`

- **[P]**：可并行（不同文件，不依赖未完成任务）
- **[Story]**：US1 = 团队成员同步；US2 = 组织校验；US3 = 两页登录适配（spec 中的编号）

---

## Phase 1: Setup

- [X] T001 核对基线：在 `services/bff` 运行 `uv run pytest tests/unit tests/contract -q`，在仓库根运行 `make lint`。把结果记到 `specs/044-identity-alignment/acceptance.md` 草稿的“开发方验证”一节，作为改动前基线（只记结论，不改代码）

---

## Phase 2: Foundational（各用户故事都依赖）

**目的**：配置项、派生规则、契约与审计事件，US1、US2 共用。

- [X] T002 [P] 写失败的契约测试，放在 `services/bff/tests/contract/test_session_contract.py`：
  - `/auth/error` 重定向的 `reason` 接受 `not_member`。
  - pattern 为 `^/auth/error\?reason=(cancelled|invalid_response|unavailable|internal|not_member)(&|$)`（contracts/changes.md）。
- [X] T003 [P] 写失败的契约测试，放在 `services/bff/tests/contract/test_audit_contract.py`：
  - 用 `contracts/schemas/audit-event.json` 校验 `resource.kind="team"`，以及带可选字符串字段 `reason` 的事件（`action=login`）。
  - 现有事件不带 `reason` 时仍然合法。
- [X] T004 修改 `contracts/openapi/bff.yaml`：在 `/auth/error` 的 `reason` 说明与 pattern 中加入 `not_member`（含义：签名令牌中没有本部署组织）。让 T002 通过；`info.version` 由 `0.3.1` 升到 `0.4.0`，只新增、不改动已有内容（主协调会话 2026-12-17：044 先合入，042 顺延为 0.5.0）。ts-api 由合并后的契约重新生成，本任务只在契约测试需要时运行生成命令
- [X] T005 修改 `contracts/schemas/audit-event.json`：
  - `resource.kind` 的 enum 加 `"team"`。
  - `properties` 加 `"reason": {"type": "string", "description": "机器可读原因码（044：not_member、team_missing、team_not_group、invalid_group_name、groups_claim_missing）"}`。
  - 让 T003 通过。
- [X] T006 [P] 写失败的单元测试，放在 `services/bff/tests/unit/test_identity.py`，覆盖 contracts/team-name-derivation.md 的全部规则。函数签名：`team_name(alias, path) -> str | None`、`in_scope(alias, team_name) -> bool`、`has_organization(claims, alias) -> bool`。用例：
  - `team_name("demo-factory", "/工厂/质检/QC-A") == "demo-factory--工厂--质检--QC-A"`，段名原样保留（含中文和空格）。
  - 结果违反 OM `entityName` 时返回 `None`：长度须为 1–256，不含 `::`、`>`、`"` 和控制字符。空路径或 `/` 也返回 `None`。
  - `in_scope`：以 `alias + "--"` 开头的团队为真；`admin`、`ai-engineer` 为真；`demo-factory` 自身（组织根）和其他团队为假。
  - `has_organization`：`organization` 为 alias 列表 `["demo-factory"]` 时为真，为以 alias 为键的对象时为真；缺失、空、不含 alias 时为假（data-model“输入”表）。
- [X] T007 实现 `services/bff/src/contexture_bff/identity.py`（纯函数，无 I/O），让 T006 通过
- [X] T008 [P] 写失败的单元测试，放在 `services/bff/tests/unit/test_identity.py`：
  - `BffSettings` 缺少 `keycloak_organization`（环境变量 `CTX_KEYCLOAK_ORGANIZATION`）时抛出 `ValidationError`（spec Assumptions：所有环境必填）。
  - 提供时可读取。
- [X] T009 在 `services/bff/src/contexture_bff/settings.py` 新增必填字段 `keycloak_organization: str`（无默认值），让 T008 通过。同步更新所有构造 `BffSettings` 的测试夹具，示例值用 `demo-factory`：
  - `services/bff/tests/conftest.py`
  - `services/bff/tests/contract_helpers.py`
  - `services/bff/tests/contract/test_contract.py`
  - `services/bff/tests/unit/test_auth_api.py`
  - `services/bff/tests/integration/test_auth_flow.py`
  - 改完全部单元和契约测试仍通过。
- [X] T010 [P] 部署配置：
  - `deploy/charts/bff/values.yaml` 的 `config` 加 `keycloakOrganization: demo-factory`（注释：组织别名，必填，044）。
  - `deploy/charts/bff/templates/_helpers.tpl` 的 `bff.env` 加 `- { name: CTX_KEYCLOAK_ORGANIZATION, value: {{ required "config.keycloakOrganization 必填（044）" .Values.config.keycloakOrganization | quote }} }`。
  - 本地（kind）直接使用 chart 默认值 `deploy/charts/bff/values.yaml`（`deploy/helmfile.yaml.gotmpl` 只对云端叠加 `deploy/charts/bff/values-cloud.yaml.gotmpl`）；核对后者没有把该值覆盖为空，云端同样为 `demo-factory`。
  - 运行 `helm template` 或 `make components-check`，确认渲染出该变量。
- [X] T011 [P] 在 `services/bff/tests/unit/test_audit.py` 写失败的单元测试，测 `build_login_audit_event(claims, *, tenant_id, trace_id, resource_kind, ref, reason, decision=None, policy_refs=None)`：
  - 字段取值：`action="login"`、`source_service="bff"`；`token_id`、`user_id`、`agent_id` 分别取 `jti`、`sub`、`azp`。
  - 生成的事件能通过 `audit-event.json` 校验。
  - contracts/changes.md 表中的五种场景各一个用例：`not_member`（`decision=deny`，`policy_refs=["organization:demo-factory"]`）、`team_missing`、`team_not_group`、`invalid_group_name`、`groups_claim_missing`。
- [X] T012 在 `services/bff/src/contexture_bff/audit.py` 实现 `build_login_audit_event` 和 `audit_login(...)`（写入 `contexture_bff.audit` logger，与 `audit_write` 一致），让 T011 通过

**Checkpoint**：契约、配置、派生规则和审计就绪。

---

## Phase 3: User Story 1 — 登录后 OM 团队成员关系与 Keycloak 一致（P1）🎯 MVP

**Goal**：登录回调与会话刷新时，按令牌 `groups` 和织境角色同步 OM 团队成员。只加入和移出，不建团队；缺口跳过并审计。

**Independent Test**：在预建了测试团队的 OM 上，测试用户分别处于不同的组和角色后登录，核对团队成员关系；改动组后再次登录，核对加入和移出（spec US1 场景 1–5）。

- [X] T013 [US1] 扩展 `services/bff/tests/unit/test_om_user_sync.py` 的 `FakeOM`：
  - 支持 `GET /users/name/{u}?fields=teams`。
  - 按名读取团队 `GET /teams/name/{name}`，返回 `id`、`name`、`teamType`；名称按 URL 解码，含中文和空格。
  - `DELETE /teams/{id}/users/{userId}`。
  - 记录全部写操作。
- [X] T014 [US1] 在 `services/bff/tests/unit/test_om_user_sync.py` 写失败的单元测试，`sync(username, roles, groups, *, alias, on_skip)` 覆盖 data-model“同步”第 1–5 步：
  - 首登、只有组没有角色时建档并加入 `demo-factory--工厂--质检--QC-A`。
  - 从 QC-A 改到 QC-B：加入 QC-B，并通过 `DELETE` 移出 QC-A。
  - 职能团队 `ai-engineer` 的加入和移出保持 005 行为。
  - 跳过而不报错：
    - 团队 404 → 跳过，`on_skip(path, "team_missing")`。
    - `teamType="Department"` → 跳过，`on_skip(path, "team_not_group")`。
    - 名称派生不合法 → 跳过，`on_skip(path, "invalid_group_name")`。
  - 用户还在范围外团队 `other-team` 和组织根 `demo-factory` 中时，这两个团队都不改动（FR-004）。
  - `groups is None`（令牌无声明）：移出全部 `demo-factory--*` 团队，职能团队照常同步，并调用 `on_skip(None, "groups_claim_missing")`。
  - 已一致时零写入；对同一输入连续执行两次，第二次零写入（并发幂等）。
  - 报错（FR-007）：OM 返回 503 → `UpstreamUnavailable`；职能团队 404 → `auth.om_provision_failed`（保持 005）；`PATCH` / `DELETE` 返回 4xx（404 除外）→ `auth.om_provision_failed`。
  - `DELETE` 返回 404（已被并发移出）视为成功。
  - FR-005：以上所有用例中，FakeOM 记录的写操作只能是三种：`POST /users`（建档）、对团队 `users` 路径的 JSON Patch、`DELETE /teams/{id}/users/{userId}`。不得出现 `POST /teams`、`PUT /teams`，也不得出现修改 `name`、`displayName`、`parents`、`defaultRoles`、`defaultPersona`、`owners` 的 Patch。用一个公共断言函数在每个用例结束时检查。
- [X] T015 [US1] 重写 `services/bff/src/contexture_bff/adapters/om_users.py` 的 `OmUserSync.sync`，按 data-model 的同步算法实现，让 T013、T014 通过：
  - 当前团队取自 `fields=teams`。
  - 加入沿用团队 JSON Patch `add /users/0`；移出用 `DELETE /teams/{id}/users/{userId}`。
  - 不调用任何建团队、改团队属性的接口。
  - 更新模块文档字符串，说明 044 的范围。
- [X] T016 [US1] 在 `services/bff/tests/unit/test_auth_api.py` 写失败的单元测试：
  - 回调：`sync_om_user` 把令牌的 `groups`（缺失时为 `None`）、`realm_access.roles` 和 `settings.keycloak_organization` 传给 `sync`。
  - 刷新：`api/deps.py` 中会话刷新路径同样传入。
  - `on_skip` 为每个跳过写一条 `audit_login` 事件，`resource.kind` 为 `team`、`ref` 为组路径；`groups_claim_missing` 的 `resource` 为 `{kind: api, ref: "groups"}`。
  - 同时写一条带 trace_id 的结构化 warning 日志。
- [X] T017 [US1] 修改 `services/bff/src/contexture_bff/api/auth.py` 的 `sync_om_user(svc, claims, cfg)` 及 `api/deps.py` 刷新路径的调用，让 T016 通过
- [X] T018 [P] [US1] 在 `deploy/components/keycloak/tests/test_realm.py` 写失败的测试：
  - `deploy/components/keycloak/config/contexture.yaml` 中 `contexture-bff` 有组成员映射器：`protocolMapper: oidc-group-membership-mapper`，`full.path: "true"`，`claim.name: groups`，`access.token.claim: "true"`，`id.token.claim: "false"`，`userinfo.token.claim: "false"`。
  - 该映射器只出现在 `contexture-bff` 上（research R5.8：不改变其他客户端的令牌和受众）。
- [X] T019 [US1] 在 `deploy/components/keycloak/config/contexture.yaml` 的 `contexture-bff.protocolMappers` 加入上述映射器，名称 `groups-full-path`，注释“044：组完整路径，登录同步 OM 团队成员（负责人决定 2026-12-17）”。让 T018 通过
- [X] T020 [US1] ☁（已编写，待验收窗口运行） 写集群集成测试 `services/bff/tests/integration/test_identity_sync_cluster.py`（`-m cluster`，参照 `test_sources_cluster.py` 的写法），只用测试对象：
  - **准备**：
    - 以 provisioner（`tools.om_config.provisioner_token`）在 OM 组织根 `demo-factory` 下建 `Department` `demo-factory--t044-工厂`，再在其下建 `Group` `demo-factory--t044-工厂--质检 甲班` 与 `demo-factory--t044-工厂--乙班`。组织根 `demo-factory`（BusinessUnit）不由测试创建：测试开始时只读检查它是否存在，存在则在其下建测试团队；不存在则 `pytest.skip`，原因写“组织根未预建（另行初始化特性或管理员）”，并在 T039 中如实记入 acceptance。测试只创建、删除 `demo-factory--t044-` 开头的团队，以及 `t044-` 开头的 Keycloak 组和用户。
    - 在共享 Keycloak 建组 `/t044-工厂/质检 甲班`、`/t044-工厂/乙班`、`/t044-工厂/缺团队`，以及测试用户 `t044-member`，并把该用户加入 `demo-factory` 组织。
  - **断言**：
    - 经 `browser_session` 登录后，该用户在“质检 甲班”团队中（中文和空格按名读取，R13 待实测项）。
    - 把用户移到“乙班”后再次登录：移入乙班、移出甲班。
    - “缺团队”被跳过，登录成功。
    - 用户被预先加入的范围外团队 `t044-outside` 不受影响。
  - **清理**：按精确前缀列出后逐个删除；测试前后用 om-inventory 比对，确认无残留。
- [X] T021 [US1] 检查点：`uv run pytest services/bff/tests/unit services/bff/tests/contract deploy/components/keycloak/tests -q` 全绿；本故事新增和修改的行覆盖率不低于 80%

**Checkpoint**：US1 可独立演示（本机单元测试；☁ 集群测试 T020 留待验收窗口）。

---

## Phase 4: User Story 2 — 只允许本部署组织的成员登录（P1）

**Goal**：登录请求 `organization:<alias>`；令牌中不含该组织时拒绝登录或刷新，不建档、写审计。

**Independent Test**：组织成员与非成员分别登录，前者成功，后者看到“不属于本部署组织”，OM 中无档案（spec US2 场景 1–4）。

- [X] T022 [P] [US2] 在 `services/bff/tests/unit/test_oidc_authorization.py` 写失败的单元测试：
  - `authorization_url` 的 `scope` 等于 `openid profile email organization:demo-factory`（取自 `keycloak_organization`）。
  - `scope` 中不出现单独的 `organization`（research E4 第 3 项）。
  - 刷新请求不覆盖 `scope`。
- [X] T023 [US2] 修改 `services/bff/src/contexture_bff/adapters/keycloak.py`：授权请求的 scope 加 `organization:<alias>`。让 T022 通过
- [X] T024 [US2] 在 `services/bff/tests/unit/test_auth_api.py` 写失败的单元测试：
  - 回调时令牌没有 `organization`，或其中不含 alias（列表和对象两种形状都测）：
    - 303 重定向到 `/auth/error?reason=not_member&trace_id=…&return_to=…`；
    - 不调用 `sync`（OM 无任何请求）；
    - 写一条 `audit_login`，`decision=deny`，`reason=not_member`，`policy_refs=["organization:demo-factory"]`；
    - 不创建会话。
  - 令牌含 alias（两种形状）：正常登录。
  - 会话刷新后的令牌不含 alias：删除会话，按 `InvalidToken` 分支处理（与现有刷新失败一致），并写审计。
- [X] T025 [US2] 实现组织校验，让 T024 通过：
  - `services/bff/src/contexture_bff/api/auth.py` 回调中，在 `verify` 之后、`sync_om_user` 之前调用 `identity.has_organization`；不通过时 `_failure("not_member", target)`。
  - `services/bff/src/contexture_bff/api/deps.py` 刷新路径做同样的校验，不通过时删除会话并抛出 `InvalidToken`。
- [X] T026 [P] [US2] 在 `apps/web/src/__tests__/login-page.test.tsx` 写失败的测试：`/auth/error?reason=not_member` 显示 spec FR-009 规定的文案（标题“无法登录织境”，说明“你的账号不属于本部署的组织，请联系企业管理员。”），不再落入通用的“响应无效”；保留“重新登录”与“返回首页”。（主协调会话分工 2026-12-17：`LoginFailurePage.tsx` 上 `not_member` 由 044 负责，042 不改此页）
- [X] T027 [US2] 文案放 042 拆分后的 i18n 模块；044 合入时 042 尚未合入，则先加在现有 `apps/web/src/i18n/zh-CN.ts` 的 `failure` 中（042 同步 main 时迁移）。加 `not_member`，在 `apps/web/src/pages/LoginFailurePage.tsx` 加分支，让 T026 通过。运行 `corepack pnpm --filter @contexture/web test` 与 lint
- [X] T028 [P] [US2] 先写失败的测试 `tools/tests/test_keycloak_test_org.py`，用 httpx `MockTransport` 模拟 Keycloak 管理接口，然后实现 `tools/keycloak_test_org.py`（测试专用；模块文档写明“初始化特性交付后由其取代”）。要求：
  - 以 `contexture-provisioner` 客户端凭证取令牌（复用 `tools.om_config.provisioner_token` 的环境变量 `KEYCLOAK_URL`、`KEYCLOAK_REALM`、`KEYCLOAK_PROVISIONER_CLIENT_ID/SECRET`；凭证不打印、不写盘）。
  - 组织：`GET /admin/realms/{realm}/organizations?first=0&max=100` 列出全部组织，在本地按 `alias` 字段精确匹配；找不到时 `POST` 创建 `{"name": "示例零部件厂", "alias": alias, "enabled": true}`（名称取自 org-draft §0）。返回满 100 条时报错并停止，不猜测。理由：Keycloak 26.8 的 `search` 参数按名称和域名搜索，是否匹配别名未核实（research R13）。
  - 成员：对 `admin1`、`engineer1`、`user1`（取自 `deploy/components/keycloak/config/test-users.yaml`），不是成员的 `POST /organizations/{id}/members`（请求体为 user id）。
  - 幂等，只增不删；输出新增与已存在的计数。
  - 测试覆盖首次创建、重复运行零写入、用户不存在时报错并停止；realm 中已有同名但别名不同的组织时，仍新建本别名的组织。
- [X] T029 [US2] 在 `tools/seed.py` 中默认调用 `tools.keycloak_test_org`：
  - alias 取 `CTX_KEYCLOAK_ORGANIZATION`，未设置时用 `demo-factory`。
  - 新增命令行开关 `--no-test-org`，用于不需要测试账号的环境。
  - 依据：`make seed` / `make cloud-seed` 本身就是测试环境的示例数据入口（`tools/seed.py` 模块文档写的是“端到端骨架的示例数据”）。
  - 不新增环境变量，不改 `Makefile` 的 `seed` 目标，不改 `tools/cloud`（`toolbox.sh:47` 的 `cloud-seed` 原样调用 `tools.seed`）。
  - 测试账号在 realm 中不存在（未导入 test-users）时，脚本报错并停止。
  - 在 `tools/tests` 补单元测试：默认会调用；`--no-test-org` 时不调用。
- [X] T030 [US2] ☁（已编写，待验收窗口运行） 在 `services/bff/tests/integration/test_auth_flow.py` 增加 Testcontainers 用例（临时 Keycloak 26.8.0）：
  - **准备**：开启 realm Organizations（`PUT realm {"organizationsEnabled": true}`），建组织 `demo-factory` 并加入测试用户；另建一个非成员用户。在 `tests/support/keycloak.py` 增加辅助函数 `enable_organization(env, alias, members)`。
  - **断言**：
    - 成员经 BFF 登录成功，令牌含 `organization`。
    - 非成员重定向到 `reason=not_member`。
    - 强制刷新后，令牌仍含 `organization`（R13 待实测：刷新是否保留组织作用域）。
    - 用户被移出组织后，下一次刷新使会话失效。
  - 本测试依赖 T033（`submit_login` 支持两页）。

**Checkpoint**：US2 可独立演示。

---

## Phase 5: User Story 3 — 自动化测试适配两页登录（P2）

**Goal**：realm 中存在组织时，测试登录辅助函数能完成“先用户名、后密码”的登录；单页时同样可用。

**Independent Test**：已开启组织的临时 Keycloak 上，`submit_login` 与 e2e 登录均成功；未开启时也成功。

- [X] T031 [US3] ☁（已编写，待验收窗口运行） 在 `services/bff/tests/integration/test_auth_flow.py` 写失败的测试：realm 中存在任意组织时，用 `tests/support/keycloak.py` 的 `submit_login` 登录返回 302（现状下第一步返回 200 用户名页，断言失败，复现 research E4c 第 1a 项）
- [X] T032 [US3] ☁（已编写，待验收窗口运行） 同一文件中保留单页场景的回归用例：未开启组织时登录成功
- [X] T033 [US3] 修改 `tests/support/keycloak.py` 的 `submit_login`，与 `tests/support/cluster.py` `keycloak_login` 的做法一致：第一步 POST 返回 200 且页面含登录表单时，从新页面取 `action` 再提交 `password`。只调整测试客户端，不改产品代码。让 T031、T032 通过
- [X] T034 [P] [US3] ☁（已编写，待验收窗口运行） 在 `tests/e2e/login-appearance.spec.ts` 增加用例：realm 存在组织时，用户名页与密码页都应用织境主题（存在 `.oc-identity` 布局，`#username` 与 `#password` 分别可见）。如外观有缺陷，在 `extensions/keycloak/themes/contexture/login/resources/js/contexture.js` 或 CSS 内修复，并运行 `uv run python -m tools.keycloak_theme --write-values` 同步 `deploy/components/keycloak/values/theme.yaml`（`make lint` 中的 `--check` 会核对）
- [X] T035 [P] [US3] ☁（已编写，待验收窗口运行） 在 `tests/e2e/shell-auth.spec.ts` 增加非成员用例：
  - `deploy/components/keycloak/config/test-users.yaml` 增加测试专用用户 `outsider1`（不加入组织；T028 的成员列表不含它）。
  - 用例断言：经 `helpers/login.ts` 登录后，页面显示 T026 的 `not_member` 文案。
  - 再用 cluster 只读接口核对 OM 中没有 `outsider1`。

**Checkpoint**：三个故事全部完成。

---

## Phase 6: Polish & 验收

- [X] T036 [P] 更新 `specs/044-identity-alignment/research.md` 的 R8：共享环境的 `demo-factory` 组织成员关系，此后由 `make cloud-seed`（`tools/keycloak_test_org.py`，测试专用）维护；组织创建与领域的脚本化移交另行初始化特性（spec Out of Scope）
- [X] T037 [P] 更新文档：
  - `docs/` 中 005 登录同步的说明：组织校验、组团队同步、跳过与审计。
  - `deploy/charts/bff/values.yaml` 的注释。
  - 在 `specs/044-identity-alignment/quickstart.md` 注明各环境必须设置 `CTX_KEYCLOAK_ORGANIZATION`，并说明新环境需由管理员（或另行初始化特性）预建团队。
- [X] T038 本机全量验证：`make lint`、`make test`（覆盖率门禁；新增和修改行覆盖率不低于 80%）、`corepack pnpm --filter @contexture/web test`。结果写入 acceptance 草稿
- [ ] T039 ☁ 验收窗口：向主协调会话预约集群，按顺序执行：
  0. 预约时请主协调会话确认：组织根 `demo-factory` 是否由管理员手工预建（由负责人决定，044 不自行创建）。
  1. 部署本分支：BFF、web、Keycloak 导入。
  2. `make cloud-seed`。
  3. 运行 T020、T030–T035 的 ☁ 测试与 `make e2e`。
  4. 执行前后各导出一次 om-inventory 并比对，预期只有本特性的测试对象被创建并清理，以及测试账号的组织成员关系变化。
  - 结果如实写入 acceptance；环境原因失败的项写明原因与处理方式。
- [ ] T040 编写 `specs/044-identity-alignment/acceptance.md`（宪法“开发流程与质量门禁”）：
  - 前置条件：已部署、已 `cloud-seed`、管理员已预建示例团队或使用 T020 的测试团队；部署前管理员已确认组织作用域可用（见 quickstart“部署前置”）。
  - 写明 `not_member` 文案措辞（spec FR-009），由负责人验收时确认。
  - 逐步操作，命令可直接复制：成员登录、改组后重登、非成员被拒、缺团队时登录不受阻并可查到审计、范围外团队不变。
  - 每步的预期结果，以及与 US1–US3、SC-001~006 的对应关系。
  - 开发方已执行的验证结果。
  - 已知限制，取自 spec Known Limitations。
  - 验收记录表。
- [ ] T041 推送分支并开 PR：
  - 按宪法完成一次独立评审：由未参与编写的评审人或独立 AI 评审会话执行，核对测试先行、契约变更、许可、补丁登记、租户与权限审计。评审结论记录在 PR 中。
  - CI 全绿。
  - 不使用 squash；AI 不合并，合并由负责人在验收通过后进行。

---

## Dependencies & Execution Order

- **Phase 1 → Phase 2**：T002–T012 阻塞全部用户故事。
- **Phase 2 内部**：
  - T004 依赖 T002，T005 依赖 T003，T007 依赖 T006，T009 依赖 T008，T012 依赖 T011。
  - T010 依赖 T009 的字段名。
- **US1**：T013 → T014 → T015 → T016 → T017；T018 → T019（可与 T013–T017 并行）；T020 依赖 T015、T017、T019；T021 收尾。
- **US2**：
  - T022 → T023；T024 → T025（T025 依赖 T017 中 `sync_om_user` 的新签名）；T026 → T027；T028 → T029。
  - T030 依赖 T023、T025、T033。
- **US3**：T031、T032 → T033；T034、T035 依赖 T027、T029、T033。
- **故事之间**：US1 与 US2 都只依赖 Phase 2，可并行，但两者都改 `api/auth.py` 与 `api/deps.py`，建议按 T017 → T025 顺序合入。US3 的 T033 是 ☁ 测试 T030、T034、T035 的前提。
- **Polish**：T036、T037 可随时做；T038 在所有本机任务之后；T039 需要集群；T040 在 T039 之后；T041 最后。

## Parallel Example

```text
# Phase 2 可并行写失败测试：
T002 test_session_contract.py   T003 test_audit_contract.py
T006 test_identity.py           T011 test_audit.py
# US1 与部署配置并行：
T013–T017（BFF 同步）   ∥   T018–T019（Keycloak 映射器）
# US2 内部并行：
T022–T023（scope）  ∥  T026–T027（web 文案）  ∥  T028–T029（测试组织脚本）
```

## Implementation Strategy

1. **MVP = Phase 2 + US1**：组团队成员同步，本机单元测试全绿即可在 kind 或集群上手工演示（需预建团队）。
2. **加 US2**：组织校验与测试账号的组织成员关系（T028–T029）要同时上线，否则测试账号会被拒绝登录。
3. **加 US3**：测试登录辅助函数适配两页登录，为 ☁ 测试扫清障碍。
4. **统一验收窗口（T039）**：一次性运行全部 ☁ 测试与 e2e，再写 acceptance（T040）。
