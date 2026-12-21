# OM 2.1.1 用户菜单调研 · 自定义属性、治理设置与其他设置

2026-12-18 · Phase 2 · 049、050 及 033、034 依赖

**结论**　033 创建术语库和术语时就要读取启用的表单与自定义属性。两项读取可以先于 049、050 的编辑界面交付。OM 已把 Intake Forms 设置卡片标为弃用，但锁定版本的创建抽屉仍在使用它。删除属性定义会连带删除已有值并清理表单引用，需要在原型评审中单列说明。

## 证据范围

按主仓库 `cc488f1` 和 OpenMetadata 子仓库 `69b4f4211cb35ae92d48a50c3f1d3da073520db7` 静态核对。以下路径、授权检查与界面行为均来自源码。本轮未访问运行环境，未验证部署中普通用户和管理员的实际授权，未执行写操作。接口均为 OM 既有路径，省略部署前缀 `/api/v1`，只供 BFF 以当前用户委托身份调用。

- [UI](../../third_party/openmetadata/src/openmetadata-ui/src/main/resources/ui/src/) 为前端源码根，[P](../../third_party/openmetadata/src/openmetadata-ui/src/main/resources/ui/src/components/discovery/personal-space/Profile/) 为其中的个人设置组件。以下用 `P/`、`UI/` 标注相对路径。
- [S](../../third_party/openmetadata/src/openmetadata-service/src/main/java/org/openmetadata/service/) 为服务端源码根，`R/` 代表其 `resources/`。服务端源码仅用于核验公开接口语义，不作为织境的代码依赖。
- [既有调研 §4.4](OM2.1.1界面复刻调研.md) 指出 Classic 设置路由受限。AI 模式另有设置模态框，`P/profileNavConfig.tsx:286–341` 注册了自定义属性、治理、应用和告警分区。不可由旧路由是否可达推断新入口是否存在。

## 049　自定义属性

### 页面与数据

入口按 Type 查看权限显示。OM 先从获准菜单取得实体项，再分为数据库与存储、仪表盘与报表、管线与机器学习、API、治理、用户与团队。例如表、列、术语、指标、用户和团队各有独立类型。分组映射表不保证这些类型在每个环境和账号下均可配置。详见 `P/tabs/custom-properties/CustomPropertiesLandingPage.tsx:38–59` 和同目录 `CustomPropertiesPanel.constants.ts:15–66`。

新增表单收集属性名、显示名、描述和属性类型，按类型出现枚举、多选、格式、实体引用或表格列等配置。字段类型来自 OM 的 field 类别。编辑仅针对显示名、描述和配置，不能把改名当作覆盖同名字段。依据为 `CustomPropertiesPanel.utils.ts:72–124`、`CustomPropertyFormFields.tsx:106–355` 和 `UI/rest/metadataTypeAPI.ts:126–132`。

| 操作 | OM 公开接口与授权 | 源码依据 |
| --- | --- | --- |
| 读取某类型的定义及其权限 | `GET /metadata/types/name/{name}?fields=customProperties`。对支持 extension 的实体检查该实体的 ViewCustomFields，其他情况走通用 Type 授权。页面另按返回的 Type ID 获取权限 | `R/types/TypeResource.java:342–391`、`P/tabs/custom-properties/CustomPropertiesPanel.tsx:102–149` |
| 供创建抽屉读取属性 | `GET /metadata/types/name/{entityType}/customProperties`，检查 Type 的 ViewBasic。与上一行的授权不同 | `R/types/TypeResource.java:688–738` |
| 列出字段类型并新增属性 | `GET /metadata/types?category=field&limit=20` 是上游首屏请求，应核对分页。新增用 `PUT /metadata/types/{typeId}`，要求 Type 的 Create，载荷为单个属性定义 | `UI/rest/metadataTypeAPI.ts:40–49,101–113`、`R/types/TypeResource.java:610–636` |
| 编辑或移除定义 | `PATCH /metadata/types/{typeId}`，上游界面对两者均检查 EditAll。先刷新并按属性名定位，在 JSON Patch 中先 test 名称再更新或 remove，防止并发调整数组后操作错项 | `R/types/TypeResource.java:476–503`、`P/tabs/custom-properties/CustomPropertiesDetailPage.tsx:64–82`、`UI/rest/metadataTypeAPI.ts:133–208` |

