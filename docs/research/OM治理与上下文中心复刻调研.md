# OpenMetadata 治理与上下文中心复刻调研

2026-12-15 · 依据 OpenMetadata `2.0.3-release` 源码（稀疏检出，HEAD `b76076b`）：`openmetadata-service`、
`openmetadata-spec`、`openmetadata-ui`（含 Playwright e2e）、`conf`、`bootstrap`。只读源码，未运行 OM 实例。
上一份总体调研见 [OpenMetadata能力调研.md](OpenMetadata能力调研.md)。

**版本说明**：负责人已决定先把 OM 升级到 2.1.1 再复刻（第 6.1 节）。第 1–5 节原依据 2.0.3 写成，已于 2026-12-15 按 tag
`2.1.1-release`（commit `69b4f421`）以第 6.1 节差异表为清单逐项核对：核对结论以“【2.1.1 核对】”加注在原文对应位置；
事实有实质变化的句子已改为 2.1.1 的事实，2.0.3 的旧事实保留为历史记录。未加注的行号仍是 2.0.3 的；未加注的细节没有逐行复核，
引用前按 2.1.1 再核一次。

**用途**：负责人计划在织境 Web 中复刻 OM 的“治理（Govern）”“本体浏览器”“上下文中心（Context Center）”三块界面：
织境用 React 自写页面，经 BFF 调 OM 的 Apache 2.0 REST 接口。本文是后续原型与 spec 的出处依据（AGENTS.md
“概念、字段、选项、交互必须有可核查出处”）。

**许可约束**：`openmetadata-ui/LICENSE` 为 Collate Community License 1.0（CCL）。UI 源文件头虽写 Apache 2.0 模板，
但以模块 LICENSE 为准，按 CCL 处理（与上一份调研、宪法 III 一致）。**本文只引用 OM 前端的路径、行号和简述，
不含代码；复刻时不得复制 OM 前端代码、样式或文案资源，只能复用接口契约（Apache）与 JSON Schema（Apache）。**

**标注**：未加标注 = 源码核实；【推断】= 由源码推理、未直接证实；【未核实】= 未找到依据。

**路径缩写**（相对 OM 检出根目录）：

| 缩写 | 实际路径 |
| --- | --- |
| `ui/src` | `openmetadata-ui/src/main/resources/ui/src` |
| `pw` | `openmetadata-ui/src/main/resources/ui/playwright/e2e`（Features 等） |
| `svc` | `openmetadata-service/src/main/java/org/openmetadata/service` |
| `spec` | `openmetadata-spec/src/main/resources/json/schema` |

UI rest 函数中的 URL 不含 `/api/v1` 前缀（APIClient 基址）；下文后端路径写作完整 `/v1/...`。

## 1. 结论摘要

1. **菜单结构**（2.1.1：`ui/src/constants/LeftSidebar.constants.ts:177-276`）：治理 = 术语库、本体浏览器、分类、指标、
   列批量操作、工作流；上下文中心 = 概览、**AI Context**、文章、文件（Documents）、记忆、归档。
   【2.1.1 核对】治理菜单的 6 项与顺序未变，列批量操作不再带 `isBeta` 标记（2.0.3 为 :212）；上下文中心在概览之后新增
   “AI Context”（`ROUTES.CONTEXT_CENTER_AI_CONTEXT` = `/context-center/ai-context`），内容是按 Persona 配置的 AI 上下文，
   接口为 `GET/PUT /v1/personas/{id}/aiContext` 及其 rules、document 子路径，除读取配置（VIEW_BASIC）外均为 authorizeAdmin
   （`ui/src/constants/LeftSidebar.constants.ts:240-246`、`ui/src/constants/constants.ts:179-180`、`svc/resources/teams/PersonaResource.java:307-341,358-508` @2.1.1）。
   另有不在菜单中的新路由 `/governance/sparql`（SPARQL Playground，`ui/src/components/AppRouter/AuthenticatedAppRouter.tsx:385-388` @2.1.1）。
2. **三块的后端都是 Apache REST，可经 BFF 复用**；但多处页面能力由前端拼装：上下文中心“概览”**没有专门接口**，
   是 5 个列表接口并发聚合；“归档”**没有专门接口或字段**，是文件的“软删除 + `include=deleted` 列表 + `PUT /restore`
   + `hardDelete=true`”组合，且 2.0.3 只覆盖文件（见 §4.6）。
   【2.1.1 核对】未变：概览仍并发调用 5 个列表接口、没有专门接口；归档页仍只列文件
   （`ui/src/pages/ContextCenterPage/ContextCenterDashboardPage/ContextCenterDashboardPage.tsx:191-282`、`.../ContextCenterArchivePage/ContextCenterArchivePage.tsx:122,185,218` @2.1.1）。
3. **开源 UI 主动收窄了能力**，复刻时不能把“UI 里看到的”当作底座全部能力，也不能把“后端有接口”当作产品要求：
   - 工作流：`ui/src/utils/WorkflowClassBase.ts:26-37` 关闭新建、删除、改图结构、节点面板，开源 UI 只能调整起始节点的过滤、调度和批大小，查看执行历史，立即运行；后端 CRUD 完整。
   - 分类：自动分类配置、识别器反馈、评审人组件在开源 UI 中为空实现（`ui/src/utils/TagClassBase.ts:257-290`）。
   - 术语库与分类：删除都是**硬删除**，所以界面上没有恢复操作。上下文中心的文章、记忆、文件夹删除是软删除，但界面也没有恢复入口。
   - 【2.1.1 核对】三条都未变：工作流能力开关取值不变，移到 `getCapabilities()`（`ui/src/utils/WorkflowClassBase.ts:53-64` @2.1.1），另新增工作流页扩展点
     （:66-90）；分类扩展点仍为空实现（`ui/src/utils/TagClassBase.ts:259-289` @2.1.1）；分类、标签删除仍固定 `hardDelete=true`（`ui/src/rest/tagAPI.ts:109-111,167-173` @2.1.1），
     `restoreKnowledgePage` 仍无组件引用。
4. **RDF**（2.1.1）：`/v1/rdf` 下 `RdfResource` 有 41 个端点，绝大多数 `authorizeAdmin`；不是仅管理员的有：`GET /status`
   （任何已登录用户）、`GET /ontology`（OM 规范本体文档）、`GET/PUT /queries/saved`（本人保存的查询）、`GET /entity/{type}/{id}`
   （按该实体 VIEW_ALL 策略授权）、`POST /sparql/agent`（按 `EXECUTE_SPARQL_QUERY` 策略授权）。`/v1/rdf/sql/query`、`/translate`
   已改为 authorizeAdmin。本体浏览器三种范围都**不依赖 RDF**，从数据库构图。
   【2.1.1 核对】已变。2.0.3 的事实（历史）：`RdfResource` 14 个端点全部 authorizeAdmin，`RdfSqlResource` 两个端点没有授权调用、任何已登录用户可调；
   术语库 / 术语范围在 RDF 开启时先走 `/rdf/glossary/graph`。出处：`svc/resources/rdf/RdfResource.java:336-348,920-954,974-1004,1163-1195,1331-1405`、
   `svc/resources/rdf/RdfSqlResource.java:87,128`、`svc/resources/rdf/RdfReindexResource.java`（仅改 import）、
   `ui/src/components/OntologyExplorer/hooks/useOntologyExplorer.ts:884-900,1005-1016` @2.1.1。
5. **需配置项**：文件上传/下载需对象存储（`objectStorage.enabled` 默认 false，未配置返回 503）；RDF 需 Fuseki/QLever
   且默认关闭；语义检索需 `semanticSearchEnabled` 与嵌入模型（上下文中心 UI 未使用）；工作流依赖内嵌 Flowable 7.2.0。
   OM UI 对这些都**没有“需配置”专门状态**，只有错误提示或隐藏入口。
   【2.1.1 核对】对象存储默认值未变（`conf/openmetadata.yaml:400-426` @2.1.1）；Flowable 仍为 7.2.0（`openmetadata-service/pom.xml:959-961` @2.1.1）；
   RDF 配置移到 `conf/openmetadata.yaml:953-997` 并新增项（见 §3.2 依赖）；**新增**记忆抽取依赖 `llmConfiguration`（`LLM_ENABLED`、
   `LLM_MEMORY_EXTRACTION_ENABLED` 默认 false，`conf/openmetadata.yaml:672-681` @2.1.1），可用性由 `GET /v1/contextCenter/memories/extractionAvailability` 返回。
6. **2.0.3 未实现的能力**：文件只做纯文本抽取（Tika，图片需 tesseract）；`ExtractingContext` 状态、`pillsCreated`、
   记忆来源 `FileExtraction`/`PageExtraction`、文章 `processingStatus`、记忆 `machineRepresentation`/`memoryStats` 在 schema 中有定义，但服务端没有写入它们的代码；
   `DriveSync/Confluence/Notion` 文件来源无实现；`/context-center/integrations` 只有路由常量，没有对应页面。
   【2.1.1 核对】已变：2.1.1 实现了基于 LLM 的记忆抽取——文件走 `Analyzing → ExtractingContext → Processed`、写 `pillsCreated`，
   文章写 `processingStatus`，抽出的记忆来源为 `FileExtraction` / `PageExtraction`，需配置 LLM 才可用（`svc/context/center/ContextFileProcessingService.java:47,121,227`、
   `FileContextProcessingEngine.java`、`PageContextProcessingEngine.java:40,154-160` @2.1.1）。仍未实现：`memoryStats` 无写入代码；`machineRepresentation`
   只在复制与映射中出现（`svc/context/center/MemoryCopy.java`、`svc/resources/context/ContextMemoryMapper.java`），生成逻辑【未核实】；DriveSync / Confluence / Notion 来源无实现。
   `/context-center/integrations` 仍无页面，2.1.1 的 ContextCenterRouter 增加了兜底路由，访问时跳转 NOT_FOUND（`ContextCenterRouter.tsx:148` @2.1.1）。

## 2. 总入口与路由

| 菜单项 | 路由 | 入口组件 | 路由依据 |
| --- | --- | --- | --- |
| 术语库 | `/glossary/*`、`/glossary-term/*` | `GlossaryRouter` → `pages/Glossary/GlossaryPage/GlossaryPage.component.tsx` | `ui/src/components/AppRouter/AuthenticatedAppRouter.tsx:795-796`；`GlossaryRouter.tsx:36-81` |
| 本体浏览器 | `/governance/ontology` | `pages/OntologyExplorerPage/OntologyExplorerPage.tsx` | `AuthenticatedAppRouter.tsx:382-385`；`constants/constants.ts:149` |
| 分类 | `/tags/*`；标签详情 `/tag/:fqn[/:tab[/:subTab]]` | `ClassificationRouter` → `pages/TagsPage/TagsPage.tsx`；`pages/TagPage/TagPage.tsx` | `AuthenticatedAppRouter.tsx:791-794`；`ClassificationRouter.tsx:39-61` |
| 指标 | `/metrics`、`/metrics/add-metric`；详情 `/metric/:fqn` | `pages/MetricsPage/MetricListPage`、`AddMetricPage`；详情经 EntityRouter → `MetricDetailsPage` | `AuthenticatedAppRouter.tsx:803-813,820`；`ui/src/utils/EntityDetailComponentUtils.tsx:70` |
| 列批量操作 | `/column-bulk-operations`（另挂于 `/settings/column-bulk-operations`） | `pages/ColumnBulkOperations/ColumnBulkOperations.component.tsx` | `AuthenticatedAppRouter.tsx:814-817`；`SettingsRouter.tsx:904-911` |
| 工作流 | `/workflows`、`/workflows/:fqn/:tab` | `pages/WorkflowDefinitions/WorkflowsPage`、`WorkflowBuilder` | `AuthenticatedAppRouter.tsx:386-401`（均包 `AdminProtectedRoute`） |
| 上下文中心 | `/context-center/*`（`/` 重定向到 overview） | `components/AppRouter/ContextCenterRouter/ContextCenterRouter.tsx` | `AuthenticatedAppRouter.tsx:829-831`；`ContextCenterRouter.tsx:73-116`；常量 `constants.ts:157-169` |

【2.1.1 核对】（出处均 @2.1.1，`AuthenticatedAppRouter.tsx` 简称 AAR）
- 术语库、分类、列批量、上下文中心的挂载方式未变（AAR:784-789,797-800,812-815）；上下文中心新增 `ai-context`、`ai-context/:fqn` 两条路由和兜底 NOT_FOUND
  （`ContextCenterRouter.tsx:130-148`，常量 `constants.ts:167-181`）。
- 本体浏览器路由未变、仍不包 AdminProtectedRoute（AAR:389-392），页面文件移到 `pages/governance/ontology/OntologyExplorerPage/OntologyExplorerPage.tsx`。
- 工作流两条路由仍包 AdminProtectedRoute 且不传 hasPermission（AAR:393-408）。
- **指标已变**：`/metrics/add-metric` 路由与 `AddMetricPage` 已删除，只剩 `/metrics`（AAR:796）；新建改为列表页内的抽屉
  （`components/Metric/AddMetric/useMetricCreateDrawer.tsx`，表单字段来自 Intake Form：`useMetricIntakeForm.ts:17-24`）。详见 §3.4。

**通用授权机制**：Glossary、Tag、Classification、Metric、WorkflowDefinition、Page、ContextFile、Folder、ContextMemory
等资源都继承 `svc/resources/EntityResource.java`，CRUD 通过 `authorizer.authorize(..., OperationContext, ResourceContext)` 做策略授权：删除需要 `DELETE`（:768,792），恢复需要 `EDIT_ALL`（:872-887）。
认证由全局 Jersey 过滤器完成：`svc/OpenMetadataApplication.java:984-1002` 注册 `DelegatingContainerRequestFilter`，
默认委托 `JwtFilter`（`conf/openmetadata.yaml:437`），后者只放行少数公开端点（`svc/security/JwtFilter.java:104-119,178`）。
因此“方法体中没有 authorize 调用”的接口仍需登录，但**任何已登录用户（含机器人令牌）都能调用**。

UI 端通用权限：`AdminProtectedRoute`（`ui/src/components/AppRouter/AdminProtectedRoute.tsx:35-44`）在没有权限时渲染
PERMISSION 占位；不传 `hasPermission` 时只允许管理员进入。

## 3. 治理

### 3.1 术语库（含术语详情）

**路由**：`/glossary`、`/glossary/:fqn`、`/:fqn/action/:action`、`/:fqn/:tab[/:subTab]`、`/glossary/add`、`/:fqn/add-term`；
版本 `/glossary/:id/versions/:v`、`/glossary-term/:id/versions/:v[/:tab]`（`constants.ts:246-255`）。**术语详情没有独立路由**：
`/glossary/<FQN>` 按 FQN 段数区分，1 段是术语库，多段是术语（`GlossaryPage.component.tsx:128-134,250-252`）。CSV 导入走通用
`/bulk/import/:entityType/:fqn`（`EntityImportRouter.tsx:47,80`）。关系类型管理在“设置 › 治理 › glossary-term-relations”
（`SettingsRouter.tsx:938-947`，仅管理员）。
【2.1.1 核对】设置页入口仍在（`SettingsRouter.tsx:169-173,1081-1086` @2.1.1），但页面改为读写关系类型实体
`/v1/relationshipTypes`（`ui/src/pages/GlossaryTermRelationSettings/GlossaryTermRelationSettings.tsx:39-45,65,220,268` @2.1.1），见下方“关系类型”行。

