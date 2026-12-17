# 044 身份与组织对齐：调研

2026-12-16 · 特性会话（分支 `044-identity-alignment`，起始提交 `2acd1fa`）· 依据 OM tag `2.1.1-release`
（commit `69b4f4211cb35ae92d48a50c3f1d3da073520db7`，只读主工作区 `third_party/openmetadata/src`）、织境 `main` 现有代码。

本文是进入 `$speckit-specify` 之前的调研；实测方案与结果见 R3、R5.9、R7、R10、R11。
**范围以 R12（负责人决定 2026-12-16：044 收窄范围）为准**，R5 中与之冲突的 BFF 建团队、管辖子树、team `Create` 授权已作废，保留为调研记录。
组织层级、Persona、领域与资产归属的草案另见 [org-draft.md](org-draft.md)（待负责人确认）。

**标注**：未标注 = 源码核实；【推断】= 由源码推理；【未核实】= 未找到依据，需实测。
**路径缩写**：`svc` = `openmetadata-service/src/main/java/org/openmetadata/service`；`spec` = `openmetadata-spec/src/main/resources/json/schema`；
`adr` = OM 仓库 `docs/decisions`；`it` = `openmetadata-integration-tests/src/test/java/org/openmetadata/it/tests`。

## R0. 现状（005 R13 与 031）

| 项 | 现状 | 依据 |
| --- | --- | --- |
| 登录同步 | 织境登录回调与会话刷新时，BFF 以 `contexture-bff` 服务账号（OM 中为普通用户 `service-account-contexture-bff`，角色 `ContextureUserProvisioner`）在 OM 幂等建档，按令牌 `realm_access.roles` 中的 `admin`、`ai-engineer` 同步团队成员（加入应在的、移出不应在的） | `services/bff/src/contexture_bff/adapters/om_users.py`；`specs/005-source-metadata-ingestion/research.md` R13 |
| 角色落地方式 | 已是“团队默认角色”：团队 `admin`、`ai-engineer`（Group）的 `defaultRoles` 都是 `ContextureSourceManager` | `tools/om_config.py` `ACCESS` |
| 入组接口 | `PATCH /teams/{id}` 的 `users`（team 的 `EditUsers`）；`PATCH /users` 的 `teams` 需要 `EditAll`，未采用 | 005 R13（2026-11-07 实测） |
| Keycloak realm 角色 | `admin`、`ai-engineer`、`business-user`；`business-user` 在 OM 中没有对应团队 | `deploy/components/keycloak/config/contexture.yaml` |
| Keycloak 组 | 未使用；令牌中无 `groups` 声明 | 同上 |
| OM 侧开关 | 未设 `jwtTeamClaimMapping`、`useRolesFromProvider`（默认 false）；`initialAdmins: [admin1, service-account-contexture-provisioner]` | `deploy/components/openmetadata/values/base.yaml` |
| Persona / 领域 | 无。006 的开发态 fixture 建有测试域 `DevTestProduction`、`DevTestQuality`（只用于开发态测试元数据） | `testdata/mockfactory/om_import/fixture.py` |
| 共用 realm | `digital-workforce` 与 Paperclip 共用，织境只声明自己的角色与客户端 | `contexture.yaml` 文件头 |

## R1. 两种角色同步机制（源码事实）

### 机制 A：团队默认角色同步（BFF 同步成员，OM 团队承载角色）

- 团队的 `defaultRoles` 由团队全体成员继承（`spec/entity/teams/team.json` `defaultRoles`；`inheritedRoles` 为经上级团队继承的角色）。
  成员还受该团队及其所有上级团队的 `policies` 约束（`adr/2026-10-30-only-admins-add-roles-or-policies-to-a-team.md`）。
- 给团队**新增**默认角色或策略只有管理员可做（POST / PUT / PATCH / CSV 导入均检查）；移除或原样提交不受限（同上 ADR）。
  因此团队与角色的绑定只能由部署时的 `tools/om_config.py`（管理员身份）写入，BFF 运行时不能改。
- 角色生效依据是 OM 中存储的用户与团队关系：授权时从 `SubjectCache` 取用户（`svc/security/policyevaluator/SubjectContext.java:50-54`），
  与请求令牌里的角色无关。成员同步即刻决定权限【推断：缓存失效时机未核实】。
- 撤销：Keycloak 中撤销角色后，织境 BFF 每次请求按令牌校验，立即失效；OM 中残留的成员身份在下次织境登录时移除（005 R13 撤销语义）。
- 不能授予 OM 管理员：管理员是用户的 `isAdmin` 标志，不是角色，不能经团队继承（`adr/2026-11-12-admin-is-a-reserved-role-name.md`）。

### 机制 B：OM 按身份提供方令牌同步角色（`useRolesFromProvider`）

- 开关为 `authorizer.useRolesFromProvider`，默认 false（`spec/configuration/authorizerConfiguration.json:112`；`conf/openmetadata.yaml:484`，
  环境变量 `AUTHORIZER_USE_ROLES_FROM_PROVIDER`）。OM Helm Chart 暴露为 `openmetadata.config.authorizer.useRolesFromProvider`
  【Chart 版本待在 plan 中对锁定版本核实】。
- 读取令牌**顶层 `roles` 声明**（`svc/security/jwt/JWTTokenGenerator.java:64`，`ROLES_CLAIM = "roles"`，不可配置）。
  Keycloak 默认把 realm 角色放在 `realm_access.roles`，须另加映射器输出顶层 `roles`。
- 只同步身份提供方签发的令牌；OM 自己签发的令牌（会话令牌、个人访问令牌、bot）不同步（`svc/security/JwtFilter.java:707-716`）。
- **令牌是角色的唯一依据**：令牌中的角色**替换**用户的直接角色；令牌没有 `roles` 声明视为“无角色”；手工授予的角色与 `defaultOAuthRole`
  在下次同步时被清除；`Admin` 角色双向同步 `isAdmin`，`adminPrincipals` / `initialAdmins` 中的用户不被降级
  （`adr/2026-10-13-provider-token-is-authoritative-for-roles-and-admin.md`；`svc/util/UserUtil.java:805-857`）。
- 令牌中的角色名必须与 OM 角色同名；OM 中不存在的角色只记日志、被忽略（`UserUtil.validateAndGetRolesRef`，`UserUtil.java:749-767`）。
- **同步时机**（三处）：
  1. OM 自身界面的 OIDC 回调（`svc/security/AuthenticationCodeFlowHandler.java:656,1400`）；
  2. `GET /v1/users/loggedInUser`，任何经身份提供方签发的令牌调用都会触发（`svc/resources/teams/UserResource.java:631-648`）——
     织境 BFF 用 Keycloak 交换得到的用户委托令牌调用此接口即可触发同步【推断：交换令牌属身份提供方签发，按代码会同步；需实测】；
  3. `POST /v1/users` 建档时，新用户的角色取自**调用者令牌**的 `roles`（`UserResource.java:805,887-893`）。
     织境由 BFF 服务账号建档，新用户先得到服务账号令牌中的角色【推断，需实测】，直到该用户自己的令牌触发第 2 条。
- 同步只改用户的直接角色，不影响团队默认角色（两种机制可以并存）【推断】。
- `JwtFilter` 在构造时读取开关（`JwtFilter.java:265`），`UserResource` 每次请求读取当前配置（`UserResource.java:306-309`）；
  OM 2.1 的安全配置为部署配置与数据库设置双来源（`svc/config/source/`）。修改后是否需要重启才完全生效【未核实】。

### 两种机制对比（实测前的判断）

| 维度 | A 团队默认角色 | B 按令牌同步角色 |
| --- | --- | --- |
| Keycloak 为准 | 是：BFF 按令牌角色同步成员，团队→角色的绑定由 `om_config.py` 写死 | 是：令牌角色直接成为用户角色 |
| 改动面 | 只在织境：扩展 `om_users.py` 与 `om_config.py` | OM 全局开关 + Keycloak 顶层 `roles` 映射器；影响所有使用身份提供方令牌的 OM 用户 |
| 对 OM 中其他身份的影响 | 无 | 服务账号 `service-account-contexture-bff` 的直接角色 `ContextureUserProvisioner` 若不在其令牌中，一旦触发同步即被清除；OM 界面登录者的手工角色被清除 |
| 管理员 | 不能经团队授予 `isAdmin`（现状 `admin1` 靠 `initialAdmins`） | Keycloak 的 `Admin` 角色可双向同步 `isAdmin` |
| OM 团队树 | 角色团队与组织团队并存于同一团队树（现状已如此） | 团队树只放组织 |
| 角色命名 | 织境角色名与 OM 角色解耦，经团队映射 | Keycloak 中须出现 OM 角色原名（如 `ContextureSourceManager`）；与 Paperclip 共用 realm，映射器须限定在织境客户端 |
| 撤销生效 | 织境内立即；OM 残留至下次织境登录 | 下次同步（织境登录时 BFF 调 `loggedInUser`，或 OM 界面登录） |

**负责人决定 2026-12-16：采纳机制 A**（BFF 按 Keycloak 令牌同步 OM 团队成员，团队的 `defaultRoles` 承载 OM 角色，由 `tools/om_config.py` 部署时写入）。依据见 R3 实测结果：A 的前提全部成立且撤销即时；B 另有服务账号角色被清除、client 角色扩大 Paperclip 令牌受众两个问题。机制 B 只保留本节静态分析与 E1 结论，不再实测。

## R2. 团队、Persona、领域的 OM 约束（决定草案形状）

**团队层级**（`spec/entity/teams/team.json` `teamType` 与 `parents` / `children`；`svc/jdbi3/TeamRepository.java:1214-1240`）

- 类型：`Organization` > `BusinessUnit` > `Division` > `Department` > `Group`。只有 `Group` 能直接包含用户，且不能有子团队
  （`CatalogExceptionMessage.CREATE_GROUP`）。`Group`、`Department` 可以有多个上级（`adr/2026-11-03-a-team-with-several-parents-is-expanded-once.md`）。
