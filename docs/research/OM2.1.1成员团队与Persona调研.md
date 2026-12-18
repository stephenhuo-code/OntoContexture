# OM 2.1.1 成员、团队与 Persona 调研

2026-12-18 · 供 Phase 2 的 045、046、047、043 使用。本文核对织境 `cc488f1` 与锁定的 OpenMetadata `69b4f4211cb35ae92d48a50c3f1d3da073520db7`。本轮为静态核对，未连接共享环境。下文历史实测均附出处，待验证项不能作为验收结论。

**最影响设计的发现**是 OM 的 Persona 详情展示直接分配的用户，织境 044 主要通过团队继承分配 Persona。某 Persona 的用户页为空，仍可能有员工通过团队持有它。展示、撤销和验收都应区分这两条路径。另一个约束是 OM 对 Persona 写入明确检查管理员身份，仅凭织境的 admin 角色不能确定能否保存。

## 1. 证据索引与范围

以下行号按本仓库锁定版本定位。界面源码仅作行为比对，生产实现通过 BFF 调用公开接口。

- UI 以 [Profile](../../third_party/openmetadata/src/openmetadata-ui/src/main/resources/ui/src/components/discovery/personal-space/Profile/) 为根。
- 服务端以 [service](../../third_party/openmetadata/src/openmetadata-service/src/main/java/org/openmetadata/service/) 为根。下表的资源类在 `resources/teams/`，仓储类在 `jdbi3/`，接口路径以 `/v1` 为前缀。仓储代码用于核对语义，织境不访问 OM 库表。
- 织境以 [BFF](../../services/bff/src/contexture_bff/) 为根。依据 [044 的最终范围](../../specs/044-identity-alignment/spec.md)、[042 的持有和选择规则](../../specs/042-ai-shell/spec.md) 与 [ADR-0003 §5](../adr/0003-前端架构与管理端策略.md)。下文列出的 OM 能力不自动进入产品范围。

## 2. 用户、团队、角色与 Persona 的来源

| 对象 | 当前读写和同步规则 | 对复刻的影响 |
| --- | --- | --- |
| 组织与账号 | 登录回调和会话刷新校验本部署组织。按用户名在 OM 查找、按需建档。044 验收记录另列 Bearer 直调未做该组织检查的限制 | 047 展示 OM 已建档用户，不能保证覆盖全部企业员工。新入口须验证实际会话和授权路径 |
| 团队成员 | Keycloak 组完整路径映射到“组织别名 + 各段前缀 `--`”。只加入已存在的 Group。组织组缺失或类型不符时跳过并审计。成员移出范围限本部署前缀与两个职能团队 | 直改这些 OM 成员关系可能在下次登录或刷新被覆盖。缺失 `groups` 也会移出同步范围内不再匹配的组织团队，排查时先查同步审计 |
| 角色与策略 | 织境 `admin` 和 `ai-engineer` 映射到职能团队，通过团队默认角色获得 OM 能力。OM 的 `isAdmin` 单独判定，部署配置中另有 `initialAdmins` | 045 区分织境角色、OM 直接角色和团队继承来源。047 首版只读。不得用建档账号代替用户写入 |
| Persona | 直接分配来自 `user.personas`。Group 可设置一个 `defaultPersona`，用户在多个 Group 时可继承多个。个人 `defaultPersona` 与系统 `persona.default` 另有用途 | 046 直接成员编辑仅作用于直接关系。047 可从团队详情核对继承来源。045 复用 042 当前选择，勿将默认值再并入持有集合 |