**页面结构**

| 区域 | 内容 | 依据 |
| --- | --- | --- |
| 左栏 | 术语库列表，滚动分页 | `GlossaryPage.component.tsx:653-680` |
| 头部 | 名称、状态徽章（缺省按 Approved 显示）、投票、版本、“添加术语”、管理菜单 | `components/Glossary/GlossaryHeader/GlossaryHeader.component.tsx:453-470` |
| 管理菜单 | 导出 CSV、导入 CSV、导入本体（仅术语库级）、重命名、样式（术语）、更改父级（术语）、删除 | `GlossaryHeader.component.tsx:300-441` |
| 术语库标签页 | terms（术语树表）、relations_graph（嵌入本体浏览器，scope=glossary）、activity_feed | `components/Glossary/GlossaryDetails/GlossaryDetails.component.tsx:142-185` |
| 术语树表 | 列：术语、描述、状态（In Review 行内审批/驳回）、评审人、同义词、操作；状态多选过滤（默认 Approved/Draft/In Review）；展开全部；拖拽改父级 | `components/Glossary/GlossaryTermTab/GlossaryTermTab.component.tsx:205,714-1007,1376-1420` |
| 术语详情标签页 | overview、glossary_terms（子术语）、assets、activity_feed、relations_graph（scope=term）、custom_properties | `ui/src/utils/Glossary/GlossaryTermUtils.tsx:140-284` |
| 术语概览部件 | 描述、标签、域、所有者、评审人、同义词、相关术语、引用、工作流历史、自定义属性（可按 Persona 定制布局） | `ui/src/utils/CustomizeGlossaryTerm/CustomizeGlossaryTermBaseClass.ts` |

**字段（JSON Schema）**

| 实体 / 文件 | 字段（* 必填） |
| --- | --- |
| Glossary `spec/entity/data/glossary.json` | id*、name*、fullyQualifiedName、displayName、description*（markdown）、reviewers、owners、tags、termCount、usageCount、mutuallyExclusive（默认 false）、domains、dataProducts、votes、extension、entityStatus（:124）、namespaces[{prefix, namespace}]（:128-148，RDF 导入用）、disabled、provider、version、deleted |
| GlossaryTerm `spec/entity/data/glossaryTerm.json` | 上述通用字段，加 glossary*、parent、children、childrenCount、iri、synonyms[]、relatedTerms: TermRelation[]（:113）、references[{name, endpoint}]、conceptMappings[{conceptIri, mappingType, schemeIri, source}]、style、entityStatus（:184） |
| conceptMappings.mappingType | EXACT_MATCH、CLOSE_MATCH、BROAD_MATCH、NARROW_MATCH、RELATED_MATCH、SAME_AS |
| EntityStatus `spec/type/status.json` | Draft、In Review、Approved、Archived、Deprecated、Rejected、Unprocessed；默认 Unprocessed |
| TermRelation `spec/type/termRelation.json` | relationType（模式 `^[a-zA-Z][a-zA-Z0-9]*$`，默认 relatedTo）、term* |
| 创建体 `spec/api/data/createGlossary.json`、`createGlossaryTerm.json` | 术语库：name*、description*；术语：glossary*（FQN）、name*、description*、parent（FQN）、relatedTerms（FQN[]）、synonyms、references、conceptMappings、reviewers、owners、tags、style、iri 等 |
| 关系类型 `spec/configuration/glossaryTermRelationSettings.json` | relationTypes[]：name*、displayName*、category*（hierarchical/associative/equivalence）、description、inverseRelation、rdfPredicate、domain[]、range[]、cardinality（ONE_TO_ONE/ONE_TO_MANY/MANY_TO_ONE/MANY_TO_MANY/CUSTOM）、sourceMax、targetMax、isSymmetric、isTransitive、isFunctional、isInverseFunctional、isReflexive、isIrreflexive、isAsymmetric、isCrossGlossaryAllowed（默认 true）、isSystemDefined、color |
| 默认关系类型 | relatedTo、synonym、antonym、broader、narrower、partOf、hasPart、calculatedFrom、usedToCalculate、seeAlso（`svc/resources/settings/SettingsCache.java:363-480`） |

【2.1.1 核对】（出处均 @2.1.1）
- Glossary、GlossaryTerm：只改为 JSON Schema 2020-12 与带状态类型的接口，字段未增删；`conceptMappings` 的定义移到 `spec/type/conceptMapping.json`，
  6 个 mappingType 枚举未变（:12-19）。EntityStatus 7 值未变。
- **TermRelation 已变**：在 relationType、term 之外新增 `id`（关系边标识）、`relationshipType`（解析后的关系类型实体引用）、`provenance`
  （Manual / Inferred / Imported / AiSuggested，默认 Manual）、`status`（status.json）、`createdBy`、`createdAt`（`spec/type/termRelation.json:15-55`）；
  关系边元数据另见 `spec/type/termRelationMetadata.json`。仍然不能给关系边挂自定义属性。
- **关系类型已实体化**：新增实体 `relationshipType`（`spec/entity/data/relationshipType.json`，接口 `/v1/relationshipTypes`，`svc/resources/ontology/RelationshipTypeResource.java:55`），
  有版本（`/{id}/versions`，:161-170）、entityStatus、owners、reviewers；字段为 name、displayName、description、iri、rdfPredicate、category（CORE / OWL_SKOS / CUSTOM）、
  inverse（实体引用）、domain / range（语义引用）、characteristics（7 种特性改为数组）、cardinality（**只有 sourceMax / targetMax**，不再有 ONE_TO_MANY 等预设）、
  propertyChain、disjointWith、crossGlossaryAllowed、paletteKey、systemDefined、replacedBy。`glossaryTermRelationSettings.json` 与 `SystemResource` 的旧接口仍保留
  （`svc/resources/system/SystemResource.java:387,426,447`），升级时由 `OntologyMigration` 把设置转成 `relationship_type_entity` 行
  （`openmetadata-service/src/main/java/org/openmetadata/service/migration/utils/v210/OntologyMigration.java:34-41`；预设换算见 `svc/ontology/LegacyRelationshipTypeMapper.java:183-215`）。
- 默认关系类型改为种子文件 `openmetadata-service/src/main/resources/json/data/ontology/relationshipTypes.json`，12 个：上列 10 个加 subClassOf、superClassOf。

**操作 → 接口**（UI 函数在 `ui/src/rest/glossaryAPI.ts`，另有注明的除外；G = `svc/resources/glossary/GlossaryResource.java`，T = `GlossaryTermResource.java`）

| 操作 | UI 函数（行） | 后端（方法 路径 · operationId · 行） |
| --- | --- | --- |
| 术语库列表 | getGlossariesList :54 | GET /v1/glossaries · listGlossaries · G:102 |
| 取术语库 / 术语 | getGlossariesByName :86；getGlossaryTermByFQN :182 | GET /v1/glossaries/name/{name} · getGlossaryByFQN · G:200；GET /v1/glossaryTerms/name/{fqn} · getGlossaryTermByFQN · T:606 |
| 新建术语库 / 术语 | addGlossaries :66；addGlossaryTerm :191 | POST /v1/glossaries · createGlossary · G:294；POST /v1/glossaryTerms · createGlossaryTerm · T:711 |
| 编辑（描述、所有者、评审人、标签、同义词、引用、相关术语、样式、重命名） | patchGlossaries :77；patchGlossaryTerm :201 | PATCH /v1/glossaries/{id} · patchGlossary · G:317；PATCH /v1/glossaryTerms/{id} · patchGlossaryTerm · T:764 |
| 相关术语（带关系类型） | 整体 PATCH relatedTerms（`components/Glossary/GlossaryTerms/tabs/RelatedTerms.tsx:174,269`） | 同上；专用 POST /{id}/relations（T:1244）、DELETE /{id}/relations/{toTermId}（T:1278）在 rest 中有定义（:478,:490），但组件没有调用 |
| 树表加载 / 搜索 | getFirstLevelGlossaryTermsPaginated :405、getGlossaryTermChildrenLazy :434、searchGlossaryTermsPaginated :390 | GET /v1/glossaryTerms · listGlossaryTerm · T:182；GET /v1/glossaryTerms/search · searchGlossaryTerms · T:311 |
| 拖拽改父级 | patchGlossaryTerm（确认弹窗，有评审人时需勾选确认，GlossaryTermTab:1406-1420,1851） | PATCH T:764 |
| 更改父级（菜单） | moveGlossaryTerm :210（`components/Modals/ChangeParentHierarchy/...:131`） | PUT /v1/glossaryTerms/{id}/moveAsync · moveGlossaryTerm · T:1060 |
| 审批 / 驳回 | listTasks、resolveTask（`ui/src/rest/tasksAPI.ts:133,283`；GlossaryTermTab:473,618,686-699） | GET /v1/tasks · listTasks；POST /v1/tasks/{id}/resolve · resolveTask（`svc/resources/tasks/TaskResource.java:173,1214`） |
| 导出 CSV | exportGlossaryInCSVFormat :221 | GET /v1/glossaries/name/{name}/exportAsync · exportGlossary · G:541 |
| 导入 CSV | importEntityInCSVFormat（`ui/src/rest/importExportAPI.ts:53`），先 dryRun 预检再提交 | PUT /v1/glossaries/name/{name}/importAsync · importGlossaryAsync · G:624 |
| 导入本体（OWL/SKOS） | importGlossaryOntology（`importExportAPI.ts:157`；`ImportOntologyModal.component.tsx:96,149`）：先 dryRun=true，再 false；格式 turtle/rdfxml/ntriples | PUT /v1/glossaries/name/{name}/importRdf · importGlossaryRdf · G:655（**不要求 RDF 开启**） |
| 关联 / 移除资产 | addAssetsToGlossaryTerm :309；removeAssetsFromGlossaryTerm :327；getGlossaryTermAssets :344 | PUT /{id}/assets/add · bulkAddGlossaryTermToAssets · T:873；PUT /{id}/assets/remove · T:927；GET /{id}/assets · T:978 |
| 互斥标签校验 | validateTagAddtionToGlossary :292 | PUT /{id}/tags/validate · T:902 |
| 删除 | 异步、硬删、递归（GlossaryPage:435-445,504-512 → `ui/src/rest/miscAPI.ts:185` deleteAsyncEntity） | DELETE /v1/glossaries/async/{id} · deleteGlossaryAsync · G:453；DELETE /v1/glossaryTerms/async/{id} · T:1161 |
| 恢复 | **UI 无**（因为是硬删） | PUT /v1/glossaries/restore · G:511；PUT /v1/glossaryTerms/restore · T:1222 |
| 版本 | getGlossaryVersionsList :237、getGlossaryTermsVersionsList :252、getGlossaryVersion :245 | GET /{id}/versions（G:238、T:655）；GET /{id}/versions/{v}（G:262、T:679） |
| 投票 | updateGlossaryVotes :268、updateGlossaryTermVotes :280 | PUT /{id}/vote · updateVoteForEntity · G:398、T:846 |
| 关注 | 无（schema 无 followers 字段） | — |
| 关系类型 CRUD（设置页） | getGlossaryTermRelationTypes :535、create :545、update :556、delete :569 | `svc/resources/system/SystemResource.java`：GET/POST /v1/system/settings/glossaryTermRelationSettings/relationTypes（:287、:326）；PUT/DELETE …/{name}（:347、:383） |

rest 中有定义、但没有组件调用的函数：addTermRelation、removeTermRelation、getTermRelationGraph、exportGlossaryTermsInCSVFormat、getRelationTypeUsageCounts（后端 GET /v1/glossaryTerms/relationTypes/usage，T:410）。

【2.1.1 核对】上表接口路径都还在，行号为 2.0.3 的（例如 2.1.1 中 importRdf 在 G:683、exportAsync 在 G:569、moveAsync 在 T:1292、relations 在 T:1506）。变化（出处 @2.1.1）：
- 相关术语组件仍整体 PATCH relatedTerms，关系类型下拉改读 `/v1/relationshipTypes`（`components/Glossary/GlossaryTerms/tabs/RelatedTerms.tsx:42,169,298`）；
  getRelationTypeUsageCounts 现由关系类型设置页调用。
- 新增后端接口：`PUT /v1/glossaryTerms/{id}/relations/{toTermId}`、`DELETE|PUT /{id}/relations/id/{relationshipId}`、`GET /ontology/summary`、`GET /ontology/data`、
  `GET /{id}/pendingAssets`（`svc/resources/glossary/GlossaryTermResource.java:1585,1626,1647`）；术语库新增 `GET /v1/glossaries/{id}/exportOntology` 与
  `POST /{id}/sparql`，按术语库 VIEW_ALL 授权，**RDF 关闭时也可用**（`svc/resources/glossary/GlossaryResource.java:741-800`）。
- `/relations` 增删改在 2.1.1 中经实体更新器写入（`openmetadata-service/src/main/java/org/openmetadata/service/jdbi3/GlossaryTermRepository.java:1279-1315,1423-1436`），与 PATCH 同一路径；
  2.0.3 中它直接写关系表（历史，见《本体六要素存储与演进调研》4.3 第 11 条）。

**状态**

| 状态 | 依据 |
| --- | --- |
| 加载 | `<Loader />` `GlossaryPage.component.tsx:550,613` |
| 无查看权限 | ErrorPlaceHolder PERMISSION，`label.view-entity` `GlossaryPage.component.tsx:553-561` |
| 无术语库 | `message.build-your-business-dictionary`、`message.glossary-empty-description`，有 Create 权限才显示添加按钮 `GlossaryPage.component.tsx:567-604` |
| FQN 不存在 | NoDataPlaceholder `GlossaryPage.component.tsx:615-630` |
| 术语库无术语 / 过滤无结果 | `message.add-the-first-term` `GlossaryTermTab.component.tsx:1706-1720`；`message.filter-no-matching-terms` :1828 |
| 失败 | toast：`server.delete-entity-error`、`server.entity-updating-error` 等 `GlossaryPage.component.tsx:457,490,533` |

**权限**

| 层 | 依据 |
| --- | --- |
| 路由 | hasViewPermissions(GLOSSARY) → AdminProtectedRoute `GlossaryRouter.tsx:26-32` |
| 页面 | checkPermission(Create/ViewBasic/ViewAll, GLOSSARY 或 GLOSSARY_TERM) `GlossaryPage.component.tsx:136-162`；实体级 getEntityPermission（`components/Glossary/GlossaryV1.component.tsx:155,171`） |
| 菜单 | 导入导出需 All/EditAll `GlossaryHeader.component.tsx:131-145`；重命名需 EditAll/EditDisplayName :170；更改父级 EditAll :375；删除 Delete :423；添加术语 Create :459 |
| 审批 | 任务指派人才可审批 `ui/src/utils/GlossaryPureUtils.ts:365` |
| 后端 | CRUD 走 EntityResource；importRdf 需 EDIT_ALL（G:696-697）；moveAsync、资产增删需 EDIT_GLOSSARY_TERMS（T:1092,898,952）；关系增删 EDIT_ALL（T:1269,1311）；relationsGraph VIEW_ALL（T:1350） |
| 关系类型设置 | 读：任何用户（`SystemResource.java:135-141,280`；list relationTypes 无授权调用）；写：authorizeAdmin（:332,355,389） |