- 给团队加上级需要与编辑该上级相同的权限（`adr/2026-10-30-…`）。BFF 服务账号现只有 team 的 `ViewAll`、`EditUsers`，
  **不能建团队、不能挂层级**；组织层级须在部署时由 `om_config.py` 建好，或扩大服务账号权限（需负责人决定，见 org-draft Q1）。
- 用户可属于多个 `Group`（每个 Group 是独立的成员关系）。

**Persona**（`spec/entity/teams/persona.json`；`team.json` `defaultPersona`；`adr/2026-11-03-only-admins-assign-personas.md`）

- 用户“持有”某 Persona 的三种途径：用户的 `personas`、用户的 `defaultPersona`、所在 **Group** 团队的 `defaultPersona`。
  `team.defaultPersona` 只对 `Group` 生效，**每个 Group 只有一个**。
- 给用户分配 Persona、设置团队的 `defaultPersona` 都只有管理员可做；非管理员获得 Persona 的唯一途径是加入已配置 Persona 的 Group。
  因此“按岗位绑定团队、成员自动继承”= 在 Group 上设 `defaultPersona`，BFF 只同步成员。
- Persona 只用于呈现与 AI 上下文，不参与授权（`SubjectContext.java:56-62` 注释：不得用于授权）。请求头 `X-OpenMetadata-Persona`
  只能选用户已持有的 Persona，否则回落到默认 Persona。
- 持有 Persona 即可读其侧栏定制文档 `persona.<fqn>` 与 AI 上下文（`adr/2026-11-02-persona-layouts-are-readable-through-persona-assignment.md`）。
- 系统默认 Persona：`persona.default = true` 时适用于未分配 Persona 的用户。

**领域**（`spec/entity/domains/domain.json`；`svc/resources/domains/DomainResource.java`）

- 类型：`Source-aligned`、`Consumer-aligned`、`Aggregate`；支持父子领域（`parent` / `children`），有 `owners`、`experts`。
- 资产默认只能属于一个领域：规则 “Multiple Domains are not allowed” 默认启用
  （`openmetadata-service/src/main/resources/json/data/settings/entityRulesSettings.json:11-14`）。
- 表从所在 Schema / 库 / 服务继承领域（`svc/jdbi3/TableRepository.java:362`）；可在服务级整体归入，或逐表归入。
- 批量归入：`PUT /v1/domains/{name}/assets/add`、`/assets/remove`；Phase 2 计划注明资产增删为异步作业（调研 §9.1）。
- ADR-0007 的“每租户一个 Domain”只是**暂缓的参考设计**，阶段一单租户不使用；若将来启用，租户域可作为业务领域的上级，需届时重评
  （`docs/adr/0007-多租户隔离.md`）。

## R3. 实测方案与结果

开发机无 Docker；OM 只有云端集群一套共享实例。按影响面分三段，前两段不改全局配置，第三段需独占窗口。
所有测试实体用前缀 `t044-`，结束后只删除本特性创建的实体。
脚本：E1 `experiments/e1_keycloak_tokens.py`、E2 `experiments/e2_team_roles_personas.py`（在云端工具箱内运行，输出即证据）。
负责人 2026-12-16 批准 E1、E2（含在共享 realm 临时建 `t044-user`、在 OM 建 `t044-` 团队与 Persona，结束删除）；E3 待 E1、E2 结果后再定。

### 实测结果（2026-12-16，云端 DOKS，工具箱）

**E1（Keycloak 26.8.0 临时实例，导入织境配置）**

| # | 结论 |
| --- | --- |
| 1 | 组成员映射器（完整路径）输出 `groups: ["/t044-factory/t044-line1/t044-L1-A", "/t044-position/t044-quality-engineer"]`，层级路径可直接用于同步团队 |
| 2 | 组上绑定的 realm 角色（`business-user`）出现在成员令牌的 `realm_access.roles` |
| 3 | `contexture-bff` 上的 realm / client 角色映射器把角色合并输出为顶层 `roles`（含 client 角色 `t044-OmRole` 与 `default-roles-digital-workforce` 等内置角色）；Paperclip 令牌中没有 `groups`、`roles` |
| 4 | 令牌交换到受众 `contexture-openmetadata` 后，`groups`、`roles` 原样保留 |
| 5 | `contexture-bff` 服务账号令牌带 `roles`（只有内置角色）：机制 B 下令牌**有** `roles` 声明，OM 会以此替换服务账号的直接角色，`ContextureUserProvisioner` 将被清除（除非在 Keycloak 中给服务账号同名角色） |
| 附 | **给用户分配 `contexture-bff` 的 client 角色后，该用户在 Paperclip 取得的令牌 `aud` 也包含 `contexture-bff`**（Keycloak 按用户持有的 client 角色补受众）。机制 B 若用 client 角色承载 OM 角色名，会扩大其他客户端令牌的受众，需要改用 realm 角色或关闭受众补全，属安全风险 |

**E2（共享 OM 2.1.1，只用 `t044-` 实体）**

| # | 结论 |
| --- | --- |
| 1 | BFF 服务账号（team `EditUsers`）可以把用户加入**带默认角色与默认 Persona 的 Group**（PATCH 200），2.1.1 未收紧此路径 |
| 2 | 加入后立即生效：`inheritedRoles` 增加 `ContextureSourceManager`，`databaseService.Create` 由 `conditionalAllow` 变为 `allow`；`inheritedPersonas` 同时包含两个 Persona，`defaultPersona` 为空 |
| 2 | `X-OpenMetadata-Persona` 选两个继承 Persona 都被接受（`/personas/me/context` 返回对应 Persona）；`/personas/name/{fqn}/context` 对持有的 Persona 返回 200 |
| 3 | 移出 Group 后第一次请求（0.8 秒内）权限与 Persona 即消失：`/personas/name/{fqn}/context` 403，带该 Persona 请求头的 `/personas/me/context` 404（“No active persona is configured”） |
| 3 | 用户在多个 Group 时角色与 Persona 取并集 |
| 4 | 服务账号建档的新用户 `roles` 为空，默认继承 `DataConsumer`（Organization 默认角色）；`admin`、`ai-engineer` 团队与 `admin1`、`engineer1` 前后快照一致 |
| 注 | 继承 Persona 时用户 `defaultPersona` 为空：多个 Persona 时以哪个为当前 Persona，需 BFF / 042 决定（例如取第一个，或由用户在界面选择后记入 OM 用户的 `defaultPersona`——本人只能设自己已持有的 Persona） |

**据此的判断**：机制 A 的全部前提在 2.1.1 上成立，且撤销即时；机制 B 除全局影响外，E1 又发现服务账号角色会被清除、client 角色会扩大 Paperclip 令牌受众两个问题。
**负责人决定 2026-12-16：采纳机制 A；E3 不做**，机制 B 只保留 R1 静态分析与 E1 结论。

**工具箱在 Worktree 中的问题**（已报主协调会话）：上传的 `.git` 是指向主仓库的文件，Pod 内 git 失败；dind 可能在命令开始时尚未就绪。
本次只在运行命令中绕过（Pod 内重建空仓库、等待 2375 端口），未改 `tools/cloud`。

### E1 Keycloak 令牌形状（工具箱内 Testcontainers，不触碰共享环境）

用 `tests/support/keycloak.py` 起临时 Keycloak 并导入织境配置，另加实验用组、组角色与映射器，核对：

1. 组成员映射器（`oidc-group-membership-mapper`，完整路径）在登录令牌中输出 `groups`，层级路径格式；
2. 组上绑定的 realm 角色是否出现在成员令牌的 `realm_access.roles`（组角色继承）；
3. 映射器限定在 `contexture-bff` 客户端时，输出顶层 `roles`（含 client 角色）且不影响其他客户端；
4. 令牌交换到受众 `contexture-openmetadata` 后，`groups`、`roles` 是否保留；
5. `contexture-bff` 服务账号令牌（client credentials）的 `roles` 内容。

通过标准：5 项各有截取的令牌声明作为证据，记入本文。预计 30 分钟，占用工具箱队列。

### E2 机制 A 与 Persona 继承（共享 OM，只建 `t044-` 测试实体）

以管理员建 `t044-dept`（Department）→ `t044-group-a`、`t044-group-b`（Group，分别设 `defaultRoles`、`defaultPersona`），
建 `t044-persona-a`、`t044-persona-b`；Keycloak 中临时建测试用户 `t044-user`（需协调会话同意在共享 realm 建临时用户）。核对：

1. BFF 服务账号以 `PATCH /teams/{id}`（`EditUsers`）把用户加入**带默认角色与默认 Persona** 的 Group 是否仍被允许（2.1.1 收紧了入组与授权相关的写入）；
2. 用户委托令牌调用 `GET /users/loggedInUser?fields=roles,teams,personas,defaultPersona` 与 `GET /permissions`：继承角色、继承 Persona
   是否立即可见，`X-OpenMetadata-Persona` 切换到两个继承 Persona 是否都被接受；
3. 用户同时在两个 Group 时的权限与 Persona 并集；移出后再次请求的结果（缓存失效时间）；
4. 现有 `admin`、`ai-engineer` 团队同步不受影响（回归）。

通过标准：每项有接口响应证据；清理后 `t044-` 实体为 0。预计 1 小时。

### E3 机制 B（共享 OM 全局开关，需协调会话安排独占窗口）

前置：导出所有非 bot 用户的 `roles`、`isAdmin` 快照，用于恢复；Keycloak 在 `contexture-bff` 上临时加顶层 `roles` 映射器（含 `t044-` 角色）。
开启 `useRolesFromProvider`（Helm 值并滚动重启 OM，同时核对仅改设置是否生效）。核对：

1. BFF 以用户委托令牌调用 `GET /users/loggedInUser` 是否触发同步；令牌缺 `roles` 时用户角色被清空；
2. BFF 服务账号 `POST /users` 建档时新用户得到的角色（是否为服务账号令牌的角色）；
3. `service-account-contexture-bff` 自身的 `ContextureUserProvisioner` 是否会被清除（哪些调用会触发）；
4. `Admin` 角色与 `isAdmin` 的双向同步，`initialAdmins` 中用户不被降级；
5. OM 界面登录对手工角色的影响。