证据见 `api/auth.py:96–146`、`identity.py:1–47`、`adapters/om_users.py:94–181`、`adapters/om_shell.py:34–84,281–296`、[OM 部署配置](../../deploy/components/openmetadata/values/base.yaml#L56)、`TeamRepository.java:1314–1329` 和 [044 调研 R0、R1、R3](../../specs/044-identity-alignment/research.md)。044 最终采用团队默认角色机制，未启用按身份提供方令牌覆盖 OM 角色的备选方案。

## 3. 页面、接口与授权核对

| 页面或动作 | 可复用的 OM 公开接口 | 源码确认的行为与限制 |
| --- | --- | --- |
| 设置入口 | `GET /permissions`、`GET /permissions/user/{id}` | 个人空间本身有门禁。Persona 分区要求 OM 管理员。成员分区按 Team、User 的查看权分别显示，在线用户仅管理员。检查深链和实际请求。UI `profileNavConfig.tsx:162–342`、`tabs/members/Members.utils.ts:497–550`、`../PersonalSpaceGate/PersonalSpaceGate.tsx:34–70` |
| 用户列表、详情、本人权限 | `GET /users`、`GET /users/name/{name}`、`GET /users/loggedInUser`、`GET /permissions/debug/me` | 按页面请求 `teams,roles,personas,defaultPersona` 等字段并核对继承字段，列表和详情应分别验证。本人权限取当前主体，查看他人权限需另核身份。见 `UserResource.java:395–425,536–656`、`UserRepository.java:552–580,1413–1521`、`resources/permissions/PermissionsResource.java:260–315` |
| 团队树、详情、资产 | `GET /teams/hierarchy`、`GET /teams/name/{name}`、`GET /teams/{id}/assets?limit=…&offset=…` | 登录后浏览层级检查 Team 的 VIEW_BASIC 并可进一步过滤，资产按团队权限和当前主体获取。无权查看的分支不能补造。见 `TeamResource.java:234–278,473–509,663–705` |
| Persona 列表、详情 | `GET /personas?fields=users&limit=…&after=…`、`GET /personas/name/{name}?fields=users,contextDefinition`、`GET /permissions/persona/name/{fqn}` | 列表按游标翻页。用户页根据 `users` 中的 ID 在 `/search/query` 查询用户信息，过滤条件为用户 ID 集合。旧《A-外壳》§4.4 关于按 Persona 过滤的推断应以此为准。见 UI `tabs/personas/PersonasLanding.tsx:87–131`、`PersonaDetail.tsx:115–133,476–478`、`PersonaUsersTab.tsx:74–114` |
| 创建、修改、删除 Persona | `POST /personas`、`PATCH /personas/{id}`、`DELETE /personas/{id}` | 三项均显式调用 `authorizeAdmin`，须由 OM 在当前用户委托身份下授权。界面重命名修改 `displayName`，另有简介、系统默认和直接用户列表。删除会清理直接分配、用户默认和团队默认关系，须单独确认范围。见 `PersonaResource.java:782–943`、`PersonaRepository.java:432–468,519–546`、UI `PersonaDetail.tsx:163–230,312–340` |
| 个人默认与团队默认 | `PATCH /users/{id}`、`PATCH /teams/{id}` | 本人可以选择已持有的 Persona。赋予未持有者、改直接 Persona 列表或设置团队默认 Persona 受管理员检查。新增团队角色或策略还有独立的授权检查。见 `UserResource.java:1305–1402,1466–1472`、`TeamResource.java:826–847`、`TeamGrantAuthorizer.java:50–60`。团队写入不纳入 047 只读建议 |
| 导航和上下文 | 042 已有导航定制调用。上下文读取有 `GET /personas/me/context` 和 `GET /personas/name/{fqn}/context` | 复用 042 导航，043 负责上下文规则。区分上下文读取与规则管理权限，规则写入和预览要求管理员。见 `PersonaResource.java:308–446,525–600`、`aicontext/PersonaContextAccess.java:50–80` |

**人数口径。** `PersonaRepository.java:231–269,519–536` 中 `users` 是直接分配关系，另有 `userCount` 的独立计算。后者还涉及团队、默认关系和去重，见 `AccessControlDAOs.java:111–149`。首版沿用 OM 详情中的直接用户列表，不把行数解释为全部持有人数。若需要展示另一个数字，先用团队继承、直接与继承重叠、系统默认等夹具核实公开 API 实际返回，避免按前端可见列表推算。

## 4. 离组后访问与历史证据

- **历史实测，2026-12-16。** [044 R3 E1、E2](../../specs/044-identity-alignment/research.md#L114) 验证令牌保留完整组路径、多个 Group 继承取并集。E2 中用户的个人默认值为空，移组后指定 Persona 上下文返回 403，带原 Persona 请求头的本人上下文返回 404。该结果仅覆盖当时没有其他有效选择的夹具。
- **历史实测，2026-12-17。** [044 验收 §4–6](../../specs/044-identity-alignment/acceptance.md#L79) 记录两项集群测试通过，覆盖同步、缺团队、范围外团队和非组织成员。042 的首次选择及导航定制仍有负责人补验项，见 [042 验收 §9](../../specs/042-ai-shell/acceptance.md)。
- **源码推断，待独立复验。** 若用户先保存某个继承 Persona 为本人默认再退出团队，`TeamRepository.java:1854–1880` 的成员变更不清理该默认关系。`security/policyevaluator/SubjectContext.java:77–94` 仍把本人默认计入持有，`aicontext/PersonaContextAccess.java:57–79` 用它判断上下文读取。故 OM 可能继续允许读取该 Persona 上下文。不能据此推断底层资产权限也随之扩大。
- **当前织境规则。** [044 R5.11 的 P2 决定](../../specs/044-identity-alignment/research.md#L490) 保留 OM 默认关系。042 只从直接分配与继承的并集重算，失效默认不作为选择依据。若只剩一个则自动选它。OM 单用户读取可能回落到系统默认，列表读取行为不同，见 `UserRepository.java:838–848,1413–1441,2238–2264`。046 和 043 不应把单个默认字段视为授权证明。

## 5. 待实测清单

优先使用隔离测试数据、真实用户委托和相同版本的 OM 界面。每项分别记录页面可见性、实际接口状态、写入后读回和新会话结果，保留无凭证的证据。仅清理本次测试数据。

| 优先级 | 场景 | 需要核对 |
| --- | --- | --- |
| P0 | OM 管理员、普通工程师、具有织境 admin 但无 OM 管理员身份的用户 | 菜单与深链、Persona 创建和修改、实际 403。若现有身份无法写入，登记缺口，不提权 |
| P0 | 用户分别只有直接、只有继承、同时两种分配 | 绑定后查看详情与用户页，移除直接分配再读两端。仍有继承时应保留选择，记录搜索索引延迟和人数差异 |
| P0 | 两名普通用户，其中一人保存默认后退出唯一授予该 Persona 的组，另一人无持有关系 | 同步前后核对团队、个人默认、直接与继承、当前选择及两个上下文读取结果。补一组未保存默认的对照，和 042 T054 共用证据。若仍可读则列入 043 限制，不声称撤权完成 |
| P0 | 组织和职能组变更、未登录用户、无团队查看权用户 | 对照 Keycloak 令牌与 OM 目录，验证下一次登录或刷新后的团队及权限，分别检查团队树、成员详情、资产可见范围 |
| P1 | 系统默认与删除行为 | 仅隔离环境验证。对照列表、单用户读回及重新登录后的结果，核对删除后的团队默认、个人默认及会话失效情况，不在共享环境改变系统默认 |

本轮未调整服务、配置、契约或模型。涉及角色授权、身份源维护或超出现有公开接口的能力应另行决策。