【2.1.1 核对】权限已变：关系类型实体走 EntityResource 的策略授权（`RelationshipTypeResource.java:68-69` @2.1.1，资源 `relationshipType`），不再是 authorizeAdmin；
系统定义的不可删、systemDefined 不可改（`openmetadata-service/src/main/java/org/openmetadata/service/jdbi3/RelationshipTypeRepository.java:250-253,322-323` @2.1.1）。旧设置接口的写操作仍为 authorizeAdmin
（`SystemResource.java:432,455,489` @2.1.1）。`/relations` 增删仍需 EDIT_ALL（`GlossaryTermResource.java:1529-1534` @2.1.1）。

**依赖与未发布**：审批依赖治理工作流（种子 `GlossaryApprovalWorkflow`，见 §3.6）；新建术语的初始状态在有评审人和无评审人时分别怎样流转【未核实】。未发现隐藏术语库功能的 feature flag。
【2.1.1 核对】术语审批仍按单个术语触发（glossaryTerm 的 Created / Updated，排除只改 entityStatus），原有节点保留，另增“自动化提案”审批分支
（`openmetadata-service/src/main/resources/json/data/governance/workflows/GlossaryApprovalWorkflow.json:9-18` @2.1.1）。2.1 另有原生本体模型与“变更集”接口，见《本体六要素存储与演进调研》4.8 节。

### 3.2 本体浏览器（Ontology Explorer，Beta）

**路由**：`/governance/ontology` → `OntologyExplorerPage.tsx`，没有 AdminProtectedRoute（`AuthenticatedAppRouter.tsx:382-385`）。主组件
`components/OntologyExplorer/OntologyExplorer.tsx`，数据 hook `hooks/useOntologyExplorer.ts`，派生数据 `useOntologyGraphDerived.ts`，
渲染用 G6（`OntologyGraphG6.tsx`）。同一组件也嵌在术语库、术语的 relations_graph 标签页中（scope=glossary/term）。

**页面结构**

| 区域 | 内容 | 依据 |
| --- | --- | --- |
| 头部 | 面包屑、标题、BETA 徽章、统计行 | `OntologyExplorerPage.tsx:51-114` |
| 过滤工具栏（仅全局页） | 视图模式 overview/hierarchy/crossGlossary、术语库多选、关系类型多选、孤立节点开关、已加载/总术语数、加载更多（每页 300）、清除 | `components/OntologyExplorer/FilterToolbar.tsx:169-277`；`OntologyExplorer.constants.ts:396` |
| 底部工具卡 | 模式 model / data（data = 术语关联的资产）、图内搜索、导出（PNG/SVG；Turtle/RDF-XML 仅在 RDF 开启且存在可导出术语库时显示）、布局（hierarchical/circular）、边标签 | `OntologyExplorer.tsx:516-566` |
| 缩放控制 | 放大、缩小、适应、刷新 | `OntologyExplorer.tsx:568-580` |
| 节点侧滑面板 | 实体详情与关系 | `OntologyExplorer.tsx:597-630` |
| 前端图模型 | 节点 {id, label, type, fullyQualifiedName, glossaryId, assetCount, owners…}；边 {from, to, label, relationType, inverseRelationType} | `OntologyExplorer.interface.ts:34-66` |

关系类型来自 glossaryTermRelationSettings（§3.1）。
【2.1.1 核对】已变：关系类型改读 `/v1/relationshipTypes`（`ui/src/components/OntologyExplorer/hooks/useOntologyExplorer.ts:36,994-1002` @2.1.1）。

**操作 → 接口**（hook = `useOntologyExplorer.ts`；R = `svc/resources/rdf/RdfResource.java`）

| 操作 | UI | 后端 |
| --- | --- | --- |
| 判断 RDF 是否开启 | checkRdfEnabled `ui/src/rest/rdfAPI.ts:40`，**所有错误都按“未开启”处理** | GET /v1/rdf/status · getRdfStatus · R:114（authorizeAdmin :127） |
| 读关系类型 | getGlossaryTermRelationSettings `ui/src/rest/settingConfigAPI.ts:148` | GET /v1/system/settings/glossaryTermRelationSettings |
| 全局图 | getGlossariesList（hook:152）＋ getGlossaryTerms 分页（hook:641）＋ getMetrics（hook:625），数据源始终是数据库（hook:882-886） | GET /v1/glossaries、/v1/glossaryTerms、/v1/metrics |
| 术语库 / 术语范围的图 | RDF 开启时调用 getGlossaryTermGraph（`rdfAPI.ts:145`，hook:189）；调用失败或返回空时回退数据库（hook:864-881） | GET /v1/rdf/glossary/graph · getGlossaryTermGraph · R:697（admin；RDF 未开启返回 503，:745-747） |
| data 模式 | searchQuery（按 tags.tagFQN）hook:521；getGlossaryTermsAssetCounts hook:468 | GET /v1/search/query；GET /v1/glossaryTerms/assets/counts · T:433 |
| 导出 PNG/SVG | 前端画布导出 hook:1155-1177 | — |
| 导出 Turtle/RDF-XML | downloadGlossaryOntology `rdfAPI.ts:228`，仅限 scope=glossary/term | GET /v1/rdf/glossary/{id}/export · exportGlossaryAsOntology · R:847（admin） |
| 编辑 | 页面本身不提供关系编辑；侧滑面板可能有通用编辑【推断】 | — |

【2.1.1 核对】（出处 @2.1.1）
- `/rdf/status` 不再限管理员，只要求已登录（`svc/resources/rdf/RdfResource.java:336-348`）；UI 判断方式不变，出错仍按未开启处理（`ui/src/rest/rdfAPI.ts:281-289`）。
- 图数据**三种范围都从数据库加载**：hook 不再调用 `getGlossaryTermGraph`，改为 getGlossariesList、getGlossaryTerms、getMetrics，以及新接口
  `GET /v1/glossaryTerms/ontology/summary`、`/ontology/data`（`useOntologyExplorer.ts:24-40,810,884-900,1005-1016`；`ui/src/rest/glossaryAPI.ts:371,383`）。
  2.0.3 中术语库 / 术语范围在 RDF 开启时先走 RDF（历史）。
- RDF 状态仍只用于决定是否显示 Turtle / RDF-XML 导出（`useOntologyExplorer.ts:38-40`）；`GET /v1/rdf/glossary/graph` 仍为 authorizeAdmin（`RdfResource.java:1551-1596`）。
- 页面新增推理解释面板（`components/OntologyExplorer/OntologyInferenceExplanationPanel.tsx`）与关系类型选择器（`RelationshipTypePicker.component.tsx`），交互未细读【未核实】。

**状态**

| 状态 | 依据 |
| --- | --- |
| 加载 | `label.loading-graph` `OntologyExplorer.tsx:288-293`；加载更多 `label.loading-more-terms` :424-429 |
| 失败 | `server.entity-fetch-error` `OntologyExplorer.tsx:271-276`；同时弹 toast hook:897-901 |
| 全局空（引导） | `message.ontology-empty-title/description`，三张特性卡，按钮“浏览术语库” `OntologyExplorer.tsx:82-125,342-344` |
| 过滤 / 搜索为空 | `message.no-hierarchical-relations-found` :306、`no-relations-for-selected-filter` :320、`no-data-available-for-selected-filter` :333 |
| 需配置（RDF 未开启） | **没有专门提示**：只隐藏 Turtle/RDF-XML 导出（`OntologyExplorer.tsx:549-560`），glossary/term 范围改走数据库 |
| 权限不足 | 页面没有权限占位；非管理员调用 /rdf/status 得到 403，被当作“未开启”（`rdfAPI.ts:40-47`）→ **非管理员永远走未开启分支**。【2.1.1 核对】已变：/rdf/status 对已登录用户都返回真实状态，非管理员不再走“未开启”分支；导出 Turtle / RDF-XML 仍调用 `GET /v1/rdf/glossary/{id}/export`（authorizeAdmin），非管理员看到导出入口但调用会 403【推断，未运行】（`RdfResource.java:336-348,1670-1704`；`ui/src/rest/rdfAPI.ts:420-428,469-474` @2.1.1） |

**权限**：UI 侧未见权限检查（OntologyExplorer 目录中没有 permission 相关调用）；数据可见性取决于后端对 glossary/term/metric 的 VIEW 授权【推断】。

**RDF 授权全表（2.0.3，历史；2.1.1 见本段后的核对）**：`RdfResource` 的 14 个端点（status、debug/glossary-relations、entity/{type}/{id}、graph/explore、graph/explore/export、
sparql GET/POST、sparql/update、inference/lineage/{id}、glossary/graph、search/semantic、search/similar、glossary/{id}/export、
search/recommendations/{userId}）在方法体开头都调用 `authorizeAdmin`（R:127,178,218,292,354,459,479,501,610,742,786,828,881,942）；
`svc/resources/rdf/RdfReindexResource.java:120`（GET /v1/rdf/reindex/failures）同样只限管理员。**例外**：`svc/resources/rdf/RdfSqlResource.java`
注入了 Authorizer（:31），但 POST /v1/rdf/sql/query（:54，executeSqlOverRdf）和 POST /translate（:104，translateSqlToSparql）都没有调用授权，
也不接收 SecurityContext；RDF 开启时任何已登录用户都能执行。

【2.1.1 核对】已变，上段为 2.0.3 的历史事实。2.1.1 的 `RdfResource` 有 41 个端点（`svc/resources/rdf/RdfResource.java` @2.1.1，行号为方法注解行）：
- 仅管理员（authorizeAdmin）：validate、rules（列表、读、写、删、materialize、validate）、insights（important、recompute-centrality、recompute-communities、communities、
  path、recommendations、tag-cooccurrence、glossary-reach、tag-popularity）、ontology/extensions（列表、读、写、删、validate）、debug/glossary-relations、
  entity/{type}/{id}/diff、graph/explore、graph/explore/export、queries/templates、sparql GET/POST、sparql/update、inference/lineage/{id}、glossary/graph、
  search/semantic、search/similar、glossary/{id}/export、search/recommendations/{userId}（:385-1737）。
- 非仅管理员：`GET /status`（已登录即可，:336-348）；`GET /ontology`（返回 OM 规范本体，未调用授权，:920-954）；`GET/PUT /queries/saved`（本人的保存查询，:1163-1195）；
  `GET /entity/{type}/{id}`（该实体 VIEW_ALL，:974-1004）；`POST /sparql/agent`（`EXECUTE_SPARQL_QUERY` 策略，:1331-1405；路径见 `AgentSparqlTransport.java:39`）。
- `RdfSqlResource` 两个端点改为 authorizeAdmin（`RdfSqlResource.java:87,128`）；`RdfReindexResource` 只改了 import。
- 另新增 `/v1/lod/entity/{entityType}/{id}`（`svc/resources/rdf/LodResource.java:41,61-62`），返回到有权限的 RDF 表示的 303 跳转；
  以及按术语库授权、RDF 关闭也可用的 `/v1/glossaries/{id}/exportOntology`、`/{id}/sparql`（§3.1 核对）。

**依赖**：`conf/openmetadata.yaml:857-878`：`rdf.enabled`（RDF_ENABLED，默认 false）、baseUri、storageType（默认 FUSEKI，另可选 QLEVER）、
remoteEndpoint（默认 http://localhost:3030/openmetadata）、推理开关（默认关闭）、批量与重试参数。/rdf/status 返回 enabled、inference
（级别 NONE/RDFS/OWL_LITE/OWL_DL/CUSTOM）、storageType、projectionState（R:128-160）。页面标注 BETA（`OntologyExplorerPage.tsx:73-77`），
没有 feature flag。SPARQL、语义搜索、相似实体、推荐、推理血缘等后端已有，本页未使用。
【2.1.1 核对】配置移到 `conf/openmetadata.yaml:953-997`，新增：`shaclValidationMode`（OFF / REPORT / ENFORCE_IMPORTS，默认 REPORT）、`materializedInferenceEnabled`
（在 Fuseki 内物化推理规则，默认 false）、`strictOwlProfile`（默认 true）、`dereferenceableIris`、`aiEnabled`、`federation`、`storageMaintenance` 等；
`inferenceEnabled`、`defaultInferenceLevel` 标为弃用且被忽略，OM 不再在自身进程内运行推理机（`spec/api/configuration/rdfConfiguration.json:21-31,155-197` @2.1.1）。
SPARQL 现有独立页面 `/governance/sparql`（§1 第 1 条）。Fuseki 改用上游发布镜像，见 031 research R5。

### 3.3 分类（含标签详情）

**路由**：`/tags`、`/tags/:fqn` → `TagsPage`（外包 AdminProtectedRoute，hasPermission=分类查看权限，`ClassificationRouter.tsx:27-54`）；
`/tags/:fqn/versions/:version` → `ClassificationVersionPage`；标签详情 `/tag/:fqn[/:tab[/:subTab]]` → `TagPage`（不经 AdminProtectedRoute）。

**页面结构**：左栏是分类列表（名称、标签数、“已禁用”徽标；getAllClassifications，fields=termCount,owners,domains，limit=1000，`TagsPage.tsx:153-163,707-760`）；
右侧 `components/Classifications/ClassificationDetails/ClassificationDetails.tsx` 显示标题、描述、互斥开关（:522）、标签表格（:641），以及“更多”菜单（启用/禁用、编辑、导入、导出，:395-440）。
新建和编辑用抽屉（ClassificationFormDrawer、TagFormDrawer；表单 TagsForm.tsx:471-600：名称、显示名、图标/颜色、owners、domains、描述（必填）、mutuallyExclusive）。
标签详情的标签页有 overview、assets、activity_feed、data_observability（嵌入数据质量看板），另有扩展点（`TagPage.tsx:601-719`）；头部菜单：重命名、样式、启用/禁用、删除（:505-581）。

**字段**

| 实体 | 字段 / 枚举 |
| --- | --- |
| Classification `spec/entity/classification/classification.json`（必填 id、name、description） | name、displayName、description、termCount、usageCount、provider（system/user/automation，默认 user）、disabled（默认 false）、mutuallyExclusive（默认 false）、owners、reviewers、domains、entityStatus（7 值，同 §3.1）、autoClassificationConfig{enabled（默认 false）、conflictResolution（highest_confidence/highest_priority/most_specific）、minimumConfidence（0–1，默认 0.6）、requireExplicitMatch（默认 true）} |
| Tag `spec/entity/classification/tag.json`（必填 id、name、description） | 上述通用字段，加 style{color, iconURL, coverImage}、classification、parent、children、deprecated、dataProducts、recognizers[]（`spec/type/recognizer.json`）、autoClassificationEnabled（默认 false）、autoClassificationPriority（默认 50） |

**操作 → 接口**（UI `ui/src/rest/tagAPI.ts`；C = `svc/resources/tags/ClassificationResource.java`，Tg = `TagResource.java`）