结束：关闭开关、删除映射器与 `t044-` 实体，按快照恢复角色，回归 005 登录与采集权限。预计 2 小时（含恢复）。
若 E1、E2 已足以确定选 A 且负责人同意，E3 可只做第 1、2 项以记录 B 的事实，或不做。

**负责人决定 2026-12-16：E3 不做。** 以下方案与步骤保留为历史记录，不执行；若将来重新评估机制 B（例如需要由 Keycloak 授予 OM 管理员），以此为起点。

#### E3 影响范围

- 窗口内任何人用 Keycloak 令牌登录 OM 界面，或经织境登录（BFF 调 `loggedInUser`），其 OM 直接角色都会被令牌中的 `roles` 替换；
  令牌不带 `roles` 即清空。团队继承的角色不受影响【推断】。
- 不在 `initialAdmins`（`admin1`、`service-account-contexture-provisioner`）中的管理员会被降级。
- bot（`ingestion-bot`、`lineage-bot` 等）与 OM 签发的令牌不受影响，采集管道照常运行（`JwtFilter.java:713`）。
- 窗口期间其他会话不得使用 OM 或织境登录。

#### E3 快照（开启开关前）

1. 以管理员令牌分页导出全部非 bot 用户：`GET /api/v1/users?isBot=false&fields=roles,teams&limit=100`（按 `paging.after` 翻页），
   保存每个用户的 `id`、`name`、`isAdmin`、`roles[].name`、`teams[].name` 到开发机临时目录（不入库）；记录用户总数。
2. 导出团队 `admin`、`ai-engineer` 的 `users`、`defaultRoles`（`GET /api/v1/teams/name/{name}?fields=users,defaultRoles`）。
3. 记录 OM 当前授权配置（Helm 渲染值中的 `authorizer` 段；OM 设置中对应项的读取接口【未核实】，实测时确认）。
4. 导出 Keycloak `contexture-bff` 客户端当前的 protocol mapper 列表（Keycloak 管理 API），用于确认恢复后一致。

#### E3 恢复（实测结束后，按顺序）

1. 关闭 `useRolesFromProvider`（恢复 Helm 值并滚动重启 OM），确认 OM 就绪；**必须先关开关再恢复角色**，否则下一次 `loggedInUser` 又会覆盖。
2. 删除 Keycloak 上临时加的顶层 `roles` 映射器与 `t044-` 角色（keycloak-config-cli 为增量导入，不会自动删除，用管理 API 删除），
   比对 mapper 列表与快照一致。
3. 以管理员按快照逐个比对用户：`roles` 或 `isAdmin` 不一致的，用 `PATCH /api/v1/users/{id}` 恢复；E3 新建的用户（快照中没有的）删除。
4. 比对团队 `admin`、`ai-engineer` 成员与快照一致。
5. 删除 `t044-` 团队、Persona、测试用户（OM 与 Keycloak 两侧）。

#### E3 回归清单

| # | 检查 | 预期 |
| --- | --- | --- |
| 1 | 快照比对脚本重跑 | 全部用户 `roles`、`isAdmin`、团队成员与快照一致 |
| 2 | `service-account-contexture-bff` 的角色 | 仍为 `ContextureUserProvisioner` |
| 3 | `admin1`、`engineer1`、`user1` 经织境登录 | 登录成功；`admin1`、`engineer1` 在对应团队，`user1` 不在 |
| 4 | `engineer1` 的采集权限（005 US2 集群测试，`services/bff/tests/integration/test_sources_cluster.py`） | 通过 |
| 5 | `python -m tools.om_config` | 输出“无变更” |
| 6 | `lineage-bot` 令牌探测（`ensure_bot_tokens`） | 有效，不重新生成 |
| 7 | 006 资产搜索与详情集群测试（`test_catalog_cluster.py`） | 通过 |
| 8 | `admin1` 登录 OM 界面 | 仍为管理员 |

任一项不通过即停止，报告主协调会话，按快照手工修复后再释放窗口。

## R4. 决定与待决事项

**已决定（负责人决定 2026-12-16）**

- 角色同步采纳机制 A：BFF 在织境登录回调与会话刷新时按 Keycloak 令牌同步 OM 团队成员；团队的 `defaultRoles` 承载 OM 角色，
  由 `tools/om_config.py` 在部署时以管理员身份写入；BFF 服务账号保持只有 team `EditUsers`、user `Create` / `ViewAll`。
- E3 不做；机制 B（`useRolesFromProvider`）只保留 R1 静态分析与 E1 结论，不开启。
- 因此 OM 管理员仍由 `initialAdmins` 授予，不经 Keycloak 同步。

**对 spec 输入的收敛**

- spec 只描述机制 A；“角色以 Keycloak 为准”= Keycloak 令牌决定团队成员，团队决定 OM 角色。
- Persona 按岗位绑定到 Group 的 `defaultPersona`，成员经同一同步继承（E2 已证实），不另建分配流程。
- ~~组织团队由 `om_config.py` 预置、BFF 只同步成员~~（原 Q2 推荐，负责人澄清 2026-12-16 作废）：改为 BFF 登录时沿组路径按需建团队并同步成员，见 R5。
- Keycloak 令牌需新增 `groups` 声明（组成员映射器，完整路径，限定在 `contexture-bff`）；不新增顶层 `roles` 映射器，不使用 client 角色承载 OM 角色。

- （以下组织数据已按负责人澄清 2026-12-16 降为示例配置，见 org-draft 第 0 节）组织层级、Persona、领域与资产归属中有推荐项的问题按推荐执行（Q1 方案甲；Q2 `om_config.py` 预置团队、BFF 只同步成员；Q3 岗位组；
  Q4 首版质量工程师、供应商质量工程师；Q5 约 10 名测试用户；Q7 方案甲、数仓归质量；Q7a 先按 005 采集 QMS、mock_dw 并统一命名，
  再只给真实服务归属，采集由主协调会话排期），详见 [org-draft.md](org-draft.md) 第 0 节。

**仍待负责人决定**

- 平台能力的待决事项见 R5.7。
- 用户继承多个 Persona 时的初始 Persona（D10）由 042 记录，044 不处理。

## R5. Keycloak Organization、Group、Role 三者的职责与 OM 映射

2026-12-16。负责人澄清：Keycloak 是组织层级的唯一来源，组织数据是部署配置；Organization、Group、Role 三者并用；
先只用一个 Organization（一个部署一个组织，与阶段一单租户一致）。

> **已被 R12 部分取代（负责人决定 2026-12-16：044 收窄范围）**：下表中“BFF 权限：新增 team `Create`、负责人管辖子树”作废；S1 + S2 简化为“新增组后重跑初始化脚本”；团队由初始化脚本预建，不再由 BFF 登录时建。O2、G1、N1、T1、Role→职能团队、D2、P2 仍有效。

**负责人决定 2026-12-16**（经主协调会话转达；R5.3–R5.7 的选项按此定案，其余选项保留为调研记录）：

| 项 | 决定 |
| --- | --- |
| Organization | 只用一个；**O2**：在 OM 根下建一个 `BusinessUnit` 作为组织根 |
| Group | **G1** realm 组（E4 之后再评估 G2） |
| 团队命名 | **N1** 按组路径派生 |
| 团队类型 | **T1** 用户只放在叶子组；叶子组 → `Group`，其余 → `Department` |
| Role | 映射为职能团队（`defaultRoles`），不用 `contexture-bff` 的 client 角色 |
| 残留团队 | **S1 + S2**：接受滞后并写入已知限制；提供只读核对，由管理员手动清理 |
| 默认角色与 Persona | **D2** 声明式配置，由 `om_config.py` 以管理员身份应用 |
| BFF 权限 | 新增 team `Create`；管辖范围限于组织根子树，由负责人（owner）关系约束；不授予全局 team `EditAll` |
| 残留 `defaultPersona` | P2（R5.11） |
| E4 | 批准，在 2026-12-16 窗口执行（R5.9）；共享 OM 只测“BFF 建团队时能否设自己为负责人” |

仍待定：开启 realm Organizations 这一 realm 级改动（共用 realm，待 E4 第 1 项结果）；系统默认 Persona（示例配置暂定不设）。

**依据标注**：【KC 文档】= keycloak.org 官方文档（读取的是 latest = 26.8.3；26.8.1–26.8.3 发布说明无组织相关变更，按与锁定的 26.8.0 一致处理）；
【OM】= OM 2.1.1 源码；【E1】= 本特性 E1 实测；【待 E4】= 未能从文档读到，需临时 Keycloak 实测。

### R5.1 Keycloak 事实

| 事实 | 依据 |
| --- | --- |
| Organizations 自 26.0 起正式支持；服务器默认启用特性 `organization:v1`，但**须在 realm 设置中逐个 realm 开启** | 【KC 文档】release notes 26.0.0；`/server/features`；server_admin “Enabling organizations” |
| Organization 在 realm 内是**平级**的，文档未提供子组织 | 【KC 文档】“Managing organizations”（未找到子组织） |
| 组织级组（organization groups）26.6.0 引入，“只属于一个组织”，可组织成层级；发布说明**未标注 supported 或 preview** | 【KC 文档】release notes 26.6.0；server_admin “Managing groups” |
| 组织级组成员在“请求组织上下文时”自动进入令牌；26.7.0 起 Organization Group Membership 映射器可把组角色放进 `organization` 声明（“Add group role mappings”） | 【KC 文档】release notes 26.6.0、26.7.0 |
| 成员可属于多个组织；身份提供方可链接多个组织（26.8.0） | 【KC 文档】“Managing members”；release notes 26.8.0 |
| 定位：B2B、realm 内多租户、按邮箱域名路由身份提供方；托管成员不能脱离组织存在 | 【KC 文档】“Managing organizations”、“Managed and unmanaged members” |
| realm 组是层级的（一个父组），组上的角色映射由子组与成员继承 | 【KC 文档】“Managing groups”；【E1】实测组角色进入 `realm_access.roles` |
| realm 组成员映射器输出完整路径 `groups`，令牌交换后保留 | 【E1】 |
| 给用户分配 `contexture-bff` 的 client 角色会使其在 Paperclip 的令牌 `aud` 也含 `contexture-bff` | 【E1】 |
| `organization` 声明的形状（别名列表或带 id / 属性的映射）、需要的客户端作用域、组织级组在令牌中的形状、realm 组映射器是否包含组织级组 | 【待 E4】文档相关章节未能读取 |
| 开启 realm 的 Organizations 是否改变**共用 realm 中 Paperclip 等其他客户端的登录页**（组织的身份优先登录步骤） | 【待 E4】 |
| `keycloak-config-cli:6.5.1-26.5.5` 能否声明式导入组织、组织成员与组织级组（该版本对应 Keycloak 26.5.5，早于组织级组的 26.6.0） | 【待 E4】 |