**删除影响**　[TypeRepository.java 第 466–496 行](../../third_party/openmetadata/src/openmetadata-service/src/main/java/org/openmetadata/service/jdbi3/TypeRepository.java#L466) 删除该属性的扩展值、引用关系，并在存在 Intake Form 仓库时移除相关表单字段。建议确认框明确列出影响，数据量未知时不显示推测数字。不要通过删除 Type 完成此操作。

**定义和值分开验证**　定义属于 Type，实体上的具体值由实体的 extension 承载。033 等创建页面需要能按实际配置提交值。编辑现有实体的值时，按各实体已有公开契约、授权和审批结果逐一验证，不能从 Type 的写权限推断实体可编辑。不得将其直接映射成工业本体属性。

## 050　治理设置

`P/tabs/governance/GovernanceLanding.tsx:33–49` 提供关系类型和 Intake Forms 两张卡片，后者标注弃用。治理设置仅对 OM 管理员显示，见 `P/profileNavConfig.tsx:302–312`。术语库业务页面仍须服从委托用户的实际权限。

### 术语关系类型

- 列表按游标遍历 `GET /relationshipTypes?fields=owners,reviewers`，另调 `GET /glossaryTerms/relationTypes/usage`。用量接口要求 GlossaryTerm 的 ViewAll。取用量失败时不能当成零引用。依据为 `P/tabs/governance/GovernanceGlossaryList.tsx:42–58,79–101`、`R/glossary/GlossaryTermResource.java:453–478`。
- 编辑前调 `GET /relationshipTypes/name/{fqn}`，创建和保存分别走集合的 POST、PUT。名称、描述、关系类别、基数、逆关系、跨术语库限制等字段按原生载荷核对。见 `UI/pages/GlossaryTermRelationSettings/RelationshipTypeForm.utils.ts:42–94,184–211`、`UI/rest/ontologyAPI.ts:705–773`、`R/ontology/RelationshipTypeResource.java:79–159`。服务端复用实体授权，不能只看管理员菜单判断调用是否成功。
- OM 表格禁用系统关系类型的编辑和删除，仅管理员可删除用量为零的非系统项，确认后执行 `DELETE /relationshipTypes/{id}?hardDelete=true`。服务端还有引用保护。依据为 `UI/pages/GlossaryTermRelationSettings/RelationshipTypeTable.tsx:194–201,259–274`、`P/tabs/governance/GovernanceGlossaryList.tsx:112–131`、`S/jdbi3/RelationshipTypeRepository.java:249–256`。

### Intake Forms 与创建抽屉

| 场景 | 锁定版本行为与复刻建议 |
| --- | --- |
| 表单读取 | `GET /governance/intakeForms/entityType/{entityType}` 只找启用的表单，未启用或不存在返回 404，找到后检查 IntakeForm 的 ViewBasic。只有此语义的 404 可按无启用表单处理，403、超时、服务异常须显示真实错误 |
| 字段处理 | 优先读取 formFields，兼容旧 requiredFields。区分原生必填字段与 extension 自定义字段。术语编辑跳过创建表单，新建术语和术语库分别加载各自配置 |
| 管理界面 | 列表 GET、详情 GET /{id}、新增 POST、修改 PUT、启停 PATCH /{id}、删除 DELETE /{id}，均相对 `/governance/intakeForms`。写入有显式管理员检查，删除默认硬删。弃用标识应保留，配置写入范围在原型确认时单列 |

依据为 `R/governance/IntakeFormResource.java:81–148,178–207,252–345`、`UI/rest/intakeFormsAPI.ts:60–76,106–108`、`UI/utils/IntakeFormUtils.ts:50–66`、`UI/components/Glossary/hooks/useGlossaryTermIntakeForm.ts:54–111`。目标类型枚举还包括指标、领域和数据产品（`UI/generated/governance/intakeForm.ts:165–171`）。034 应单测指标创建，其他类型不随之扩大交付范围。

## 其余设置的边界

参照 [ADR-0003 §5](../adr/0003-前端架构与管理端策略.md)、[外壳接口调研 §4](OM2.1.1-AI模式接口明细/A-外壳.md) 和 `P/profileNavConfig.tsx:162–341`。下表只核实入口及代表性接口，未对排除项逐项验证写权限。个人资料、权限、偏好、Persona 与成员分别由 045–047 覆盖。

| 分区 | AI 视图入口条件及已有接口线索 | 本轮建议 |
| --- | --- | --- |
| 访问令牌 | 账户通过个人空间门禁后可见，`UI/rest/userAPI.ts:158–181` 提供撤销及生成接口 | 暂缓，织境沿用 Keycloak 委托，不新增 OM 凭证入口 |
| 访问控制 | 管理员，角色、策略、调试、审计，见 `P/tabs/access-control/AccessControlLanding.tsx:31–57` 和 `RoleResource.java:68`、`PolicyResource.java:75` | 045 只读本人权限，全局管理留待管理端 |
| Bots、应用 | 管理员，`BotResource.java:80`、`AppResource.java:117` 分别声明 /bots、/apps | 暂缓，不为 Agent 工作台提前引入身份或应用管理 |
| 平台设置、单点登录 | 管理员，`R/system/SystemResource.java:148`、`UI/rest/securityConfigAPI.ts:25` 所涉系统配置 | 继续由现有部署和身份体系管理，不复刻全局运维配置 |
| 告警与通知 | EventSubscription 查看权限，`EventSubscriptionResource.java:114` 声明 /events/subscriptions | 暂缓，008 的术语待办不依赖告警配置界面 |

## 待实测清单

1. 用同一组管理员、普通用户分别在 OM AI 模式和现有 BFF 委托链核对两种属性读取、表单读取、关系用量。记录入口、响应码、可见字段和拒绝原因，保留脱敏证据。
2. 在测试环境分别验证无表单、停用、原生必填、扩展必填、拒绝访问和读取失败。核对 033 新建与编辑差异，034 单独核对指标。读取能力不得依赖管理员配置页已交付。
3. 只使用隔离夹具验证属性并发修改、属性删除对已有值和表单的影响，以及系统关系、在用关系和无引用自定义关系的限制。不得对共享业务定义做删除实验。
4. 把实测差异记录在对应特性的复刻对照表。若现有委托与公开接口无法完成某项操作，记录缺口，禁止改底座、绕过授权或自行补造成功结果。