| 操作 | UI | 后端 |
| --- | --- | --- |
| 列出 / 获取分类 | getAllClassifications :48；getClassificationByName :97 | GET /v1/classifications · listClassifications · C:101；GET /name/{name} · C:201 |
| 新建 / 编辑分类（含 disabled、mutuallyExclusive） | createClassification :117；patchClassification :126 | POST · createClassification · C:297；PATCH /{id} · patchClassification · C:338 |
| 删除分类 | deleteClassification :109，**固定 recursive=true、hardDelete=true** | DELETE /{id} · deleteClassification · C:395 |
| 恢复 | UI 无 | PUT /restore · restoreClassification · C:468 |
| 版本 | getClassificationVersionsList :180、getClassificationVersionData :188 | GET /{id}/versions · C:241；/{id}/versions/{v} · C:265 |
| 导出 / 导入 CSV | exportClassificationInCSVFormat :199（异步）；导入经通用导入页（具体拼接路径【未核实】） | GET /name/{name}/exportAsync · C:490；PUT /name/{name}/import · C:539、/importAsync · C:573 |
| 列出 / 获取标签 | getTags :40；getTagByFqn :135 | GET /v1/tags · listTags · Tg:160；/name/{fqn} · Tg:272 |
| 新建 / 更新标签 | createTag :143；updateTag :152 | POST · createTag · Tg:371；PUT · createOrUpdateTag · Tg:449 |
| 编辑 / 禁用标签 | patchTag :158（翻转 disabled，TagsPage.tsx:473-480） | PATCH /{id} · patchTag · Tg:393 |
| 删除标签 | deleteTag :167，**硬删、递归** | DELETE /{id} · deleteTag · Tg:470 |
| 资产批量打标签 / 去标签 | addAssetsToTags :62；removeAssetsFromTags :80 | PUT /{id}/assets/add · Tg:569；/remove · Tg:594 |
| 标签资产列表 | 搜索接口（TagPage.tsx:441-446） | GET /v1/search/query（后端另有 GET /{id}/assets，Tg:619，UI 未用） |
| 识别器反馈 | 开源 UI 未接入 | POST /name/{fqn}/feedback · Tg:706；GET /feedback/pending · Tg:781；GET /{id}/recognizers · Tg:817 |

后端约束：system 分类不能导入导出（`svc/jdbi3/ClassificationRepository.java:303-312`），也不能改名（:560-563）；system 实体不能删除
（`svc/jdbi3/EntityRepository.java:8367-8372`）；分类被禁用时，其下标签读取时继承 disabled，但不落库（`svc/jdbi3/TagRepository.java:373-398`）。

**状态**：加载用骨架屏和 Loader（`TagsPage.tsx:707,832`）；没有分类时显示 `message.classification-empty-state-title` 和三步引导（`label.create-a-classification`、
`add-tags-inside-it`、`tag-your-assets`，:796-826）；详情读取失败时显示 ErrorPlaceHolder（`TagPage.tsx:814-819`）；标签不存在时显示 NO_DATA（:822-832）；
权限不足时路由层显示 PERMISSION 占位，表格操作列提示 `message.no-permission-for-action`；分类禁用后编辑和导入不可用，并提示 `message.disabled-classification-actions-message`
（`ui/src/utils/ClassificationUtils.tsx:168-170`；`ClassificationDetails.tsx:270-300`）。

【2.1.1 核对】分类与标签的接口路径未变：`ClassificationResource.java` 无变化；`TagResource.java` 只给原先没有授权调用的接口补了授权：标签资产列表、
资产计数、识别器反馈等改为按策略授权（具体操作类型未逐个核对），`GET /feedback/pending` 改为 authorizeAdmin（`svc/resources/tags/TagResource.java` 2.0.3→2.1.1 diff 的 7 处改动，
2.1.1 行号约 :660-968）。
两个 schema 只改为 JSON Schema 2020-12。UI 删除仍为硬删（`ui/src/rest/tagAPI.ts:109-111,167-173` @2.1.1）。

**权限**：路由 hasViewPermissions(CLASSIFICATION)；新建分类需 Create(CLASSIFICATION)（`TagsPage.tsx:118-125`）；标签操作看 TAG 权限或所在分类的 EditAll
（:535-566）；导出需 ViewAll、导入需 EditAll（`ClassificationDetails.tsx:279-300`）；标签详情用 getEntityPermission(TAG)（`TagPage.tsx:316-318`）。
后端走基类策略授权，recognizers 接口单独授权（Tg:860,910）。

**依赖与未发布**：开源 UI 中自动分类配置、识别器反馈、分类评审人组件都返回 null，附加标签页返回空列表（`ui/src/utils/TagClassBase.ts:257-290`）
→ schema 和后端支持 autoClassificationConfig、recognizers，但**开源 UI 没有编辑入口**【推断：是 Collate 扩展点】。自动分类执行器位于 CCL 采集框架（见上一份调研 §5）。

### 3.4 指标（含详情）

**路由**：`/metrics` → MetricListPage；`/metrics/add-metric` → AddMetricPage；详情 `/metric/:fqn[/:tab]` 经 EntityRouter →
`pages/MetricsPage/MetricDetailsPage/MetricDetailsPage.tsx` → `components/Metric/MetricDetails/MetricDetails.tsx`；版本页和导入页也由 EntityRouter 提供（`EntityRouter.tsx:42-64`）。

**页面结构**：列表数据来自**搜索索引**（SearchIndex.METRIC，可按 entityStatus 过滤，`MetricListPage.tsx:220-241`），列：名称、描述、术语、状态、owners、tags、
domains、最近更新（:480-630）；有“添加指标”和“更多”菜单（导出、导入，:672-725），支持多选批量删除（:855-873）。新建表单字段：name、displayName、description、granularity、metricType、
language、unitOfMeasurement（选 OTHER 时填 customUnitOfMeasurement）、code（`AddMetricPage.tsx:79-310`）。详情页标签页：overview、expression、activity_feed、
lineage、custom_properties；概览部件包括相关指标、维度、度量（`ui/src/utils/MetricEntityUtils/MetricUtils.tsx:58-190`）。

**字段** `spec/entity/data/metric.json`（必填 id、name）

| 字段 | 类型 / 枚举 |
| --- | --- |
| metricExpression | {language: SQL/Java/JavaScript/Python/External, code} |
| metricType | COUNT、SUM、AVERAGE、RATIO、PERCENTAGE、MIN、MAX、MEDIAN、MODE、STANDARD_DEVIATION、VARIANCE、SIMPLE、CUMULATIVE、DERIVED、CONVERSION、OTHER |
| unitOfMeasurement | COUNT、DOLLARS、PERCENTAGE、TIMESTAMP、SIZE、REQUESTS、EVENTS、TRANSACTIONS、OTHER；另有 customUnitOfMeasurement |
| granularity | SECOND、MINUTE、HOUR、DAY、WEEK、MONTH、QUARTER、YEAR |
| dimensions[] | {name*, fullyQualifiedName, type: CATEGORICAL/TIME, description, expression} |
| measures[] / filters[] | {name*, aggregation, description, expression} / {where*} |
| relatedMetrics / assets / derivedFrom | 实体引用 |
| 通用字段 | owners、reviewers、followers、tags、domains、dataProducts、votes、extension、certification、entityStatus、provider、deleted |

**操作 → 接口**（UI `ui/src/rest/metricsAPI.ts`；M = `svc/resources/metrics/MetricResource.java`）

| 操作 | UI | 后端 |
| --- | --- | --- |
| 列表 | searchQuery（没有调用 getMetrics :27） | GET /v1/search/query（后端另有 GET /v1/metrics · listMetrics · M:101） |
| 详情 | getMetricByFqn :41 | GET /name/{fqn} · M:193 |
| 新建 / 编辑 | createMetric :122；patchMetric :57 | POST · createMetric · M:294；PATCH /{id} · M:505 |
| 删除（批量时逐条请求） | deleteMetricAsync :150 | DELETE /async/{id} · deleteMetricAsync · M:668（另有 DELETE /{id} · M:646） |
| 恢复 | restoreMetric :66（MetricDetails.tsx:143） | PUT /restore · M:715 |
| 版本 | getMetricVersions :75、getMetricVersion :83 | GET /{id}/versions · M:240；/{id}/versions/{v} · M:263 |
| 关注 / 投票 | add/removeMetricFollower :100/:111；updateMetricVote :91 | PUT /{id}/followers · M:562；DELETE · M:592；PUT /{id}/vote · M:619 |
| 导出 / 导入 | exportMetricDetailsInCSV :131（异步，结果在 CSV 任务托盘）；导入经通用导入页 | GET /name/{name}/exportAsync · M:380；PUT /name/{name}/import · M:433、/importAsync · M:469 |
| 自定义单位 | getCustomUnitsOfMeasurement :156 | GET /customUnits · M:737 |
| 批量 upsert | UI 未用 | PUT /bulk · bulkCreateOrUpdateMetrics · M:340 |

**状态**：加载用 Loader 和 PageLoader；空状态显示 `message.metric-empty-state-title` 和三步引导（`label.define-it`、`define-the-action`、`assign-an-owner`，`MetricListPage.tsx:740-780`）；
失败时显示 ErrorPlaceHolder，以及 `server.fetch-entity-permissions-error`、`server.entity-fetch-error`；详情页在既无 ViewAll 也无 ViewBasic 时显示 PERMISSION 占位（`MetricDetailsPage.tsx:358-365`）；
列表页没有查看权限时不发请求，此时界面显示什么【未核实】。

**权限**：getResourcePermission(METRIC)（`MetricListPage.tsx:209-213`），按钮分别判断 Create、EditAll（导入导出）、Delete；详情用 getEntityPermissionByFqn；
后端走基类授权；没有 AdminProtectedRoute。**依赖**：列表依赖 ES/OpenSearch。没有 feature flag。

【2.1.1 核对】指标变化较大（出处 @2.1.1）：
- 路由：`/metrics/add-metric` 与 AddMetricPage 已删除，新建改为列表页抽屉，表单字段取自 Intake Form（`components/Metric/AddMetric/useMetricCreateDrawer.tsx`、
  `useMetricIntakeForm.ts:17-24`；列表页调用 :395-396,1306）。
- 列表仍用搜索接口（`pages/MetricsPage/MetricListPage/MetricListPage.tsx:350-357`），新增状态列与按 entityStatus 过滤（:191-201,1058-1062），并按层级展示。
- Schema 新增 `parent`、`metricGroup`、`children`、`childrenCount`（指标变体层级，FQN 保持扁平）、`createdAt`、`createdBy`、`experts`（`spec/entity/data/metric.json`）；
  升级迁移给已有指标补 `entityStatus=Approved`（031 research R7）。
- 新增接口：`GET /v1/metrics/hierarchy`、`/{id}/hierarchy`、`PATCH /name/{fqn}`、`DELETE /name/{fqn}`、`PUT /{name}/assets/add|remove`、`GET /{id}/assets`、
  `GET /{id}/observability`、`GET /documentation/csv`（`svc/resources/metrics/MetricResource.java:140-142,476-478,843,1061,1126-1256,680`）；新增指标组实体
  `/v1/metricGroups`（`MetricGroupResource.java:79`，含成员增删）。上表行号为 2.0.3 的。
- 新增种子工作流 `MetricApprovalWorkflow`（metric 的事件触发审批，见 §3.6 核对）。

### 3.5 列批量操作（Beta）

**路由**：`/column-bulk-operations` 没有权限包裹（`AuthenticatedAppRouter.tsx:814-817`）；同一页面在 `/settings/column-bulk-operations` 下
外包 `AdminProtectedRoute hasPermission={false}`，只允许管理员（`SettingsRouter.tsx:904-911`）。两个入口的权限不一致。

**页面结构**：`pages/ColumnBulkOperations/ColumnGrid/ColumnGrid.component.tsx` 按列名把各资产中的列聚合成网格，显示唯一列数和出现次数；
选中列后可编辑 displayName、description、tags、glossaryTerms，未提交的改动以“待提交变更”显示。过滤项（`ColumnGrid/constants/ColumnGrid.constants.ts:43-110`）：
service、serviceType、domains、资产类型（table/dashboardDataModel/topic/container/searchIndex）、tags、glossaryTerms、metadataStatus（MISSING/INCOMPLETE/INCONSISTENT/COMPLETE）。

**请求字段**：`spec/api/data/bulkColumnUpdateRequest.json` 支持两种模式。① 条件匹配：columnName（精确匹配，区分大小写）、entityTypes、serviceName、databaseName、
schemaName、domainId，统一设置 displayName、description、tags（空数组表示清空）。② 显式列表：columnUpdates[]{columnFQN, entityType, displayName, description, tags}。另有 dryRun 参数。
预览响应见 `bulkColumnUpdatePreview.json`。

**操作 → 接口**（UI `ui/src/rest/columnAPI.ts`；Col = `svc/resources/columns/ColumnResource.java`，`@Path("/v1/columns")` :62）

| 操作 | UI | 后端 |
| --- | --- | --- |
| 网格分页 | getColumnGrid :222 | GET /v1/columns/grid · getColumnGrid · Col:257（参数 size、cursor、columnNamePattern、entityTypes、serviceName、serviceTypes、databaseName、schemaName、domainId、hasConflicts、hasMissingMetadata、metadataStatus、tags、glossaryTerms） |
| 批量更新 | bulkUpdateColumnsAsync :96（使用 columnUpdates 模式） | POST /bulk-update-async · Col:588，返回 jobId，后台执行 |
| 结果回传 | WebSocket `BULK_ASSETS_CHANNEL`（ColumnGrid.component.tsx:1750-1761） | 通过 WebSocket 发送开始、完成、失败通知（Col:620-652） |
| 预览、搜索、CSV 导入导出 | rest 中定义了 bulkUpdateColumnsPreview :85、searchColumns :54、exportColumnsCSV :107、importColumnsCSV :141/:176，**页面没有调用** | POST /bulk-update-preview · Col:375；GET /search · Col:202；GET /export · Col:413；POST /import · Col:459、/import-async · Col:516 |
| 单列读写 | — | GET/PUT /name/{fqn} · Col:83/138 |

后端**只能写入 table 和 dashboardDataModel 的列**，其他类型抛异常（`svc/jdbi3/ColumnRepository.java:223-227`）；单列失败只记为失败行，不中断整批（:776-860）。

**状态**：没有数据时显示 `message.no-columns-to-work-with`；过滤后无结果有单独占位（`ColumnGrid.component.tsx:2380-2392`）；未选中列时提示 `message.select-columns-to-edit`；
没有改动时提示 `message.no-changes-to-save`；提交后提示 `server.bulk-update-initiated`；取数失败弹 toast。没有专门的权限不足页面。

**权限**：UI 主路由不检查权限；后端写操作按父实体的 PATCH 授权（`ColumnRepository.java:374-384`），读单列需要 VIEW_BASIC；**/grid 和 /search 没有授权调用**
（`ColumnRepository.java:97-134`），搜索层是否按 RBAC 过滤【未核实】。**依赖**：ES/OpenSearch 聚合（`ColumnRepository.java:88-93`）、WebSocket。

### 3.6 工作流（定义、实例、状态）

**路由**：`/workflows` → WorkflowsPage（卡片列表）；`/workflows/:fqn/:tab` → WorkflowBuilder；两者都外包 AdminProtectedRoute 且不传 hasPermission，**只允许管理员**。

**页面结构**：列表页有标题、副标题，以及“新建工作流”弹窗（名称和描述，`WorkflowsPage.tsx:114-130,394-481`，受开源能力开关限制）。构建器有 `workflow-builder` 和 `execution-history`
两个标签页（`ui/src/constants/WorkflowBuilder.constants.ts:186-191`），由画布、节点配置侧栏和头部（编辑、运行、校验、保存、删除、改显示名）组成。触发器为 noOp 的工作流显示“系统”徽标，
不可编辑（`WorkflowHeader.tsx:116-130`；`ui/src/hooks/useWorkflowMode.ts:145-180`）。执行历史列：执行时间、状态、实体、耗时（`WorkflowExecutionHistory.tsx:128-177`）。