### R5.2 OM 事实（2.1.1 源码）

| 事实 | 依据 |
| --- | --- |
| OM 只有一个内置 `Organization` 团队，不能再建、不能删除，也不能有上级 | `CatalogExceptionMessage.java:63-66`；`TeamRepository.java:855,1262` |
| 团队名全局唯一（`fullyQualifiedName` = `name`）；Keycloak 组名只在同级唯一 | `team.json` `fullyQualifiedName`；【KC 文档】 |
| 只有 `Group` 能直接有用户（“Direct users can only be assigned to teams of type Group”），`Group` 不能有子团队，且**类型不能再改** | `CatalogExceptionMessage.java:384-386`；`TeamRepository.java:1214-1224,1786-1795` |
| 团队有 `externalId`（“外部身份提供方的标识，如 Azure AD 组 ID”） | `team.json` |
| 建团队需要 team `Create`；给团队加上级需要该上级的 `EditAll`（上级为 `Organization` 时豁免） | `TeamGrantAuthorizer.java`（`authorizeParentEdit`） |
| 给团队**新增**默认角色或策略、设置默认 Persona 都只有管理员可做 | `TeamGrantAuthorizer.java`；`TeamResource.java:562-591,827-856`；`adr/2026-10-30-…`、`adr/2026-11-03-only-admins-assign-personas.md` |
| 默认策略：实体负责人对该实体有 `All`；任何人可给无负责人的实体设负责人 | `OrganizationPolicy.json`（`isOwner()`、`noOwner()`） |
| 策略条件函数中没有“按上级团队”限制 `Create` 的条件 | `RuleEvaluator.java` 函数清单 |

### R5.3 三者的职责与映射（选项）

| Keycloak | 建议职责 | OM 映射选项 | 说明 |
| --- | --- | --- | --- |
| Organization（一个） | 本部署服务的企业；决定谁属于本部署 | **O1**：对应 OM 内置 `Organization` 根（只校验，不建团队；可同步显示名，需管理员）；**O2**：在根下建一个 `BusinessUnit` 作为组织根 | O1 与 OM“只有一个 Organization”一致；O2 便于与 OM 中非织境创建的团队分开，并作为 BFF 管辖子树的根（见 R5.5） |
| Group | 组织层级（部门、产线、班组）与岗位组 | 每个组 → OM 团队；路径 → 团队上下级 | 见下方 G1 / G2 与命名、类型两个问题 |
| Role（realm 角色） | 平台职能（`admin`、`ai-engineer`、`business-user`） | 职能团队（005 现状：团队 `admin`、`ai-engineer` 的 `defaultRoles`） | 角色来自直接分配还是组继承由 Keycloak 管理员决定，令牌里都是 `realm_access.roles`（E1）；BFF 只看令牌，与“角色以 Keycloak 为准”、不开 `useRolesFromProvider` 一致 |

**组放在哪里**

- **G1 realm 组**：E1 已实测令牌形状；keycloak-config-cli 现有版本支持；与 Organization 的关系只靠“成员同时属于组织”。
- **G2 组织级组**：层级挂在组织下，语义更贴切；但 26.6 新增、文档未标 supported，令牌需请求组织上下文，声明式导入能力未核实（R5.1 待 E4）。
- 只有一个组织时两者都可行；选 G2 须先过 E4。

**团队命名**（团队名全局唯一，Keycloak 组名只在同级唯一）

- **N1 路径派生名**：团队名由组完整路径派生（显示名用组名）。可读、无需额外凭证；组改名或移动后成为新团队，旧团队残留（R5.6）。
- **N2 组 ID**：团队名或 `externalId` 用 Keycloak 组 ID，改名、移动不变；但令牌 `groups` 只有路径不含 ID（E1），BFF 需另调 Keycloak 管理接口（新增 `query-groups` / `view-users` 类权限与调用）。

**团队类型**（只有 `Group` 能放人，且 `Group` 不能改类型；Keycloak 允许用户属于非叶子组，叶子组以后也可能加子组）

- **T1 约定**：用户只能属于叶子组；叶子组 → `Group`，其余 → `Department`。违反约定时登录报明确错误。叶子组后来加子组时需管理员处理（`Group` 不能改类型）。
- **T2 双层**：每个组 → `Department`，另配一个同名“成员”`Group` 放直接成员。不受叶子 / 非叶子变化影响，团队数量翻倍，OM 界面多一层。

### R5.4 多个 Organization 的异常处理（负责人决定 2026-12-16：一个部署一个组织；本项为 spec 中的异常场景）

建议：部署配置指定唯一的组织别名（如 `CTX_KEYCLOAK_ORGANIZATION`）。登录时：

1. 令牌的组织声明**包含**该组织 → 正常登录，只按该组织处理；用户同时属于其他组织时忽略其他组织，并记录审计日志。
2. **不包含**该组织 → 拒绝登录，返回明确错误（如 `auth.organization_not_member`），不在 OM 建档。
3. realm 中出现多个组织本身不报错（共用 realm 中其他系统可能使用组织），只影响上述判断。

依据：宪法原则 IV“租户标识必须取自签名令牌，跨租户访问默认拒绝”，阶段一例外“单租户、租户隔离由部署边界保证”；Keycloak 成员可属于多个组织（【KC 文档】）。
备选：不包含时允许登录但不同步任何组（宽松，等于不以组织界定本部署用户，不推荐）。

### R5.5 登录同步顺序、失败处理与 BFF 最小权限

> **已被 R12 取代**：第 3 步“按需建团队”与 team `Create`、负责人管辖子树均作废；收窄后的同步顺序见 R12。本节保留为调研记录。

**顺序**（每次织境登录回调与会话刷新）：

1. 校验令牌（现有）；按 R5.4 判断组织，不通过即拒绝。
2. 在 OM 确保用户存在（现有，user `Create` / `ViewAll`）。
3. 按令牌 `groups` 沿路径从上到下确保团队存在：缺失则建，挂到上级，负责人设为 BFF 服务账号；已存在的不改。
4. 成员差异同步：加入应在的、移出不应在的——**只在 BFF 管辖的团队范围内**（组织根子树 + 职能团队），绝不动范围外的团队。
5. 角色同步：按 `realm_access.roles` 同步职能团队成员（现有 R13）。
6. 角色、Persona 由 OM 按团队默认值继承（E2 实测即时生效）；多 Persona 规则按 042 D10。

**失败处理**：

- Keycloak 或 OM 不可用、任一步写失败：沿用 005 R13，登录失败并返回 `upstream.unavailable` / `auth.om_provision_failed`，不静默跳过（否则用户权限与 Keycloak 不一致）。
- 并发首登同一新组：建团队遇“已存在”按幂等处理后重读。
- 团队类型冲突（T1 下用户在非叶子组等）：明确错误，提示管理员调整 Keycloak 组或 OM 团队。

**BFF 服务账号最小权限（3a）**

| 权限 | 用途 | 风险与限制 |
| --- | --- | --- |
| user `Create`、`ViewAll`；team `ViewAll`、`EditUsers` | 现有：建档、成员同步 | `EditUsers` 是全局的，现状下已能把任何人加入任何团队（含 `admin`）。限制只靠 BFF 代码只在管辖范围内操作 |
| **新增** team `Create` | 按需建团队 | 不能按上级限制（无相应策略条件）；不挂上级时团队落在 `Organization` 根下（豁免）。新团队不能自带默认角色、策略、Persona（只有管理员能加），所以扩权不会直接扩大任何人的权限 |
| 管辖子树的上级编辑权（`EditAll`）——**不授予全局 team `EditAll`**，而由“负责人”获得 | 给新团队挂上级 | 由 `om_config.py` 以管理员身份建组织根团队（O2）并把 BFF 服务账号设为其负责人；BFF 建的每个子团队也把自己设为负责人。负责人规则（`isOwner()` → `All`）只覆盖这棵子树，从而把“挂上级、改名、删除”限制在子树内。BFF 建团队时能否同时把自己设为负责人【待 E4 / 集群实测】 |

全局 team `EditAll` 也能实现，但可改任何团队（含 `admin`）的名称、上级等，不推荐。

### R5.6 只在登录时同步的局限（3b）

| 情形 | 后果 |
| --- | --- |
| Keycloak 组改名 / 移动（N1） | 成员下次登录时建新团队并移入，旧团队残留（成员逐步被移出，最终为空）；旧团队上的默认角色、Persona 不会跟到新团队 |
| Keycloak 组删除 | OM 团队残留，成员下次登录时移出 |
| 从未登录过的成员 | 不在 OM 中，不出现在团队成员里；不影响其本人权限，但团队成员列表不完整（影响按团队指派评审人等） |
| 角色或组被撤销 | 织境内由 BFF 每次请求按令牌校验立即生效；OM 中残留至下次登录（005 R13 撤销语义） |

处理选项：

- **S1 接受滞后**：代价最低；在 acceptance.md 已知限制中写明；空团队与默认值迁移靠管理员。
- **S2 管理员手动清理**：提供只读核对（例如列出管辖子树中在 Keycloak 已不存在的组、空团队），清理由管理员在 OM 界面做；需写操作手册，删除前人工确认。
- **S3 定时对账任务**：用 Keycloak 管理接口全量读组与成员，补建、移出、标记残留；可覆盖未登录成员。代价：新增一个无人值守的服务身份（宪法 IV：须登记负责人、单独授权）、Keycloak 读组与成员的凭证、一个定时任务的部署与监控，以及对 Paperclip 共用 realm 的读取范围。
- **S4 Keycloak 事件监听扩展**：实时，但需开发并维护 Keycloak SPI 扩展（宪法 VI 第二级），成本最高。