**字段**（`spec/governance/workflows/`）

| schema | 字段 / 枚举 |
| --- | --- |
| `workflowDefinition.json`（必填 name、description） | id、name、displayName、fullyQualifiedName、description、owners、version、deleted、deployed、suspended、config{storeStageStatus，默认 false}、trigger{type: eventBasedEntity/noOp/periodicBatchEntity}、nodes[]、edges[] |
| `elements/edge.json` | from、to、condition |
| `elements/nodeType.json` | automatedTask、userTask、endEvent、startEvent、gateway |
| `elements/nodeSubType.json` | userApprovalTask、checkEntityAttributesTask、setEntityAttributeTask、setEntityCertificationTask、setGlossaryTermStatusTask、endEvent、startEvent、createAndRunIngestionPipelineTask、runAppTask、rollbackEntityTask、dataCompletenessTask、parallelGateway、sinkTask、createRecognizerFeedbackApprovalTask、applyRecognizerFeedbackTask、rejectRecognizerFeedbackTask、checkChangeDescriptionTask、policyAgentTask、createAndRunAIAutomationTask |
| `elements/triggers/eventBasedEntityTrigger.json` | config{entityType, entityTypes, events (Created/Updated), exclude, include, filter}、output |
| `elements/triggers/periodicBatchEntityTrigger.json` | config{schedule, entityType, entityTypes, filters, batchSize}、output |
| `workflowInstance.json` | id、workflowDefinitionId、startedAt、endedAt、variables、timestamp、status（RUNNING/FINISHED/FAILURE/EXCEPTION/SUPERSEDED）、exception |
| `workflowInstanceState.json` | id、workflowInstanceId、workflowInstanceExecutionId、workflowDefinitionId、stage{name, displayName, startedAt, endedAt, tasks, variables}、timestamp、status、exception |

种子工作流共 18 个（`openmetadata-service/src/main/resources/json/data/governance/workflows/`）。其中 eventBasedEntity 触发的 3 个：GlossaryApprovalWorkflow（glossaryTerm）、
AIAssetApprovalWorkflow、RecognizerFeedbackReviewWorkflow；其余 15 个是 noOp 触发的任务类工作流，如 DescriptionUpdate、TagUpdate、OwnershipUpdate、RequestApproval、IncidentLifecycle 等。

【2.1.1 核对】（出处 @2.1.1）种子工作流变为 19 个，新增 `MetricApprovalWorkflow`（eventBasedEntity，实体类型 metric），事件触发的变为 4 个，noOp 的 15 个不变
（`openmetadata-service/src/main/resources/json/data/governance/workflows/MetricApprovalWorkflow.json`）。Schema：`nodeSubType` 新增 `collectMetadataTask`
（`spec/governance/workflows/elements/nodeSubType.json`）；`workflowInstance.status` 新增 `CANCELLED`（`spec/governance/workflows/workflowInstance.json:10-20`）；
`workflowDefinition.json` 字段、`nodeType`、触发器类型未变（触发器目录仍只有 eventBasedEntity、periodicBatchEntity、noOp）。

**操作 → 接口**（UI `ui/src/rest/workflowDefinitionsAPI.ts`；WD = `svc/resources/governance/WorkflowDefinitionResource.java`）

| 操作 | UI | 后端 |
| --- | --- | --- |
| 列表 / 详情 | getWorkflowDefinitions :32；getWorkflowDefinitionByFQN :56 | GET /v1/governance/workflowDefinitions · listWorkflowDefinitions · WD:86；GET /name/{fqn} · WD:239 |
| 新建 | createWorkflowDefinition :45（受开源能力开关关闭） | POST · createWorkflowDefinition · WD:321 |
| 保存画布 | updateWorkflowDefinition :99（PUT） | PUT · createOrUpdateWorkflowDefinition · WD:403 |
| 改显示名 | patchWorkflowDefinition :112 | PATCH /{id} · WD:345 |
| 校验 | validateWorkflowDefinition :131 | POST /validate · WD:541（VIEW_ALL） |
| 立即运行 | triggerWorkflow :124；只在 periodicBatchEntity 且没有 cron 时显示按钮（`useWorkflowMode.ts:24-49`） | POST /name/{fqn}/trigger · WD:586；暂停时返回 400 WORKFLOW_SUSPENDED，未部署时返回 400 TRIGGER_FAILED |
| 删除 | deleteWorkflowByFQN :151（硬删，受能力开关关闭） | DELETE /name/{fqn} · WD:487 |
| 执行历史 | getWorkflowInstancesByFQN :69 | GET /v1/governance/workflowInstances · listWorkflowInstances（`WorkflowInstanceResource.java:57`；参数 limit、offset、startTs、endTs、latest、workflowDefinitionName、entityLink 等） |
| 实例阶段 | getWorkflowInstanceDetails :88 | GET /v1/governance/workflowInstanceStates/{defName}/{instanceId}（`WorkflowInstanceStateResource.java:117`） |
| 暂停、恢复、重新部署、版本、恢复删除 | UI 未调用 | PUT /name/{fqn}/suspend · WD:662、/resume · WD:710（EDIT_ALL）；POST /{id}/redeploy · WD:206；GET versions · WD:135/288；PUT /restore · WD:519 |

【2.1.1 核对】接口路径未变，行号为 2.0.3 的（2.1.1：list WD:103、get by name :262、create :344、PUT :428、PATCH /{id} :369、validate :567、trigger :612、
delete by name :513、suspend :692、resume :740、redeploy :226、restore :545，均为 operationId 行）。新增：`PATCH /name/{fqn}`（:399）、`DELETE /async/{id}`（:483）、
`POST /v1/governance/workflowInstances/{id}/terminate`（authorizeAdmin，`WorkflowInstanceResource.java:164-166`），以及 `/v1/changeRequests`（`ChangeRequestResource.java:54`，6 个 GET、3 个 POST，用途未细读【未核实】）。
`svc/resources/governance/WorkflowDefinitionResource.java` @2.1.1。

**状态**：加载时显示 Loader；列表为空时显示 `message.put-your-data-operations-on-autopilot`、`message.workflow-empty-description` 和三步引导（`label.pick-a-trigger`、
`define-the-action`、`sit-back`，`WorkflowsPage.tsx:93-110,285-302`）；执行历史为空时显示 NO_DATA；有未保存改动时弹 UnsavedChangesModal；运行成功提示 `message.workflow-triggered-successfully`；
实例状态徽标映射见 `WorkflowExecutionHistory.tsx:60-73`；非管理员看到 PERMISSION 占位。

**权限**：UI 仅限管理员。后端：定义 CRUD 走基类策略授权，validate 需 VIEW_ALL，suspend/resume 需 EDIT_ALL，实例和实例状态需 WORKFLOW_DEFINITION 的 VIEW_ALL
（`WorkflowInstanceResource.java:117-120`；`WorkflowInstanceStateResource.java:110,174,202`）。2.0.3 中 **trigger（WD:586-661）和 redeploy（WD:206-238）没有授权调用**，
任何已登录用户都能调用（见 §2 的认证说明）。
【2.1.1 核对】已变：trigger 与 redeploy 都改为要求该工作流定义的 EDIT_ALL（`WorkflowDefinitionResource.java:243-246,636-639` @2.1.1）；PATCH 另对 copy / move
操作按目标路径授权（:392,422,800-807）。

**依赖与开源限制**：Flowable `flowable-engine 7.2.0`（`openmetadata-service/pom.xml:959-961`），复用 OM 数据库连接（`svc/governance/workflows/WorkflowHandler.java:248-270`）；
运行参数来自系统设置 WorkflowSettings（`spec/configuration/workflowSettings.json`：执行器线程池、历史清理默认 7 天等）。**开源 UI 能力开关**（`ui/src/utils/WorkflowClassBase.ts:26-37`）：
allowCreateWorkflow、allowDeleteWorkflow、allowStructuralGraphEdits、showWorkflowNodePalette、allowFullStartNodeConfiguration、allowScheduledTrigger 均为 false，
只有 allowStartNodeFilterScheduleAndBatchEdit、allowViewModeDrag 为 true；e2e `pw/Features/Workflows/WorkflowOssRestrictions.spec.ts` 覆盖这些限制。
【推断】完整的可视化构建器是 Collate 商业扩展；后端接口本身不受这些开关限制。
【2.1.1 核对】开关与取值未变，改由 `getCapabilities()` 返回（`ui/src/utils/WorkflowClassBase.ts:18-25,53-64` @2.1.1）；新增扩展点：列表页顶部区块、卡片页脚、
列表页标签页、外部编辑器链接、工作流路径（:66-90），开源实现均为空或默认。Flowable 仍为 7.2.0（`openmetadata-service/pom.xml:959-961` @2.1.1）。

## 4. 上下文中心

### 4.0 总体约定

| 项 | 结论与依据 |
| --- | --- |
| REST 文件 | 文章 `ui/src/rest/knowledgeCenterAPI.ts`；文件与文件夹在 **`ui/src/rest/assetAPI.ts`**（不是 `driveAPI.ts`，后者是 `/drives` 数据资产接口，`driveAPI.ts:34-40`）；记忆 `ui/src/rest/contextMemoryAPI.ts` |
| 后端基路径 | 文章 `/v1/contextCenter/pages`（`svc/resources/knowledge/KnowledgePageResource.java:77`）；文件 `/v1/contextCenter/drive/files`（`svc/resources/drive/ContextFileResource.java:93`）；文件夹 `/v1/contextCenter/drive/folders`（`FolderResource.java:50`）；记忆 `/v1/contextCenter/memories`（`svc/resources/context/ContextMemoryResource.java:77`） |
| 实体类型名 | page、contextFile、folder、contextMemory |
| UI 权限资源 | UI 的 ResourceEntity 只有 `KNOWLEDGE_PAGE='page'` 和 `CONTEXT_MEMORY='contextMemory'`（`ui/src/context/PermissionProvider/PermissionProvider.interface.ts:75,99`），**没有 contextFile 和 folder**：文件页、归档页、概览页都按 page 权限控制按钮，后端却按 contextFile/folder 授权，两者可能不一致【推断，未运行验证】 |
| 菜单外路由 | `/context-center/filter`、`/context-center/integrations`，见 §4.7 |

【2.1.1 核对】四个后端基路径与实体类型名未变（`KnowledgePageResource.java:83`、`ContextFileResource.java:100`、`ContextMemoryResource.java:102` @2.1.1；
FolderResource 只改实现，无新路径）。UI 的 ResourceEntity 移到 `ui/src/enums/permissions.enum.ts`，仍只有 `page`（:56）和 `contextMemory`（:80），没有 contextFile、folder；
文件页仍按 page 权限控制（`ContextCenterDocumentsPage.tsx:525` @2.1.1）。新增：文件可设 `shareConfig`（与记忆同一结构），后端新增 `ContextFileVisibility.java`
（`spec/entity/data/contextFile.json`、`svc/resources/drive/ContextFileVisibility.java` @2.1.1）；文章、文件夹、文件改为带状态类型的实体接口。
菜单新增 AI Context，见 §1 第 1 条。
### 4.1 概览

**路由**：`/context-center/overview` → `ui/src/pages/ContextCenterPage/ContextCenterDashboardPage/ContextCenterDashboardPage.tsx`（`ContextCenterRouter.tsx:80-82`）。

**结构与数据来源（推断 (a) 的证据）**：

| 区块 | 前端调用（Dashboard 行号） | REST 函数 | 后端 |
| --- | --- | --- | --- |
| 文章卡：总数加最近 3 条 | fetchRecentArticles :181（按 updatedAt 倒序，总数取 `paging.total`） | getListKnowledgePages `knowledgeCenterAPI.ts:47` | GET /v1/contextCenter/pages · listKnowledgePages · `KnowledgePageResource.java:114` |
| 文件卡：总数、最近文件、文件夹数 | fetchDocuments :199；fetchFolders :214 | listContextFiles `assetAPI.ts:114`；listFolders :92 | GET /drive/files · listDriveFiles · `ContextFileResource.java:153`；GET /drive/folders · listDriveFolders · `FolderResource.java:88` |
| 记忆卡 | fetchMemories :227（按 updatedAt） | getListContextMemories `contextMemoryAPI.ts:33` | GET /memories · listContextMemories · `ContextMemoryResource.java:112`（带 sortBy 时走搜索索引分支） |
| 最常被引用的记忆（上限 10） | fetchMostCitedMemories :244（按 usageCount 倒序） | 同上 | 同上 |
| 文件夹卡（展开后取文件） | `components/ContextCenter/DashboardFoldersCard/...:59` | listContextFiles({folderId}) | GET /drive/files?folderId= |
| 最近浏览 | `useCurrentUserPreferences().recentlyViewedQuickLinks`（:90-92） | **无网络请求** | 无：保存在浏览器 localStorage（`ui/src/hooks/currentUserStore/useCurrentUserStore.ts:69,104-115`） |
| 新建文章 / 快捷链接 / 上传 / 新建文件夹 | `ui/src/utils/ContextCenterPureUtils.ts:107-135`；Dashboard :140-177,705-715 | postKnowledgePage 等 | POST /pages 等（见 §4.2、§4.3） |

调用入口：`ContextCenterDashboardPage.tsx:268-282` 的 useEffect 并发请求上述 5 个列表接口，并同时请求权限。
【2.1.1 核对】未变：仍是 fetchRecentArticles、fetchDocuments、fetchFolders、fetchMemories、fetchMostCitedMemories 五个列表请求加权限请求，最近浏览仍取自本地偏好
（`ContextCenterDashboardPage.tsx:191-282,387-398` @2.1.1）。

**状态**：5 个加载状态合并为一个（:117-122）；全部计数为 0 时整页显示空状态（`label.give-your-ai-something-to-know`、`message.context-center-dashboard-empty-subtitle`，:469-519）；
卡片也各有空状态（`message.recently-viewed-empty-description`、`message.most-cited-empty-description`、`message.no-folders-yet-create-one`）；失败时只弹 toast，没有专门的失败状态。

**权限**：只用 page 资源的 Create 权限控制新建和上传按钮（:131-134）。**依赖**：上传需要对象存储；usageCount 由谁累加，UI 里没有写入点【推断：由外部 Agent 使用时写入】。

### 4.2 文章（含详情、版本）

**路由**：`/context-center/articles`、`articles/:fqn[/:tab[/:subTab]]`、`articles/:fqn/versions/:version` 都由 `ContextCenterArticlesPage.tsx` 处理
（`ContextCenterRouter.tsx:84-96`），组件内按参数切换为版本页（`KnowledgePageVersionPage`）、详情（`KnowledgePageDetailComponent`）或列表（`KnowledgePageListComponent`），左侧显示层级树 `KnowledgePagesHierarchy`。

**字段** `spec/entity/data/page.json`（创建体 `spec/api/data/createPage.json`，必填 name、pageType、page）

| 字段 | 类型 / 枚举 |
| --- | --- |
| pageType | Article / QuickLink（:15） |
| page | oneOf：`article.json`（publicationDate、relatedArticles）/ `quickLink.json`（url 必填） |
| processingStatus | Queued / Processing / Processed / Failed（:21）；另有 processingError、extractionStats、memoryCount（2.0.3 **服务端没有写入代码**；【2.1.1 核对】已变：由记忆抽取写入，需配置 LLM，`svc/context/center/PageContextProcessingEngine.java:40,154-160` @2.1.1；另新增 `extension`（自定义属性）与只读的 `neverExtracted`，`spec/entity/data/page.json` @2.1.1） |
| entityStatus | 7 值；createPage 默认为 Approved |
| 其他 | name、displayName、description（markdown 正文）、owners、reviewers、editors、followers、votes、tags、relatedEntities、parent、children、childrenCount、domains、dataProducts、attachments、version |

**操作 → 接口**（UI `knowledgeCenterAPI.ts`；K = `KnowledgePageResource.java`）

| 操作 | UI | 后端 |
| --- | --- | --- |
| 列表 | getListKnowledgePages :47（`KnowledgePageListComponent.tsx:157`） | GET /pages · listKnowledgePages · K:114（参数 entityType、pageType、entityId、tagFQN、sortBy、offset 等） |
| 搜索 | searchQuery（索引 `page`） | GET /v1/search/query |
| 层级树 | getPageHierarchyFromES :205 | GET /pages/search/hierarchy · listPageHierarchySearch · K:368 |
| 拖拽改父级、编辑正文（草稿自动保存）、标签、关联实体、域、负责人 | patchKnowledgePage :111 | PATCH /pages/{id} · patchKnowledgePage · K:631 |
| 新建文章 / 快捷链接 | postKnowledgePage :93（名称自动生成为 `Article_<随机>`/`QuickLink_<随机>`，`ContextCenterPureUtils.ts:107-135`） | POST /pages · createKnowledgePage · K:584 |
| 详情 | getKnowledgePageByFqn :58 | GET /pages/name/{fqn} · K:480 |
| 投票 / 关注 | updateKnowledgePageVote :124；followKnowledgePage :136；unFollowKnowledgePage :154 | PUT /{id}/vote · K:690；PUT /{id}/followers · K:661；DELETE /{id}/followers/{userId} · K:717 |
| 版本 | getKnowledgePageVersionsList :177；getKnowledgePageVersionData :184 | GET /{id}/versions · K:529；/{id}/versions/{v} · K:553 |
| 删除文章 | deleteKnowledgePage(id, recursive=true, hardDelete=false)，**软删** | DELETE /pages/{id} · deleteKnowledgePage · K:829 |
| 删除快捷链接 | deleteKnowledgePage(id, false, true)，**硬删**（`KnowledgeCard.tsx:370`） | 同上 |
| 恢复 | **UI 无**：restoreKnowledgePage :82 有定义但没有引用 | PUT /pages/restore · K:807 |

【2.1.1 核对】接口路径未变，行号为 2.0.3 的（2.1.1：list K:124、create :604、patch :652、restore :872、delete :894，operationId 行）；新增 `POST /pages/{id}/extract`
（抽取或重试文章的记忆，仅 owner 或管理员，`svc/resources/context/MemoryExtractionAccess.java`）。restoreKnowledgePage 仍无组件引用。`svc/resources/knowledge/KnowledgePageResource.java` @2.1.1。

**状态**：列表为空时显示 `label.write-it-once-let-ai-answer-it-forever`；详情头部显示“已保存/未保存”草稿状态（`ArticleDetailHeader.component.tsx:285,301`）；UI 不展示 processingStatus。
**权限**：列表页 getResourcePermission(KNOWLEDGE_PAGE)，Create 控制新建；详情页按实体权限：EditAll 才能编辑域，EditAll 或 EditOwners 才能编辑负责人，Delete 控制删除
（`ArticleDetailHeader...:363,414,554`）；e2e 权限矩阵见 `pw/ContextCenterPermission.spec.ts:529-1123`。**依赖**：无外部组件；page 在向量检索实体列表中
（`svc/search/vector/utils/AvailableEntityTypes.java:35`）。

### 4.3 文件（Documents，含文件夹）

**路由**：`/context-center/documents` → `ContextCenterDocumentsPage.tsx`（`ContextCenterRouter.tsx:97-103`），URL 参数 `?folder=`、`?document=`；左栏是文件夹树（`DocumentFolderView.component.tsx`），
中间是文件表（`DocumentsView.component.tsx`），右侧是预览面板（`DocumentPreviewPanel.component.tsx`）。

**字段**

| schema | 字段 / 枚举 |
| --- | --- |
| `spec/entity/data/contextFile.json` | fileType：PDF/Spreadsheet/Presentation/Image/Document/CSV/Text/Archive/Other（:15）；processingStatus：Uploaded/Analyzing/ExtractingContext/Processed/Failed/Unsupported（:32）；sourceType：Upload/DriveSync/Confluence/Notion（:47）；extractionStats{chunksTotal, chunksProcessed, pillsCreated, lastExtractedAt, sourceHash}；fileSize、contentType、fileExtension、assetId、headContentId、processingError、extractedText、pageCount、memoryCount、sourceId/sourceUrl、folder、owners、tags、domains、followers、votes、deleted、version |
| `spec/entity/data/contextFileContent.json`（内容版本） | contextFile、assetId、size、checksum、sourceVersion、ingestedAt、isCurrent、processingStatus、extractedText |
| `spec/entity/data/folder.json` | name、displayName、description、icon、color、parent、children、childrenCount、owners、tags、deleted；创建体 `spec/api/data/createFolder.json`（parent 为 FQN） |
| `spec/api/data/moveContextFileRequest.json` | folder（为空表示移到根目录） |

**操作 → 接口**（UI `assetAPI.ts`；F = `ContextFileResource.java`，Fo = `FolderResource.java`）

| 操作 | UI | 后端 |
| --- | --- | --- |
| 列表（分页、按文件夹） | listContextFiles :114 | GET /drive/files · listDriveFiles · F:153（参数 limit、before、after、include、orderBy、folderId、updatedBy） |
| 搜索 | searchQuery（索引 contextFile，按 folder.id 过滤） | GET /v1/search/query |
| 上传（多文件、失败可重试；前端限制 5 MB，`ui/src/constants/ContextCenter.constants.ts:20`） | uploadDriveFile :167（multipart：file、folder=FQN） | POST /drive/files/upload · uploadDriveFile · F:267；同时创建 contextFile、asset、content，状态置为 Uploaded（:323），并提交抽取（:365） |
| 预览 | getContextFileById :130 | GET /drive/files/{id} · getDriveFile · F:209 |
| 下载 / 批量下载 zip | downloadDriveFile :262；downloadDriveFiles :275 | GET /{id}/download · F:408；POST /bulk/download · F:543 |
| 移动 / 移到根 / 批量移动 | moveFileToFolder :139；moveFileToRoot :163；bulkMoveFilesToFolder :148 | PUT /{id}/move · moveDriveFile · F:682（EDIT_ALL）；PUT /bulk/move · F:505 |
| 删除 / 批量删除（进入归档） | deleteDriveFile(id,false) :217；bulkDeleteDriveFiles :226 | DELETE /{id} · F:648（软删）；POST /bulk/delete · F:477 |
| 新建 / 删除文件夹 | createFolder :81；deleteFolder(id,false) :103 | POST /drive/folders · Fo:165；DELETE /folders/{id} · Fo:197（软删、递归） |
| 版本 | **无**：两个 Resource 都没有 `/versions` 端点，UI 也没有入口；内容版本只以 contextFileContent/headContentId 形式存储 | — |
| 重命名、修改属性 | UI 未调用 | PATCH /drive/files/{id} · F:255；PATCH /folders/{id} · Fo:185 |

【2.1.1 核对】接口路径未变，行号为 2.0.3 的（2.1.1：list F:172、get :308、PATCH :363、upload :392、download :540、bulk delete :612、bulk move :640、bulk download :680、
delete :783、restore :809、move :822，`svc/resources/drive/ContextFileResource.java` @2.1.1）。新增：`GET /drive/files/name/{fqn}`（:323）；`POST /drive/files/{id}/extract`
（抽取或重试文件记忆，仅 owner、所属团队成员或管理员，抽取不可用时 409，:855-893）。UI 新增 extractFileMemories、updateContextFile（`ui/src/rest/assetAPI.ts:151-172` @2.1.1），
UI 现会调用 PATCH 修改文件。

**状态**：整页空状态 `label.your-files-ready-for-ai-retrieval`；文件夹为空 `label.folder-name-is-empty`；搜索无结果 `label.no-matching-results`；`?document=` 找不到 → `message.no-entity-available-with-name`。
**需配置**：对象存储未配置时，上传、下载、批量下载都返回 **503** “Object storage is not configured”（F:306-309,429-430,560-561）；文件超限返回 **413**（:397-404）。
UI 没有“需配置”状态，只弹通用的 `message.upload-failed`。**UI 不展示 processingStatus 和 extractionStats**；预览面板只显示名称、文件夹、大小、更新人、更新时间、复制链接，**不渲染文件内容**
（`DocumentPreviewPanel.component.tsx:60-139`）。

**权限**：UI 按 page 资源的 Create/Delete/EditAll 映射为上传、删除、编辑权限；后端按 contextFile/folder 授权，列表接口需要 VIEW 并按域过滤（F:201-205），批量操作逐个授权。

**依赖与未发布**：`conf/openmetadata.yaml:402-427` objectStorage：enabled（ASSET_UPLOADER_ENABLE，默认 false）；provider 可选 s3/azure/inmemory（MinIO 使用 s3 并配置 endpoint）；
maxFileSize 默认 5 MB。抽取由 `svc/drive/ContextFileExtractionService.java`（独立线程池）和 `ContextFileTextExtractor.java` 完成：PDF、表格、Office、CSV、文本用 Tika 抽纯文本；图片需要 tesseract，
否则状态为 Unsupported（:144-145）；Archive/Other 直接 Unsupported。2.0.3 中 **`ExtractingContext`、`pillsCreated`、记忆来源 FileExtraction 在服务端都没有写入代码** → 2.0.3 不做 LLM 知识片
或记忆生成；DriveSync/Confluence/Notion 来源也没有实现。contextFile **不在**向量检索实体列表中（`AvailableEntityTypes.java:25-50`）。
【2.1.1 核对】已变：2.1.1 在文本抽取之后增加 LLM 知识片抽取（`ExtractingContext`），写 `pillsCreated`，生成来源为 FileExtraction 的记忆；相同校验和的新文件复用已有记忆；
需 `llmConfiguration` 开启记忆抽取，否则不可用（`svc/context/center/ContextFileProcessingService.java:47,121,227`、`FileContextProcessingEngine.java:16-19`、
`svc/context/center/AiProvider.java:55-65`、`conf/openmetadata.yaml:672-681` @2.1.1）。DriveSync / Confluence / Notion 仍无实现。contextFile 是否进入向量检索列表【未核实】。

### 4.4 记忆

**路由**：`/context-center/memories` → `ContextCenterMemoriesPage.tsx`；列表组件 `components/ContextCenter/MemoriesView/MemoriesView.component.tsx`；新建、查看、编辑共用
`CreateMemoryModal.component.tsx`。

**字段** `spec/entity/context/contextMemory.json`（创建体 `spec/api/context/createContextMemory.json`，必填 name、question、answer）

| 字段 | 枚举 / 说明 |
| --- | --- |
| memoryType | Preference / UseCase / Note / Runbook / Faq（:15）；UI 列出全部 5 个选项 |
| memoryScope | UserGlobal / EntityScoped（:29） |
| status（2.0.3，历史） | Draft / Active / Archived（:40）；后端状态机 Draft→Active/Archived、Active→Archived、Archived→Active（`svc/jdbi3/ContextMemoryRepository.java:371-385`）；**UI 不使用**。【2.1.1 核对】已变：字段改为 `entityStatus`，见下行 |
| entityStatus（2.1.1） | `spec/entity/context/contextMemoryStatus.json`：Draft / Approved / Archived / Superseded / Invalidated / Unprocessed / Deprecated / Rejected；创建时不填，开源版初始为 Approved，只有 Approved 的记忆用于后续生成与 Agent 回答；Superseded、Deprecated 必须带 `supersededBy`（`spec/entity/context/contextMemory.json:297-330` @2.1.1）。状态转换表见 `svc/jdbi3/ContextMemoryRepository.java:122-` @2.1.1（`LIFECYCLE`）。升级迁移把旧 `status` 改写到 `entityStatus`（031 research R7）。**UI 已使用**：列表与详情显示状态，管理员可批准 / 驳回、批量批准待审记忆、处理冲突评审（`MemoriesView.component.tsx:407-441`、`CreateMemoryModal.component.tsx:697-707,760-773,1440`、`ContextCenterMemoriesPage.tsx:57-58,383,1209,1275` @2.1.1） |
| sourceType | Manual / ChatPromotion / RememberRequest / FileExtraction / PageExtraction（:52） |
| shareConfig.visibility | Private / Entity / Shared（:66）；sharedWith[{principal, role: Viewer/Editor}]；UI 三选一，默认 Shared |
| machineRepresentation.status | Pending / Ready / Stale / Failed（:124） |
| memoryStats.status | Queued / Processing / Processed / Failed（:168） |
| 其他 | title、summary、question、answer、pinned、primaryEntity、relatedEntities、sourceConversation、sourceFile、sourceEntity、parentMemory、usageCount、lastUsedAt、owners、tags、domains、deleted；**没有审批字段，也没有有效期字段** |

**操作 → 接口**（UI `contextMemoryAPI.ts`；Me = `ContextMemoryResource.java`）

| 操作 | UI | 后端 |
| --- | --- | --- |
| 列表、搜索、筛选、排序、分页（q、assets、author、pinned、sortBy，每页 10） | getListContextMemories :33 | GET /memories · Me:112；带 q 等参数时走搜索索引（:174,216-245），与 before/after 游标分页互斥（:268-273） |
| 计数（全部 / 我创建的） | 同上，limit=0 只取 total | 同上 |
| 新建（question 和 answer 都填正文，name 由标题生成 slug） | createContextMemory :44 | POST /memories · Me:493 |
| 查看 | getContextMemoryById :79 | GET /memories/{id} · Me:367（按可见性校验，:402） |
| 编辑 | updateContextMemory :50（JSON Patch） | PATCH /{id} · Me:539 |
| 置顶 / 取消置顶 | pinContextMemory :65；unpinContextMemory :71 | PUT /{id}/pin · Me:567；DELETE /{id}/pin · Me:591（EDIT_ALL） |
| 删除 | deleteContextMemory :61 | DELETE /{id} · Me:631；hardDelete 默认 false，**实为软删**，但 UI 文案称永久删除（MemoriesPage :957 `message.delete-entity-permanently`） |
| 恢复 / 版本 | UI 无 | PUT /memories/restore · Me:684；GET /{id}/versions · Me:444 |

【2.1.1 核对】（出处 @2.1.1，Me = `svc/resources/context/ContextMemoryResource.java`）
- 字段与枚举：memoryType 新增 `Learning`（:15）；sourceType 新增 `ConversationExtraction`（:41）；shareConfig.visibility 新增 `Public`（:56）；新增 `statusReason`、
  `lastReviewedAt`、`lastContentUpdatedAt`（只读）、`supersededBy`、`disputes`（冲突记录，只在 Draft 上）、`outcomes`（应用次数与正负反馈计数，只读）、`impersonatedBy`
  （`spec/entity/context/contextMemory.json`）；新增 schema `memoryDerivation.json`（Agent 从记忆派生的实体及证据：agent、confidence、reasons、derivedAt）。
  memoryScope、machineRepresentation、memoryStats 的枚举未变。仍没有有效期字段。