### R5.7 默认角色与默认 Persona 由谁设置（3c）

OM 2.1.1 只允许管理员给团队新增默认角色、策略或设置默认 Persona（R5.2）。因此 BFF 建出的团队都没有默认值，须另行设置：

- **D1 OM 管理员在 OM 界面设置**：AI 模式下在设置模态框的成员 / 团队与 Personas 分区（仅管理员，调研 A-外壳 §4.1），Classic 下在团队页。灵活，但不可追溯到仓库，环境重建后丢失。
- **D2 声明式配置**：在部署配置中按团队名（取决于 R5.3 的命名方案）写默认角色与默认 Persona，由 `om_config.py` 以管理员身份应用；团队尚不存在时由它先按同一命名规则建出。可复现，但配置与 Keycloak 组结构要一起维护。
- **D3 写在 Keycloak 组属性里**：组织管理员在 Keycloak 组上维护（如 `ctx.persona`），由带管理员身份的部署任务或 S3 对账任务应用到 OM。来源单一（Keycloak），但需要读 Keycloak 管理接口的凭证，且 BFF 自身仍不能应用。

职能团队（`admin`、`ai-engineer`）的默认角色维持 `om_config.py` 写入（005 现状）。

### R5.8 对 Keycloak realm 配置与令牌受众的影响

- **realm 级**：须开启 realm 的 Organizations。`contexture.yaml` 现约定“与 Paperclip 共用 realm，不改 realm 级设置”，这是第一项 realm 级改动；须评估对 Paperclip 登录流程的影响（R5.1 待 E4），并由主协调会话与负责人确认。
- **客户端级**（只在 `contexture-bff`）：组成员映射器（G1：完整路径 `groups`）；组织声明所需的客户端作用域或映射器（形状待 E4）；不加顶层 `roles` 映射器。
- **受众**：不使用 `contexture-bff` 的 client 角色承载任何职能或组织信息（E1：会扩大该用户在其他客户端令牌中的受众）；组织、组成员映射器本身不改变受众【待 E4 确认】。
- **声明式导入**：组织与组织级组能否由 `keycloak-config-cli:6.5.1-26.5.5` 导入待 E4；不支持时需管理接口脚本或升级 config-cli（须走组件版本锁定流程）。组织与组的具体数据属于部署配置（示例见 org-draft），测试用户只在测试模式导入（现有 `test-users.yaml` 约定）。

### R5.9 E4 实测方案（临时 Keycloak 26.8.0，工具箱内，不触碰共享环境；需向主协调会话预约集群）

1. 开启 realm Organizations 前后，Paperclip 式客户端（授权码 + 密码直登）的登录页与流程是否变化。
2. 建组织 `t044-org`，用户加入；`contexture-bff` 加组织作用域 / 映射器后，登录令牌与交换到 `contexture-openmetadata` 的令牌中组织声明的形状（含 id、属性选项）；不请求组织作用域时是否出现。
3. 用户属于两个组织时的声明形状。
4. 建组织级组层级（含子组）与组角色：在令牌中的位置与形状；realm 组成员映射器是否包含组织级组；“Add group role mappings” 是否影响 `realm_access.roles`。
5. 上述映射器是否改变任何令牌的 `aud`。
6. `keycloak-config-cli:6.5.1-26.5.5` 导入含组织、组织成员、组织级组的配置文件的结果。

预计 45 分钟。第 2 节中“BFF 建团队时能否同时把自己设为负责人”需共享 OM，另行预约，只建 `t044-` 实体。

#### E4 / E4c 结果（2026-12-16，临时 Keycloak 26.8.0，工具箱内；脚本 `experiments/e4_keycloak_organizations.py`、`e4c_keycloak_org_followup.py`）

| # | 结论 | 证据 |
| --- | --- | --- |
| 1 | 只开启 realm Organizations、尚无任何组织时，登录流程不变：Paperclip 与 `contexture-bff` 都是一页填用户名与密码 | E4 `1.after.*`；browser 流程在开启前后相同，本来就含 “Organization → Organization Identity-First Login” 一步 |
| 1a | **realm 中只要存在任意一个组织**（即使没有成员、域名也不匹配），所有客户端（含 Paperclip）的浏览器登录都变成两页：先输用户名，再输密码；成员与非成员相同。密码直登（password grant）不受影响 | E4c `a.org_exists_no_members.*`、`a.after_member_added.*` |
| 2 | 组织声明只在请求 `organization` 作用域时出现（`contexture-bff` 上该作用域默认是可选作用域）。默认映射器：`organization: ["t044-org"]`（alias 列表）；打开 `addOrganizationId`、`addOrganizationAttributes`、`addOrganizationDomain` 后为以 alias 为键的对象，值含 `id`、属性与 `domain` | E4 `2.*`；`1.before.organization_scope` |
| 3 | 用户属于两个组织：只请求 `organization` 时登录停在选择组织的页面，无法完成；`organization:*` 返回两个；`organization:<alias>` 只返回该组织 | E4 `3.*` |
| 3a | 非成员请求 `organization:<alias>`：登录成功，但没有 `organization` 声明 | E4c `a.after_member_added.non_member` |
| 3b | 交换到 `contexture-openmetadata` 的令牌不带 `organization` 声明 | E4 `*.exchanged.*` |
| 4 | 组织级组可嵌套；成员与角色只能经组织 API 管理（`/organizations/{id}/groups/...`），普通组 API 返回 400 “Cannot access/manage organization related group via non Organization API”；组织级组不出现在 realm 组列表、用户组列表与 `groups` 声明中 | E4 `4.*` |
| 4a | 另加 “Organization Group Membership” 映射器（`oidc-organization-group-membership-mapper`）且请求 `organization:<alias>` 时，组出现在 `organization.<alias>.groups`（完整路径）；`addGroupRoleMappings=true` 时组角色出现在 `organization.<alias>.realm_access.roles`，不进入顶层 `realm_access` | E4c `b.*` |
| 5 | 以上所有变体都不改变任何令牌的 `aud` | E4 / E4c 全部令牌 |
| 6 | `keycloak-config-cli:6.5.1-26.5.5` 导入：退出码 0，`organizationsEnabled` 生效，但 `organizations` 被静默忽略（导入后 0 个组织）。组织不能用现有工具声明式导入，需管理接口脚本或升级 config-cli（走组件版本锁定流程） | E4 `6.config_cli_import` |

**对设计的影响**（供 spec / plan 使用，不改变负责人已定的 G1）：

- BFF 登录请求 `openid organization:<部署配置的 alias>`；令牌中没有该组织即按 R5.4 拒绝登录。不要只请求 `organization`（多组织用户会卡在选择页）。组织判断只在 BFF 登录时做，交换令牌中没有组织声明。
- **开启并建立组织会改变共用 realm 中所有客户端的登录页**（1a）。这是提交负责人决定“开启 realm Organizations”时的主要代价：Paperclip 用户登录体验改变；织境的测试登录辅助（`tests/support/keycloak.py` `submit_login`，假设一页）与 e2e 登录步骤要适配两页流程；织境登录主题要覆盖用户名页。若要避免，可在 browser 流程中禁用 “Organization” 子流程（realm 级流程改动，未实测）。
- G2 若以后启用：需组织组映射器，BFF 从 `organization.<alias>.groups` 读组；组角色不在顶层 `realm_access`，职能角色仍应放在 realm 角色上。
- 组织与组织成员的配置：config-cli 6.5.1 不支持，需管理接口脚本或升级。

#### E4b 结果（2026-12-16，共享 OM；**替身身份实测，BFF 实际授权以 plan 中的最小权限为准**；脚本 `experiments/e4b_team_owner_subtree.py`）

替身 `t044-user` 只持有 `t044-role`（`t044-policy`：team `Create`），其余权限来自 OM 默认策略；管理员建 `t044-root`（BusinessUnit，负责人 = 替身）与无负责人的 `t044-foreign`。

| # | 操作（替身） | 结果 |
| --- | --- | --- |
| 1 | 在 `t044-root` 下建 Department 并设自己为负责人；再在其下建 Group 并设自己为负责人 | 201、201；负责人、上级均如请求 |
| 2 | 建团队不指定负责人 | 201，`owners` 为空（不会自动设为创建者） |
| 3 | 不指定上级 | 201，落在 `Organization` 根下（无法用策略限制） |
| 4 | 挂到非自己负责的 `t044-foreign` 下 | 403 “operations [EditAll] not allowed” |
| 5 | 修改自己负责的 Group 的成员 | 200（不需要 `EditUsers`） |
| 6 | 给自己负责的 Group 设 `defaultRoles` | 403 “is not admin” |

结论：R5.5 的“负责人子树”方案可行——team `Create` + 组织根负责人即可在子树内建团队、设自己为负责人、改成员，并被挡在子树外；默认角色仍只能由管理员（D2 的 `om_config.py`）设置。两个限制要由 BFF 代码保证：建团队时总是带上级与负责人（否则落到 `Organization` 根下且无负责人）。另：负责人已能改自己团队的成员，BFF 现有的全局 team `EditUsers` 是否可以收回，留 plan 评估。

清理：按精确前缀列出 6 个团队、`t044-role`、`t044-policy`、OM 与 Keycloak 的 `t044-user`，与创建清单一致后逐个按名称删除；复核前缀为空。前后快照一致（含 BFF 服务账号角色、`ContextureUserProvisioner` 与 `ContextureSourceManager` 的策略）。

### R5.10 待负责人确认（负责人决定 2026-12-16 后的剩余项）

- ~~O1 / O2；G1 / G2；N1 / N2；T1 / T2；S1–S4；D1–D3；是否预约 E4~~：已定，见本节开头的决定表。
- 开启 realm Organizations 这一 realm 级改动（共用 realm）：E4 已有结果——只开启不变，但一旦建立组织，所有客户端（含 Paperclip）的浏览器登录变为“先输用户名、再输密码”两页（R5.9 E4 结果 1a）。**负责人决定 2026-12-16：现在就在云端开启**，已执行，见 R8。
- R5.11：系统默认 Persona 是否在示例配置中设置（示例配置暂定不设）。残留 `defaultPersona` 的处理已定：**负责人决定 2026-12-16：采用 P2**。