- 接口路径：上表接口都在，行号为 2.0.3 的（2.1.1：list Me:171、get :648、versions :725、create :799、patch :869、pin :899、unpin :923、delete :1148、restore :1203）；
  删除仍默认 `hardDelete=false`（:1159-1165）。新增 `GET /name/{fqn}`（:687）、`GET /derivations`（:564）、`PUT /{id}/outcomes`（:947）、`GET /extractionAvailability`
  （:988，任何已登录用户）、`GET|PUT /extractedApproval`（预览与批量批准抽取出的记忆，:1009,1055）、`DELETE /name/{fqn}`（:1176）。UI 新增对应 rest 函数
  （`ui/src/rest/contextMemoryAPI.ts:110-173`）。
- 可见性规则已变：管理员与 owner 全部可见；`Entity` 与新增的 `Public` 只对**能查看锚定资产（primaryEntity）的用户**可见，没有锚定资产时全员可见；`Shared` 只对 sharedWith
  可见；其余只对 owner 可见（`svc/resources/context/ContextMemoryVisibility.java:144-173`）。2.0.3 中 Entity 对所有人可见（历史）。另新增写权限、证据、文档访问等访问规则类
  （`ContextMemoryWriteAccess.java`、`ContextMemoryEvidenceAccess.java`、`ContextMemoryDocumentAccess.java`、`ContextMemoryAnchorAccess.java`），细则【未核实】。

**状态**：空状态 `label.teach-the-ai-once-it-remembers-for-everyone`；不可编辑时提示 `label.cant-edit-this-memory`；来源显示 `label.extracted-from`；失败时只弹 toast。
**权限**：UI getResourcePermission(CONTEXT_MEMORY)；只有 owner 或管理员能编辑。后端还有一层可见性规则（`svc/resources/context/ContextMemoryVisibility.java:58-76`）：
管理员全部可见；owner 可见自己的；Entity 对所有人可见；Shared 只对 sharedWith 中的人可见；Private 或无 shareConfig 只对 owner 可见。列表结果会再按这些规则过滤（Me:209）。
**依赖**：搜索引擎；contextMemory 在向量检索实体列表中，但 UI 不调用 `/v1/search/vector`。machineRepresentation、memoryStats 以及非 Manual 来源在服务端没有生成逻辑
【推断：由外部写入或尚未实现】。
【2.1.1 核对】部分已变：FileExtraction、PageExtraction 来源由 2.1.1 的 LLM 抽取生成（§4.3 核对）；ChatPromotion、RememberRequest、ConversationExtraction 的写入方【未核实】；
memoryStats 仍无写入代码，machineRepresentation 的生成【未核实】（§1 第 6 条核对）。

### 4.5 归档

**路由**：`/context-center/archive` → `ContextCenterArchivePage.tsx`（`ContextCenterRouter.tsx:112-115`）；列表组件 `components/ContextCenter/ArchiveView/ArchiveView.component.tsx`。

**结构**：行项为 {id, name, type, updatedBy, updatedAt, fileExtension}。类型定义允许 article 和 document，但页面只把 contextFile 映射为 document（ArchivePage :104-121）。“归档人”取 updatedBy
（`ArchiveView.component.tsx:88`，后端注释也说明了这一约定，F:181-182）。只有“全部”和“我创建的”两个页签；每页 15 条，滚动加载。

| 操作 | UI | 后端 |
| --- | --- | --- |
| 列出已删除文件 | listArchivedContextFiles `assetAPI.ts:242-250`（`include=deleted`，DESC） | GET /drive/files?include=deleted · listDriveFiles · F:153 |
| 恢复 | restoreDriveFile `assetAPI.ts:253` | PUT /drive/files/restore · F:669（EDIT_ALL） |
| 永久删除（需确认） | deleteDriveFile(id, true) | DELETE /drive/files/{id}?hardDelete=true · F:648-664（未软删的先软删，再异步硬删） |

**状态**：加载时显示骨架行；空状态 `label.no-archived-item-plural-yet`、`message.archived-items-appear-here`；失败时弹 toast。e2e 覆盖了“删除→归档→恢复→再删除→永久删除”的完整流程
（`pw/ContextCenterArchive.spec.ts:67-260`）；删除文件夹后，其中的文件不出现在归档中（:328-360）。**权限**：UI 用 page 资源的 Delete（永久删除）和 EditAll（恢复）判断；后端按 contextFile 授权。

【2.1.1 核对】未变：归档页仍只列出已删除文件（行项类型固定为 document），恢复与永久删除的调用不变（`ContextCenterArchivePage.tsx:34-37,122-134,185,218`；
`ui/src/rest/assetAPI.ts:256,281,292` @2.1.1）。文章、记忆仍不进入归档页；记忆的 `Archived` 现为 entityStatus 的一个值（§4.4 核对），同样不参与归档页。

### 4.6 两个推断的核实结论

| 推断 | 结论 | 证据 |
| --- | --- | --- |
| (a) 概览有无专门接口 | **没有**（源码核实）。前端并发调用 5 个列表接口：pages、drive/files、drive/folders，以及 memories 两次（分别按 updatedAt 和 usageCount 排序），用各自的 `paging.total` 作为计数；“最近浏览”保存在本地 localStorage；概览页本身不调用搜索接口 | `ContextCenterDashboardPage.tsx:181-282`；三个 Resource 都没有 dashboard、overview 或 stats 端点 |
| (b) 归档是否只是“列出已删除 + 恢复” | **是**（源码核实），另加“永久删除”（hardDelete=true）。没有专门的 archive 端点或 archived 字段，依靠通用的 `deleted` 标志；**2.0.3 只覆盖文件**。记忆的 `status=Archived` 和文章 `entityStatus=Archived` 都不参与归档页；文章、记忆、文件夹软删后，UI 没有恢复入口（后端 `/restore` 都存在：K:807、Me:684、Fo:221） | `assetAPI.ts:242-253`；ArchivePage :104/:167/:200；F:181-182,648-672 |

### 4.7 CONTEXT_CENTER_INTEGRATIONS 与 CONTEXT_CENTER_FILTER

| 常量 | 是什么 | 为何不在菜单中 |
| --- | --- | --- |
| `CONTEXT_CENTER_INTEGRATIONS` `/context-center/integrations` | **只有常量**：ContextCenterRouter（:73-116）中没有对应的 Route，常量只出现在侧栏高亮映射里（`LeftSidebar.constants.ts:63`），UI 中没有任何页面组件。【2.1.1 核对】未变，仍只有常量（`constants.ts:178`、`LeftSidebar.constants.ts:67` @2.1.1） | 尚未实现；2.0.3 中访问时实际渲染什么【未核实】。【2.1.1 核对】2.1.1 的 ContextCenterRouter 新增兜底路由，访问该地址会跳转 NOT_FOUND（`ContextCenterRouter.tsx:148` @2.1.1）。【推断】为外部知识源同步预留，对应 contextFile.sourceType 中的 DriveSync/Confluence/Notion（后端同样没有实现） |
| `CONTEXT_CENTER_FILTER` `/context-center/filter` | 有路由，渲染 `ui/src/pages/KnowledgeCenterFilterPage/KnowledgeCenterFilterPage.tsx`：按 `?entityId&entityType` 列出与某个数据资产关联的文章（GET /pages?entityId&entityType），面包屑为“上下文中心 / 相关文章” | 它是资产详情右侧“知识页”部件中“查看全部”链接的目标页（`ui/src/components/KnowledgeCenter/KnowledgePages/KnowledgePages.tsx:75`），离开 entityId 参数没有意义 |

## 5. 汇总

### 5.1 页面总表

| 页面 | 后端接口组 | 关键依赖 | 复刻难度 | 理由 |
| --- | --- | --- | --- | --- |
| 术语库 / 术语详情 | `/v1/glossaries`、`/v1/glossaryTerms`、`/v1/tasks`、关系类型设置、`importRdf`、CSV 异步导入导出 | 治理工作流（审批）、搜索 | **高** | 树表懒加载、拖拽改父级、行内审批、多标签页详情、CSV 预检加导入、本体导入、相关术语带关系类型、细粒度权限 |
| 本体浏览器 | `/v1/glossaries`、`/v1/glossaryTerms`、`/v1/metrics`、`/v1/search/query`；可选 `/v1/rdf/glossary/*` | 图渲染库（需自选许可合规的库）；RDF 可选，且仅管理员可用 | **高** | 数据接口简单，但要在前端聚合构图，实现多视图、过滤、分页加载和导出；RDF 只有管理员能用 |
| 分类 / 标签详情 | `/v1/classifications`、`/v1/tags` | 搜索（标签资产）、数据质量（可观测性标签页） | 中 | 标准的“列表 + 详情 + 抽屉表单”；注意删除是硬删，system 分类有限制 |
| 指标 | `/v1/metrics`、`/v1/search/query` | 搜索索引 | 中 | 列表走搜索；表单枚举多；详情含表达式和血缘 |
| 列批量操作 | `/v1/columns/grid`、`/bulk-update-async` | ES/OpenSearch 聚合、**WebSocket** 推送结果 | 中 | 大网格、跨资产编辑；BFF 需要转发 WebSocket 或改为轮询【推断】；只支持表和仪表板数据模型的列；/grid 没有授权 |
| 工作流 | `/v1/governance/workflowDefinitions`、`/workflowInstances`、`/workflowInstanceStates` | Flowable（内嵌）、WorkflowSettings | 只读加有限编辑为中；完整构建器为高 | 开源 UI 本身只开放有限能力；完整的节点和连线编辑需自研画布，并按 schema 校验 |
| 上下文中心·概览 | pages、drive/files、drive/folders、memories 的列表接口 | 无 | 低 | 纯聚合；“最近浏览”需要织境自己决定存储位置 |
| 文章 | `/v1/contextCenter/pages` | 搜索（层级树） | 中 | 富文本编辑、草稿自动保存、层级拖拽、版本对比 |
| 文件 | `/v1/contextCenter/drive/files`、`/drive/folders` | **对象存储（S3/Azure/MinIO）**、Tika | 中 | multipart 上传要经 BFF 中转、需要 zip 下载、需配置状态要自己做；没有内容预览和版本 |
| 记忆 | `/v1/contextCenter/memories` | 搜索 | 低–中 | 列表加弹窗；注意可见性规则，删除实为软删 |
| 归档 | `/drive/files?include=deleted`、`/restore`、`hardDelete` | 无 | 低 | 只覆盖文件；扩展到文章和记忆需另做产品决定（底座接口具备） |

【2.1.1 核对】上表需按 2.1.1 调整的行：**指标**增加层级、指标组、资产关联与审批工作流，新建改为抽屉加 Intake Form（§3.4 核对），难度仍为中但范围变大；**记忆**增加 8 值状态、
审批与冲突评审、可见性规则变化（§4.4 核对），难度由“低–中”上调为“中”【推断】；**文件**增加记忆抽取（依赖 LLM 配置）与共享设置（§4.3 核对）；**本体浏览器**三种范围都走数据库，
不再需要 RDF 回退逻辑（§3.2 核对）；**工作流** trigger / redeploy 已有授权（§3.6 核对）；上下文中心新增 **AI Context** 页（§1 第 1 条），是否纳入复刻范围需负责人决定。
其余行未变。

### 5.2 许可与安全注意

| 事项 | 说明 |
| --- | --- |
| 许可 | 只复用 REST 契约（`openmetadata-service`，Apache 2.0）和 JSON Schema（`openmetadata-spec`，Apache 2.0）；`openmetadata-ui` 按 CCL 处理，**不复制代码、样式、i18n 文案和图标**。本文列出的 i18n 键只用于定位状态，不作为织境的文案来源。图渲染（OM 使用 G6）等第三方库须按宪法 III 另行选型并登记 |
| 仅管理员的接口 | `/v1/rdf/*`（`RdfResource` 的 14 个端点和 reindex/failures）；关系类型写操作（`SystemResource.java:332,355,389`）；工作流页面在 UI 层仅管理员可进（后端按策略授权）；`IntakeFormResource` 有 4 处 authorizeAdmin（:263,285,319,337，不在本次页面范围内） |
| 没有授权调用的接口（任何已登录用户都能调） | `POST /v1/rdf/sql/query`、`/translate`；`POST /v1/governance/workflowDefinitions/name/{fqn}/trigger`、`POST /{id}/redeploy`；`GET /v1/columns/grid`、`/search`。BFF **不应**把这些接口直接透传给浏览器，必须在织境服务层按 ADR-0007 自行鉴权【建议】 |
| BFF 身份 | 本仓库 BFF 现有两种 OM 调用方式：经 Keycloak 令牌交换以用户身份调用（`OmClient`），以及使用静态 `om_token` 调用（`OntologyClient`）（`services/bff/src/contexture_bff/main.py:84-93`）。如果复刻页面用静态令牌（通常是机器人或管理员），OM 的实体级授权和记忆可见性规则（`ContextMemoryVisibility`）都会按该令牌的身份计算，**用户看到的数据会超出其本人权限**；用户身份令牌下，非管理员调用 RDF 接口会得到 403【推断】 |
| 记忆可见性 | 可见性在后端执行，只有以真实用户身份调用才有意义 |
| UI 权限与后端不一致 | OM UI 用 page 权限控制文件按钮，后端按 contextFile/folder 授权；复刻时应直接按后端资源类型取权限（`/v1/permissions/{resource}/{id}`，路径【未核实】） |
| 多租户 | 关系类型、工作流定义、分类是全局的（见上一份调研 §1）；RDF 不按 Domain 过滤 |
| 平台通用（AGENTS.md） | 本文列出的都是 OM 通用能力，没有针对具体数据的规则；宪法文件中没有找到编号为 VIII 的条款，“平台通用”要求以 AGENTS.md 的表述为准 |

【2.1.1 核对】（出处 @2.1.1）
- 仅管理员的接口：`/v1/rdf/*` 不再全部仅管理员，清单见 §3.2 核对；关系类型改为实体后按策略授权（§3.1 核对），旧设置接口的写操作仍为 authorizeAdmin；
  新增 Persona AI 上下文写接口为 authorizeAdmin（`svc/resources/teams/PersonaResource.java:341-508`）；`IntakeFormResource` 只增加 6 行，未复核。
- 没有授权调用的接口：`POST /v1/rdf/sql/query`、`/translate` 已改为 authorizeAdmin（`RdfSqlResource.java:87,128`）；workflowDefinitions 的 trigger、redeploy 已改为 EDIT_ALL
  （`WorkflowDefinitionResource.java:243-246,636-639`）；`GET /v1/columns/grid`、`/search` 在 2.1.1 中是否仍无授权【未核实】（列批量不在复刻范围）。
  新增的 `GET /v1/rdf/ontology`、`GET /v1/contextCenter/memories/extractionAvailability` 只要求登录，返回的是规范本体文档与可用性状态。
- 权限接口路径已核实：`GET /v1/permissions`、`/{resource}`、`/{resource}/{id}`、`/{resource}/name/{name}`、`/view/{entityType}`、`/policies`；debug 接口中
  `/debug/user/{username}`、`/debug/evaluate` 为 authorizeAdmin（`svc/resources/permissions/PermissionsResource.java:53,70-159,203-228,259-362`；该文件 2.0.3→2.1.1 无改动）。
  UI 对应 `ui/src/rest/permissionAPI.ts:22-59`。
- UI 权限与后端不一致：仍存在（§4.0 核对）。

### 5.3 未能核实的问题

1. 新建术语在有评审人和无评审人时，entityStatus 的初值与流转（后端 GlossaryTermRepository 和 GlossaryApprovalWorkflow 未细读）。
2. 通用导入页（EntityImportRouter / importEntityInCSVFormat）为分类和指标拼出的具体路径和 HTTP 方法。
3. 指标列表页无查看权限时渲染什么；指标详情页的删除使用 `DELETE /{id}` 还是 `/async/{id}`。
4. `/v1/columns/grid`、`/search` 是否在搜索层按 RBAC 过滤；列批量的两个入口权限不一致是否为有意设计。
5. Flowable 的表建在 OM 主库还是独立 schema；WorkflowSettings 在设置页中的入口。
6. 非管理员访问本体浏览器时，`/rdf/status` 返回 403 是否会触发全局错误拦截提示。
7. UI 权限接口 getResourcePermission / getEntityPermissionByFqn 对应的后端路径。
8. UI 用 page 权限控制文件、后端按 contextFile/folder 授权，两者不一致的实际表现（未运行）。
9. 访问 `/context-center/integrations` 时的实际渲染结果（空白或 404）。
10. 记忆的 usageCount、machineRepresentation、memoryStats 和非 Manual 来源由谁写入（开源服务端没有写入点，可能来自 Collate 闭源部分或外部 AI 服务）。
11. 删除文件夹后其中文件不进入归档的过滤逻辑（Repository 层未读）。
12. 标签详情 data_observability 标签页依赖的数据质量接口。
13. 本体浏览器侧滑面板是否允许编辑实体。

【2.1.1 核对】第 7 项已按源码核实（权限接口路径见 §5.2 核对，非管理员表现仍待技术验证）；第 9 项在 2.1.1 中为跳转 NOT_FOUND（§4.7 核对）；
第 6 项在 2.1.1 中不再成立（`/rdf/status` 对非管理员不再 403，§3.2 核对）；第 10 项部分解答（文件、文章来源的记忆由 LLM 抽取写入，§4.3、§4.4 核对）。其余项未在本次核对范围内。

### 5.4 负责人决定（2026-12-15）

| 事项 | 决定 | 后续 |
| --- | --- | --- |
| 复刻范围 | 治理（术语库、本体浏览器、分类、指标、工作流）、上下文中心（概览、文章、文件、记忆、归档）一并复刻；**不含列批量操作（Beta）** | 本体页面最终承载工业语义（ADR-0008），可先只复刻 OM 的一部分，见 [本体六要素存储与演进调研](本体六要素存储与演进调研.md) 第 9.5、10 节 |
| 工作流 | **做完整的流程编辑器**（新建、删除、修改流程图），不只做 OM 开源界面开放的部分 | 后端 CRUD 与校验接口完整（第 3.6 节），但 OM 开源界面关闭了新建、删除与改图结构（`WorkflowClassBase.ts:26-37`），这些接口未经 OM 自身界面使用；原型前先用接口实测新建、修改、校验、触发一个自定义流程 |
| 尚未决定 | 文件功能的对象存储选型；BFF 访问 OM 的身份（建议复刻页面一律按当前用户身份访问，见第 5.2 节）；特性编号与拆分 | 进入原型与 spec 前确定 |

## 6. 执行建议（2026-12-15 讨论记录）

本节记录调研完成后与负责人讨论的复刻执行方式。除标明“负责人决定”的内容外，均为建议，进入原型与 spec 前仍需负责人确认。

### 6.1 前置条件：先升级 OM（负责人决定）

织境锁定 OM 2.0.3（`deploy/components/openmetadata/component.yaml`），补丁登记为空，此时升级成本最低。上游当时有两条线：
2.0.11（2026-12-11，2.0 线修复版）与 2.1.1（2026-11-24，GitHub latest；2.1.0 发布于 2026-11-20）。
对比 tag `2.0.3-release` 与两个目标版本在复刻范围内的源码差异（`git diff --shortstat`，只读）：

| 范围 | 2.0.3 → 2.0.11 | 2.0.3 → 2.1.1 |
| --- | --- | --- |
| 后端 glossary 资源 | 1 个文件，+72/−8 | 3 个文件，+639/−113 |
| 后端 tags 资源 | 2 个文件，+30/−1 | 3 个文件，+199/−25 |
| 后端 metrics 资源 | 无变化 | 4 个文件，+1396/−16 |
| 后端 governance 资源 | 2 个文件，+164/−16 | 5 个文件，+421/−26 |
| 后端 context 资源 | 1 个文件，+22/−26 | 8 个文件，+1744/−112 |
| 后端 rdf 资源 | 无变化 | 6 个文件，+1556/−455 |
| Schema `governance/` | 2 个文件，+2/−2 | 42 个文件，+803/−95 |
| Schema `entity/context/` | 无变化 | 新增 `contextMemoryStatus.json`、`memoryDerivation.json`；`contextMemory.json` 改动 139 行 |
| Schema `glossaryTerm.json` | 无变化 | 改用 JSON Schema 2020-12；外部概念映射拆为 `type/conceptMapping.json` |
| UI 菜单 `LeftSidebar.constants.ts` | 无变化 | 上下文中心新增 “AI Context”（`ROUTES.CONTEXT_CENTER_AI_CONTEXT`） |
| UI `WorkflowClassBase.ts` | 无变化 | 新增工作流页扩展点（分组标签、卡片页脚、外部编辑器链接）；**开源 UI 仍关闭新建、删除与改图结构** |

【2.1.1 核对】“2.0.3 → 2.1.1”一列的后端 7 行与 `governance/` schema 行已用 `git diff --shortstat` 复核，数字一致。表中没有列出但与复刻相关的新增：
`svc/resources/ontology/`（22 个文件，原生本体、变更集、发布、关系类型实体 `/v1/relationshipTypes` 等，见《本体六要素存储与演进调研》4.8 节）、
`svc/resources/metrics/MetricGroupResource.java`、Persona AI 上下文接口（§1 第 1 条）。

结论：2.1 的变化集中在要复刻的上下文中心、治理工作流、指标与术语结构上，按 2.0.3 复刻会返工。

- **负责人决定**：升级到 **2.1.1**，作为独立特性按 Spec Kit 流程开分支实施。
- 升级影响面（进入该特性的 spec）：自建镜像构建、数据库迁移与数据保留、Airflow managed-apis 版本对齐、OpenSearch 版本锁定，
  以及已验收的 005（采集）、006（搜索与摘要）与 007（OM MCP）的回归。
- 升级完成后，按 2.1.1 源码核对本文与[本体六要素存储与演进调研](本体六要素存储与演进调研.md)中受影响的结论（菜单、记忆、工作流、术语结构、RDF），
  修订后再做原型与 spec。**已完成**：本文第 1–5 节已于 2026-12-15 按 tag `2.1.1-release`（commit `69b4f421`）核对，结论以“【2.1.1 核对】”标在原文对应位置
  （特性 031，任务 T040）。对第 6 节建议有影响的变化：记忆增加状态与审批（上下文中心范围变大）、指标增加层级与审批、上下文中心新增 AI Context 页、
  RDF 与工作流若干接口补了授权；第 6.3 节的拆分与顺序是否调整由负责人决定。

### 6.2 与 Phase 1 现有特性的重叠（待负责人决定）

| 复刻部分 | 已有特性 | 建议 |
| --- | --- | --- |
| 术语库、本体浏览器 | 016 工业本体建模 | 复刻页面作为 016 的界面基础，016 在其上增加工业语义 |
| 指标 | 015 指标语义模型与审批流 | 同上，015 在复刻的指标页上增加口径与审批 |
| 工作流 | 008 审批中心、015 审批流 | 008 处理待办，工作流编辑器负责定义流程，两者分开但需衔接 |
| 文章、文件 | 023 企业文档知识 | 023 改为在上下文中心之上做审批与追溯 |

确定后修订 `docs/Phase1-特性列表与开发计划.md`；新特性从 031 起编号，或并入上述特性。

### 6.3 建议拆分与顺序

| 顺序 | 特性 | 内容 | 难度 | 理由 |
| --- | --- | --- | --- | --- |
| 1 | 治理基础：分类与标签（可含指标） | 列表、详情、表单，加 BFF 用户身份与权限公共层 | 中 | 风险最低；定下公共做法（OM 接口契约子集、权限、硬删除确认、空状态与错误状态） |
| 2 | 上下文中心 | 概览、文章、记忆、归档，文件最后 | 低–中 | 不依赖治理部分；对象存储未定时先交付文件以外的页面 |
| 3 | 术语库 | 树表、详情、审批、相关术语、CSV 导入导出 | 高 | 本体页面与 016 的前置 |
| 4 | 本体浏览器 | 图视图、过滤、导出 | 高 | 依赖术语库；图渲染库需另行选型并登记许可（宪法 III） |
| 5 | 工作流编辑器 | 定义、实例、状态与完整流程图编辑 | 高 | 风险最大；接口实测通过后才进入原型 |

工期粗估每个特性 1.5–2.5 周，合计约 9–11 周（暂估，技术验证后复核）。

### 6.4 共同做法

- 每个特性先做可离线打开的 HTML 高保真原型，负责人确认后写 spec（AGENTS.md）；第 1 个特性之前，先做一份只含导航与信息架构的原型，
  定下“治理”“上下文中心”两个菜单的整体结构。
- 只复用 OM 的 REST 契约与 JSON Schema（Apache 2.0）；界面、文案、图标自写，不复制 CCL 许可的 UI 代码（第 5.2 节）。
- BFF 按页面需要逐个封装 OM 接口并先写契约测试，不做透传；OM 不做授权的接口（第 5.2 节）由织境服务层自行鉴权。
- 只复刻 OM 页面已有能力加负责人明确要求的能力（完整工作流编辑器）；“文章、记忆也能归档”等扩展另行决定。

### 6.5 待决事项与技术验证

| 事项 | 建议 | 时机 |
| --- | --- | --- |
| BFF 访问 OM 的身份 | 复刻页面一律按当前用户身份（令牌交换），在第 1 个特性中做成公共能力 | 第 1 个特性 spec 前 |
| 对象存储 | 考虑离线交付，倾向集群内的 S3 兼容存储，选型时核对许可 | 上下文中心“文件”页之前 |
| 特性编号与重叠处理 | 见第 6.2 节 | 修订 Phase 1 计划时 |
| 技术验证：工作流接口 | 用接口新建、修改、校验并触发一个自定义流程；不通过则重新评估“完整编辑器”范围 | OM 升级后，工作流原型前 |
| 技术验证：权限接口 | 按用户身份调 OM 权限接口，核实路径与非管理员时的表现（第 5.3 节第 7 项） | OM 升级后，第 1 个特性 spec 前 |

建议的整体顺序：**OM 升级到 2.1.1 → 按 2.1.1 核对调研 → 定待决事项、修订计划 → 技术验证 → 导航原型 → 第 1 个复刻特性**。

## 7. 来源

第 1–5 节全部基于 OpenMetadata tag `2.0.3-release`（HEAD `b76076b`）源码，只读；第 6.1 节的版本对比另用了 tag `2.0.11-release`、`2.1.1-release`。
2026-12-15 的“【2.1.1 核对】”依据 tag `2.1.1-release`（commit `69b4f4211cb35ae92d48a50c3f1d3da073520db7`），以 `git show` / `git diff 2.0.3-release 2.1.1-release` 只读比对，
另读了 `svc/resources/ontology/`、`svc/resources/teams/PersonaResource.java`、`svc/resources/permissions/PermissionsResource.java`、`svc/context/center/`、
`svc/resources/metrics/MetricGroupResource.java`、`svc/resources/rdf/LodResource.java`、`spec/entity/data/relationshipType.json`、`spec/entity/context/contextMemoryStatus.json`、
`memoryDerivation.json`、`spec/type/conceptMapping.json`、`spec/api/configuration/rdfConfiguration.json`、`ui/src/pages/ContextCenterPage/ContextCenterAIContextPage/`、
`ui/src/rest/PersonaAPI.ts`、`ui/src/rest/ontologyAPI.ts`、`ui/src/enums/permissions.enum.ts`。下列清单为 2.0.3 的阅读范围：

- 菜单与路由：`ui/src/constants/LeftSidebar.constants.ts`、`ui/src/constants/constants.ts`、`ui/src/components/AppRouter/`（AuthenticatedAppRouter、GlossaryRouter、GlossaryTermRouter、ClassificationRouter、ContextCenterRouter、SettingsRouter、EntityRouter、AdminProtectedRoute）
- 前端 rest：`ui/src/rest/` 下的 glossaryAPI、importExportAPI、tasksAPI、rdfAPI、settingConfigAPI、tagAPI、metricsAPI、columnAPI、workflowDefinitionsAPI、knowledgeCenterAPI、assetAPI、contextMemoryAPI、searchAPI、miscAPI
- 前端页面与组件：`ui/src/pages/`（Glossary、OntologyExplorerPage、TagsPage、TagPage、MetricsPage、ColumnBulkOperations、WorkflowDefinitions、ContextCenterPage、KnowledgeCenterFilterPage）；`ui/src/components/`（Glossary、OntologyExplorer、Classifications、Metric、WorkflowDefinitions、ContextCenter、KnowledgeCenter）；`ui/src/utils/`（WorkflowClassBase、TagClassBase、GlossaryTermUtils、MetricEntityUtils、ContextCenterPureUtils）
- 后端资源：`svc/resources/` 下的 glossary、tags、metrics、columns、governance、knowledge、drive、context、rdf、system、tasks；`svc/resources/EntityResource.java`；`svc/security/JwtFilter.java`；`svc/OpenMetadataApplication.java`；`svc/jdbi3/`（ClassificationRepository、TagRepository、ColumnRepository、ContextMemoryRepository、EntityRepository）；`svc/drive/`（ContextFileExtractionService、ContextFileTextExtractor）；`svc/search/vector/utils/AvailableEntityTypes.java`
- Schema：`spec/entity/data/`（glossary、glossaryTerm、metric、page、article、quickLink、contextFile、contextFileContent、folder）；`spec/entity/classification/`；`spec/entity/context/contextMemory.json`；`spec/governance/workflows/`；`spec/type/`（status、termRelation、recognizer）；`spec/api/data/`（createGlossary*、createPage、createFolder、bulkColumnUpdateRequest、moveContextFileRequest）；`spec/configuration/`（glossaryTermRelationSettings、workflowSettings）
- 配置与种子：`conf/openmetadata.yaml`（rdf :857-878、objectStorage :402-427、naturalLanguageSearch :606-648、authorizer :437）；`openmetadata-service/src/main/resources/json/data/governance/workflows/`；`openmetadata-service/pom.xml`
- e2e：`pw/Features/OntologyImportRdf.spec.ts`、`OntologyExplorerRdf.spec.ts`、`Workflows/WorkflowOssRestrictions.spec.ts`、`ColumnBulkOperations.spec.ts`、`MetricBulkImportExportEdit.spec.ts`、`ClassificationImportExport.spec.ts`；`pw/ContextCenterPermission.spec.ts`、`ContextCenterArchive.spec.ts`
- 许可：`openmetadata-ui/LICENSE`（CCL 1.0）、根目录 `LICENSE`（Apache 2.0）
- 织境侧：`AGENTS.md`、`.specify/memory/constitution.md` 第 III 条、`docs/adr/0003-前端架构与管理端策略.md` 第 4 节、`services/bff/src/contexture_bff/main.py`