### R5.11 系统默认 Persona 与 `defaultPersona` 残留（与 042 联动；042 负责人决定 2026-12-16 经主协调会话转达）

**042 的决定**：OM 返回的 `defaultPersona` 等于系统默认 Persona（`persona.default = true`）时，织境视为“未选择”，按 D10 丁处理（持有多个 Persona 时首次弹出选择，不自动回写）。依据 `UserRepository.java:838-848`；已知代价：本人恰好选了系统默认 Persona 时下次登录仍会被询问。042 依据见其 om-parity §1.1（提交 `dd839fa`，仅本地）。

**OM 2.1.1 源码事实**（`openmetadata-service/src/main/java/org/openmetadata/service/` 下）

| # | 事实 | 出处 |
| --- | --- | --- |
| 1 | 单个用户读取（含 `loggedInUser`）时，本人没有 `defaultPersona` 就返回系统默认 Persona，不区分来源；**批量列用户**时不回落（只返回本人设置的） | `jdbi3/UserRepository.java:553-554,838-848`；`:1413-1441` |
| 2 | 本人原本没有 `defaultPersona` 时，把它写成系统默认 Persona **不会被保存**（视为系统给的默认值，不记变更）。所以“本人选了系统默认”在 OM 里本来就记不下来，042 的已知代价与 OM 行为一致 | `jdbi3/UserRepository.java:2238-2264` |
| 3 | 用户离开团队只改团队与用户的成员关系，**不清理**本人的 `defaultPersona`；写入 `defaultPersona` 时只校验 Persona 存在，不校验是否仍持有 | `jdbi3/TeamRepository.java:1854-1880`；`jdbi3/UserRepository.java:340-346` |
| 4 | “持有 Persona”的判断包含本人的 `defaultPersona`。因此残留的 `defaultPersona` 仍算持有：可经请求头切换到它，非管理员也能读它的 Persona 上下文 | `security/policyevaluator/SubjectContext.java:77-82`；`aicontext/PersonaContextAccess.java:57-66` |
| 5 | 本人设置 `defaultPersona`：已持有的不需要管理员，未持有的需要管理员；清空（设为空）不算授予 | `resources/teams/UserResource.java:1391-1402,1466-1472` |
| 6 | 删除 Persona 时 OM 会删掉所有用户指向它的 `defaultPersona` | `jdbi3/PersonaRepository.java:432-450` |
| 7 | 没有当前 Persona 且回落后仍为空时，Persona 上下文返回 404 “No active persona is configured”（E2 实测与源码一致） | `aicontext/PersonaContextAccess.java:68-80`；R3 E2 |

【待实测】鉴权主体加载用户时是否走事实 1 的回落：若走，则没有本人 `defaultPersona` 的用户都会“持有”系统默认 Persona（事实 4）。

**对 044 示例配置的影响**

- 示例配置维持**不设**系统默认 Persona（org-draft §0，配置项）。不设时，没有本人 `defaultPersona` 的用户读到空值，042 同样视为“未选择”，两种配置下 D10 丁的行为一致。
- 若某个部署设置了系统默认 Persona：所有未自选的用户在 OM 中都回落到它；是否还会因此“持有”它取决于上面的待实测项。设置与否作为部署配置项写入 spec，与 042 联调核对。

**系统默认 Persona 的取舍（2026-12-16，回应 042 联调需求）**

- 044 示例配置**不设**系统默认 Persona。理由：044 的能力（团队同步、团队默认 Persona）不依赖它；不设时没有本人 `defaultPersona` 的用户读到空值，行为最简单；设了以后它对所有用户生效，并可能让所有人都“持有”它（上面的待实测项），与按岗位分配 Persona 的做法冲突。
- 因此 042 集成测试中“系统默认 Persona 视为未选择”这一场景在 044 夹具下**不适用**。如需覆盖，按主协调会话的建议：由 042 集成测试在共享 OM 上临时把一个测试 Persona 设为系统默认，测完恢复；这是影响所有用户的全局写操作，须由主协调会话排队执行，044 不执行。
- 部署方要设系统默认 Persona 时，作为部署配置项（spec 写明），不影响 044 的同步逻辑。

**岗位变动后的 `defaultPersona` 残留**

情形：用户在岗位组“质量工程师”时本人选了“质量工程师” Persona（写入本人 `defaultPersona`），后来在 Keycloak 中离开该岗位组。BFF 下次登录把他移出 OM 的 Group 后，`inheritedPersonas` 不再有它，但本人 `defaultPersona` 仍指向它（事实 3），并且仍算持有（事实 4）。

**负责人决定 2026-12-16：采用 P2**（不清理，织境侧当作未选择；042 FR-030 / FR-036，提交 `dc572ca`）。原 P1（登录同步时由 BFF 清空）作废，已从本节删除。E4 不加测 BFF 修改他人 `defaultPersona` 的权限。

- 044 在登录同步中**不清理**本人的 `defaultPersona`，OM 中保留残留值；BFF 服务账号**不需要**修改他人 `defaultPersona` 的权限。
- 织境只按直接分配 ∪ 团队继承（`personas ∪ inheritedPersonas`）判定是否持有；残留值与系统默认 Persona 一样视为“未选择”，不回写。不能用 OM 的“持有”定义判断，因为它包含 `defaultPersona` 本身（事实 4）。

**已知限制**（后续写入 spec 与 acceptance.md）：残留的 `defaultPersona` 在 OM 中仍算持有。用户仍可经请求头 `X-OpenMetadata-Persona` 切换到该 Persona，并可读取它的 Persona 上下文（事实 4），直到本人改选或管理员在 OM 中清理。

## R6. 与 042 的跨特性约定（主协调会话转达，2026-12-16）

| # | 约定 | 044 的处理 |
| --- | --- | --- |
| 1 | 联调夹具：两个 Persona 的用户、一个 Persona 的用户、无 Persona 的用户；带子域的领域与名称前缀相同的兄弟领域；无领域资产 | 写入 org-draft §0.1（F1–F6），并作为 044 spec 的测试数据要求 |
| 2 | BFF 数据库迁移编号（更正版）：合并顺序 044 先于 042。044 如需迁移用 `0002`，`down_revision` 指向 `0001_sessions`；042 合入前把自己顺延为 `0003` | 预计**不需要** BFF 迁移：机制 A 的登录同步不在 BFF 库中保存状态（组织、组、角色都取自令牌，团队与成员保存在 OM，组织别名来自部署配置）。plan 中最终确认并告知主协调会话 |
| 3 | 公共契约 `bff.yaml`：042 升到 0.4.0，只新增 | 044 如需改动，只在自己的资源段追加，版本号交主协调会话协调 |
| 4 | OM 调用公共规则：042 `specs/042-ai-shell/contracts/om-client-rules.md` | 该文件 §1 规定后台任务与服务账号调用（如 `OmUserSync`）不经 `OmClient`、规则不适用。044 的登录同步以 BFF 服务账号执行，属于这一类；若 044 另有以用户会话经 `OmClient` 发起的调用，则须遵守该文件 |


## R7. Q7a 采集方案（待主协调会话确认后执行；2026-12-16）

目标：按 005 把 QMS、数仓（`mock_dw`）接入云端 OM 并统一三个真实服务的命名，为资产归属与 042 联调夹具（org-draft §0.1）提供真实表。共享环境写操作，确认前不执行。

**1. 先只读核对（不读 Secret、不读 `.env.local`）**

- `kubectl -n mock-sources get pods,svc`：`mock-mes`、`mock-qms-rw` 是否就绪；`kubectl -n contexture get svc doris-fe-service`。
- `make cloud-om-inventory` 导出 OM 快照（`tools/om_inventory.py`，031 已用），作为前后比对基线；另跑 `experiments/q8_om_services_readonly.py`（只发 GET）。
- 库与表是否已有数据：不连库（需要只读账号密码）。以 005 流程第 2 步“测试连接”（`GetSchemas`、`GetTables`）作为核对，失败即停止。

**2. 连接信息从哪里来**

005 的正规流程是人在织境“数据源管理”中填写只读账号；密码只存在于 Secret `mock-sources/mock-readonly`（`mes-meta-ro`、`qms-meta-ro`）与 `mock-sources/mock-dw-reader`（`password`），由 `testdata/deploy/secrets.sh` 生成。本地由 `make ports`（`tools/ports.sh`，只针对 kind）显示；云端没有对应的显示工具；005 的集群集成测试（`services/bff/tests/integration/test_sources_cluster.py`）在工具箱内直接读 Secret。可选：

- **甲（推荐）**：主协调会话或负责人在织境界面以 `engineer1` 按 005 quickstart 场景 B 操作，密码由主协调会话自行取得后填入。044 会话不接触密码，只做前后只读核对。
- **乙**：044 写工具箱脚本，以 `engineer1` 调 BFF `/bff/v1/sources`（与界面同一接口），密码在工具箱内从上述 Secret 读取、不打印。需要主协调会话明确批准“工具箱内读这两个 Secret”。

主机与库（与 005 quickstart、集成测试一致）：MES `mock-mes.mock-sources.svc:3306`，库 `mes`；QMS `mock-qms-rw.mock-sources.svc:5432`，库 `qms`，Schema 过滤 `^public$`；数仓 `doris-fe-service.contexture.svc:9030`，库 `mock_dw`。元数据计划不设定时（`cron: null`），手动运行一次；不建视图血缘任务。

**3. 服务命名**

- **建议**：沿用 005 quickstart 的服务标识 `mock-mes`、`mock-qms`、`mock-dw`（显示名“MES 生产执行系统”“QMS 质量管理系统”“数据仓库”）。`mock-` 表明来源是模拟库，与真实客户系统区分；与文档、e2e 中的写法一致。
- 备选：`mes`、`qms`、`dw`（更短，但看不出是模拟数据）。

**4. 现有 `ctx031-mes`**

- 它是 031 升级验收时经 005 流程建的 MES 服务（13 张表，无领域），031 acceptance 引用过；仓库中的测试代码不引用它（`grep ctx031-mes` 只命中 031 acceptance 与本特性文档）。
- 005 接口没有删除数据源；OM 服务也不宜改名（改名会改变其下所有表的 FQN，2.1.1 是否支持服务改名未核实）。
- **建议**：本窗口新建 `mock-mes`，**保留** `ctx031-mes` 不动；新服务核对通过后，删除 `ctx031-mes` 作为单独一步，由负责人确认后以 OM 管理员身份按精确名称硬删除（连同其采集任务）。删除不可逆：其上的人工治理属性与采集历史会丢失。
- 备选：直接沿用 `ctx031-mes` 作 MES 服务，只新建 QMS 与数仓（命名不统一）。

**5. 对 006 `devtest-*` 与 `mockfactory om-import` 的影响**

- 不修改、不删除 `devtest-*` 与 006 的测试域；`om-import` 按 `devtest-` 服务名与标记标签识别自己的数据，新服务不在其范围内。
- 新增真实表与 `devtest-*` 同名（如 `inspection_record`），搜索结果会多出同名表（现状 `work_order` 已是如此，031 acceptance 3.3）。006 的集群测试多为 BFF 与 OM 自身结果对比，预计不受影响；执行后跑一次 `make cloud-e2e` 回归，以实际结果为准。
- 042 联调夹具 F6 依赖 `devtest-dw` 保持无领域（org-draft §0.1）。

**6. 执行身份**

- 采集：`engineer1`（`ai-engineer`，团队默认角色 `ContextureSourceManager`），经织境界面或 BFF 接口，与 005 一致；不使用 `om_config.py` 或 OM 管理员。
- 前后只读核对：BFF 服务账号（q8 脚本）与 `om-inventory`。
- 删除 `ctx031-mes`（如获批）：OM 管理员，按精确名称，单独确认。

**7. 预计耗时**：只读核对约 10 分钟；三个服务各建源、测试连接、运行一次采集约 5 分钟，共约 15–20 分钟；核对金标准（MES 13/79、QMS 7/53、数仓 8/66）与前后快照比对约 10 分钟。合计约 40 分钟，不含 `cloud-e2e` 回归。

**8. 回滚**：新建的三个服务按精确名称由 OM 管理员硬删除（连同采集任务与 Airflow DAG），然后以 `om-inventory` 比对确认回到基线。保留 `ctx031-mes` 时，回滚不涉及它。

**执行结果（2026-12-16，方案乙：负责人在 044 会话中直接放行工具箱内读取 `mock-readonly` 的 `mes-meta-ro`、`qms-meta-ro` 与 `mock-dw-reader` 的 `password`；脚本 `experiments/q7a_ingest_sources.py`）**

- 以 `engineer1` 两页浏览器登录 BFF（`support.cluster.keycloak_login` 已兼容），按“测试连接 → 保存（每天 02:00）→ 立即运行”接入，三个服务的必需测试项全部通过（非必需项 `GetQueries` 在 MES、QMS 未通过，与 005 现状一致），首次运行均为 success（42 / 31 / 34 秒）。
- 表数 / 字段数：`mock-mes` 13 / 79，`mock-qms` 7 / 53，`mock-dw` 8 / 66，与 003 金标准一致。密码只在工具箱进程内使用，未打印、未落盘。
- 后核对（`om-inventory` 与 13:10Z 基线比对）：缺失 0、重复 0、原有条目无变化（`ctx031-mes`、`devtest-*` 未动）；新增 40 条全部属于三个新服务（3 服务、3 库、3 Schema、28 表、3 采集任务）；`tableColumn` 搜索计数 283 → 481，增量 198 = 79 + 53 + 66。工具的“结论：失败”来自它把任何新增都视为异常（为升级比对设计），本次不适用。

**之后（不在 Q7a 内）**：领域“生产”“质量”及示例子域、兄弟领域的创建与归属（org-draft §0、§0.1），以 OM 管理员身份执行，另行提交方案。

## R8. 共享环境手工改动登记（游离于仓库之外；**044 合入前必须改为脚本化配置**）

| 项 | 内容 |
| --- | --- |
| 时间 | 2026-12-16 约 13:20Z（E5 运行） |
| 决定 | 负责人 2026-12-16 在 044 会话中直接决定“现在就在云端打开”；主协调会话已登记 |
| 执行身份 | 云端工具箱内的 `contexture-provisioner` 服务账号（toolbox-env 注入，realm-management 含 `manage-realm`）；脚本 `experiments/e5_enable_organizations.py` |
| 改动 | 共享 realm `digital-workforce`：① `organizationsEnabled` false → true（`PUT /admin/realms/digital-workforce`，请求体只含 `realm` 与 `organizationsEnabled`）；② 新建组织“示例零部件厂”，alias `demo-factory`，无域名、无成员 |
| 前后核对 | 执行前只记录了 `organizationsEnabled`（false）、组织列表（未开启时 404）与 `contexture-bff` 登录首页输入框（用户名 + 密码一页）；执行后：`organizationsEnabled` true，组织列表只有 `demo-factory`，登录首页只剩用户名。**执行前没有做 realm 全量快照**（主协调会话要求的“其余设置完全一致”无法逐项对比），已补做执行后的只读全量快照（`experiments/e5b_realm_snapshot_readonly.py`：realm 标量设置、browser 流程、客户端、客户端作用域、默认作用域），作为以后比对的基线；browser 流程与临时 Keycloak 默认结构一致。realm 未开启管理事件（`adminEventsEnabled` false，管理事件接口对 provisioner 返回 403），无法用事件日志佐证改动范围 |
| 影响 | realm 中存在组织后，**所有客户端的浏览器登录**变为两页：先用户名、再密码（R5.9 E4 结果 1a）。密码直登不受影响 |
| 回滚 | 以 provisioner 身份：`GET /admin/realms/digital-workforce/organizations?search=demo-factory` 取 id → `DELETE /admin/realms/digital-workforce/organizations/{id}` → `PUT /admin/realms/digital-workforce`，请求体 `{"realm": "digital-workforce", "organizationsEnabled": false}`。删除组织后登录即恢复一页（E4c：开启但无组织时登录不变） |
| 重新部署 | 现有 keycloak-config-cli 配置不声明 `organizationsEnabled`、也不能导入组织（E4 结果 6），重新部署不会覆盖也不会重建这两项 |

**044 tasks 必须包含**（主协调会话 2026-12-16 要求）：

1. 脚本化创建组织：以管理接口脚本（或升级后的 config-cli）声明 realm `organizationsEnabled` 与组织（alias 来自部署配置），幂等，纳入部署流程；替换本次手工改动。
2. 两页登录适配：`tests/support/keycloak.py` 的 `submit_login`（假设一页；临时 Keycloak 若建组织即失效）与 Playwright e2e 的登录步骤改为兼容“先用户名、再密码”。`tests/support/cluster.py` 的 `keycloak_login` 已兼容两步登录。织境登录主题覆盖用户名页。

Paperclip 与织境共用该 realm，其浏览器登录同样变为两页；负责人 2026-12-16 确认目前没有 Paperclip 在用。

**044 实施后的处理（T036，2026-12-17）**

- 两页登录适配（上面第 2 项）：已完成——`tests/support/keycloak.py` 的 `submit_login` 兼容两页（T033），e2e 登录辅助函数原本已兼容，另加两页主题与非成员用例（T034、T035）。
- 组织成员关系：共享环境 `demo-factory` 组织中测试账号（admin1、engineer1、user1）的成员关系，此后由 `make cloud-seed`（`tools/keycloak_test_org.py`，测试专用，幂等只增不删）维护；`outsider1` 专门不加入。组织不存在时该脚本也会按别名创建（测试环境）。
- 上面第 1 项（realm `organizationsEnabled` 与正式组织的脚本化创建、纳入部署流程）以及领域的脚本化：按负责人 2026-12-16 决定移交另行初始化特性（spec Out of Scope），不在 044 内完成；在该特性交付前，本节登记的手工改动继续有效，回滚方法不变。

## R9. 领域方案的输入：OM 按用户所选领域在服务端缩小列表（042 R8a 转达，2026-12-16 本会话复核源码）

**事实**（OM 2.1.1，`openmetadata-service/src/main/java/org/openmetadata/service/` 下）

- 每个请求在 `security/JwtFilter.java:440-463` 解析用户已保存的所选领域（`ActiveDomainContext.resolve` → 用户的 `defaultDomain`）；bot 令牌与个人访问令牌不带这一项。
- 列表接口经 `resources/EntityResource.java:797` → `util/EntityUtil.java:1099` `addDomainQueryParam` → `jdbi3/DomainNavFilter.java` 缩小结果：实体支持领域、且调用方没有显式传 `?domain=` 时生效。源码注释说明这是显示偏好，不是访问控制，不阻止按名称或 ID 直接读取。团队、数据产品、服务概览列表也走这个钩子（`TeamRepository.java:715` 等）。
- 搜索（`/search`）不走这个钩子，不在服务端缩小。

**对 044 的影响**

1. 织境经 BFF 以用户交换令牌调用 OM（不是 bot），所以用户在 OM 中选定领域后，005 的数据源列表等**只列出该领域的服务**；没有领域的服务不出现在列表中。
2. 因此 Q7a 接入的 `mock-mes`、`mock-qms`、`mock-dw` 在接入完成后要按示例配置（org-draft §0，方案甲）设领域：MES → 生产，QMS → 质量，数仓 → 质量。这一步算在 044 的领域方案里（以 OM 管理员身份执行，见 R11 的 E7，已于 2026-12-16 执行）。
3. 夹具 F6（无领域资产 `devtest-dw.dwd_inspection_value`）复核：选定领域后它不在列表接口中出现，但仍能经 `/search` 搜到；这正是 F6 要验证的“选中‘质量’时被排除”的对象之一——列表靠服务端缩小，搜索靠 042 OM 调用规则 §3 第 7 行附加的领域过滤。F6 保留，042 的断言需区分列表接口与搜索接口两条路径。
4. `ctx031-mes` 与 `devtest-*` 不设领域时，选定任一领域的用户在列表中看不到它们（`devtest-*` 的领域只在表级，服务级没有领域）。这是预期行为，在 spec 与 acceptance 中说明。

## R10. E6：表级领域覆盖服务继承的领域（夹具 F4、F5；2026-12-16 共享 OM，只用 t044- 实体，脚本 `experiments/e6_table_domain_override.py`）

管理员（工具箱 provisioner）建领域 `t044-quality`（含子域 `t044-quality.t044-incoming`）、兄弟领域 `t044-quality-system`，以及无连接的服务 `t044-svc`（服务级领域 `t044-quality`）与两张描述含“检验”的表。

| # | 操作 | 结果 |
| --- | --- | --- |
| 1 | 建表后读取领域 | 两张表都继承 `t044-quality`（`inherited: true`） |
| 2 | 表 1 的 `domains` 改为子域（JSON Patch replace） | 200；领域为 `t044-quality.t044-incoming`，不再标为继承 |
| 3 | 表 2 改为兄弟领域 `t044-quality-system` | 200；领域为 `t044-quality-system` |
| 4 | 搜索“检验”，按 042 规则 §3 第 7 行过滤（term `D` 或 prefix `D.`） | 选 `t044-quality`：只有表 1（含子域、排除前缀相同的兄弟领域）；选 `t044-quality-system`：只有表 2 |

结论：OM 2.1.1 允许在表级覆盖从服务继承的领域，F4、F5 可按 org-draft §0.1 在 QMS 服务归“质量”的前提下逐表设置；042 的前缀规则在真实索引上成立。清理：按精确前缀列出 1 个服务、3 个领域，与创建清单一致后逐个按名称删除，复核为空。

## R11. E7：给 mock-* 数据源设领域（**已执行**，2026-12-16 第二个集群窗口；脚本 `experiments/e7_mock_service_domains.py`）

- **方案（负责人已确认方案内容）**：
  - 新建 Source-aligned 领域 `production`（生产）和 `quality`（质量）。
  - `mock-mes` 归 `production`；`mock-qms`、`mock-dw` 归 `quality`。
  - 不动 `ctx031-mes` 和 `devtest-*`，不建示例子域“来料检验”“质量体系”。
  - 领域已存在或服务已有领域时停止，不覆盖。
- **放行**：自动审核要求负责人直接放行。第一个窗口内未获放行，顺延；负责人随后在 044 会话直接放行（原话“执行”），主协调会话另开窗口执行。
- **执行身份**：工具箱 provisioner（OM 管理员），经 `ctx_toolbox_run` 在工具箱 Pod 内执行。
- **结果**：

| 步骤 | 结果 |
| --- | --- |
| 执行前快照 22:38:16Z | 238 条；与第一个窗口的 `om_pre_domain.json` 比对差异 0（窗口之间无人改动） |
| 服务执行前 | 三个服务的 `domains` 都为空 |
| 建领域 | `production`、`quality`，类型均为 Source-aligned |
| 服务执行后 | `mock-mes` = `production`；`mock-qms`、`mock-dw` = `quality` |
| 表继承抽查 | `mock-mes.default.mes.work_order` → `production`；`mock-qms.qms.public.inspection_record`、`mock-dw.default.mock_dw.dwd_inspection_value` → `quality` |
| 执行后快照 22:39:35Z | 240 条；缺失 0、重复 0、变化 0，新增 2（`domains:production`、`domains:quality`），结论通过 |

- om-inventory 不记录服务的 `domains` 字段，所以三个服务的领域变化不在比对结果里；这一变化由 E7 脚本在执行前后直接读取 OM 核对。
- **回滚办法**：移除三个服务的领域，再按精确名称删除两个领域。
- **R8 补充**：这两个领域与服务归属是共享环境的手工改动，044 合入前由初始化脚本（R12）声明式产生同样结果。

## R12. 负责人决定 2026-12-16：044 收窄范围（经主协调会话转达；取代 R5 中 BFF 建团队的方案）

**平台代码只保留三项**

1. **成员同步**：扩展 005 现有 `adapters/om_users.py` 的 `sync`。
   - 登录时按令牌 `groups`（Keycloak realm 组完整路径，按 N1 派生 OM 团队名）同步用户的团队成员关系；realm 角色对应的职能团队（现有 `admin`、`ai-engineer`）一并同步。
   - 只做加入和移出，不在登录时建团队；BFF 服务账号不新增 team `Create`。
   - 组在 OM 中没有对应团队时跳过，记日志和审计，不阻断登录。
2. **组织校验**：请求 `organization:<部署配置的别名>` 作用域。令牌中没有该组织就拒绝登录（R5.4 异常场景）。依据：E4c，非成员请求 `organization:<alias>` 能登录，但令牌中没有组织声明。
3. **两页登录适配**：测试与 e2e 适配两页登录，包括 Playwright 登录步骤和临时 Keycloak 的 `submit_login`（R8）。

**交给配置或初始化脚本，不写平台代码**

- **Keycloak**：组织、组、角色、`groups` 映射器，由管理员手动配置或用初始化脚本配置。组织无法通过 config-cli 6.5.1 导入（E4），要用管理接口脚本创建。
- **OM**：
  - 按 Keycloak 组树预建团队。
  - 团队默认角色、默认 Persona、Persona、领域和资产归属，扩展 `om_config.py` 或单独写初始化脚本，从声明式配置读取（D2）。
- **示例数据**：示例配置、测试用户和 F1–F6 夹具用同一套初始化脚本，并标注为测试环境专用。

**作废（保留为调研记录）**

- R5 中 BFF 登录时建团队、BFF 作为负责人管辖组织根子树、team `Create` 授权。E4b 的结论保留为调研记录。
- S1 + S2 简化为：新增组后重跑初始化脚本，在此之前该组的成员同步会被跳过。

**对已有调研的影响**

- R5.5 的失败处理中，“建团队并发”与“团队类型冲突”两项不再由 BFF 处理；后者改由初始化脚本按 T1 校验。
- R5.6 的局限仍然存在。组改名或移动后，新路径在 OM 中没有团队，同步被跳过，要等重跑初始化脚本。
- R8 中“组织创建脚本化”由初始化脚本承担。

**负责人决定 2026-12-17（044 spec 评审）**

- 初始化脚本（Keycloak 组织、组、映射与 OM 团队、默认值、Persona、领域、资产归属的声明式预建，测试示例配置与 F1–F6 夹具，以及 R8、R11 手工改动的脚本化）另行特性交付，044 不做。
- 其余四项按 spec 默认：组织别名在所有环境必填；对应团队不能放成员时跳过并记录；令牌没有组声明时移出所有组织团队；配置外对象是否删除随初始化脚本移出。
- 044 平台代码只剩两项：成员同步与组织校验。另有测试的两页登录适配；测试所需的组织、组与团队由测试自行准备。

## R13. plan 阶段决定（2026-12-17）

| 项 | 决定 | 依据 / 备选 |
| --- | --- | --- |
| 组路径映射器 | 写进现有 `contexture.yaml`（`contexture-bff` 客户端的组成员映射器，完整路径） | 负责人决定 2026-12-17；备选“交给初始化特性或手工”未采纳 |
| 测试账号的组织成员关系 | 测试模式下由 `tools/keycloak_test_org.py`（经 `tools/seed.py`，即 `make seed` / `make cloud-seed`）以已有 `contexture-provisioner` 服务账号创建组织并加入测试账号；测试专用，初始化特性交付后由它取代 | 负责人问“能否用默认的 Keycloak 超级管理员完成初始化”：部署已有 bootstrap 管理员（`<release>-keycloak-admin`，导入 Job 使用）和带 realm-management 权限的 `contexture-provisioner`（E5 即用它建组织），无需新账号；选后者以免脚本持有超级管理员凭证 |
| 组织别名配置 | BFF 新增必填 `CTX_KEYCLOAK_ORGANIZATION`；授权请求 `scope=openid profile email organization:<alias>` | spec 决定“所有环境必填”；E4 第 3 项（不请求裸 `organization`） |
| 团队名派生 | `alias` 为组织根；组团队名 = `alias` + `--` + 各段（contracts/team-name-derivation.md） | `.` 会让 FQN 加引号；`/` 在 URL 中会被编码为 `%2F`，有的服务器会拒绝；中文、空格的按名读取待集成测试核实 |
| 同步范围判定 | 名称前缀 `alias--` + 职能团队 | 避免逐级读取上级团队；前缀由派生规则保证 |
| 成员写入方式 | 加入：团队 JSON Patch（005 现有）；移出：`DELETE /teams/{id}/users/{userId}`；当前团队来自 `GET /users/name/{u}?fields=teams` | OM 2.1.1 `TeamResource.java` `deleteTeamUser`，与 PATCH 同为 `EDIT_USERS`，不扩权 |
| FR-010 更正 | 不记录“用户还属于其他组织” | 只请求 `organization:<alias>` 时令牌只含本组织（E4 第 3 项），BFF 无从得知；spec 已更正 |
| 审计契约 | `resource.kind` 加 `team`，新增可选 `reason` | 现有 schema `additionalProperties=false`，无处放原因码；向后兼容 |
| 刷新时组织校验失败 | 沿用刷新失败的现有处理（删除会话） | 不新增错误码 |
| 测试脚本按别名查找组织 | 列出全部组织后在本地按 `alias` 精确匹配，不用 `search` 参数 | Keycloak 26.8 文档中 `search` 按名称和域名搜索，是否匹配别名未核实（speckit-analyze U2，2026-12-17） |
| 两页登录 | 只需改 `tests/support/keycloak.py` `submit_login`；`tests/support/cluster.py` 与 Playwright `helpers/login.ts` 已兼容两页 | 代码核对 2026-12-17 |
| 登录主题 | 现有 `contexture` 主题脚本已分别处理用户名与密码节点；e2e 核对两页外观，有问题在主题内修复，不做原型 | `extensions/keycloak/themes/contexture/login/resources/js/contexture.js` |

**待实测（tasks 中以集成测试覆盖）**：刷新后的令牌是否保留 `organization` 声明（作用域随会话保留，【推断】）；中文、空格与 `--` 团队名的按名读取。

