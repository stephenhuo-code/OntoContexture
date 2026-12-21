# 048 我的数据与关注 · 源码对照与原型评审

## 确认记录

**2026-12-18 · 产品负责人** 确认第一批五项取舍并授权编写规格。整体原型提交 `641f5d0`。主工作区 `specs/phase2-prototypes/batch-1/review.md` 记录结论，同目录首轮联合评审稿 `review.html` **未提交**，已核对 SHA-256 为 `293cc61ee75e48f4006a8d7b20d17e4af5053673536cb7a7ad8390f3017aca2b`。

确认 048 复用 006 可检索类型，按本人或本人所属团队拥有、本人关注分别与当前领域及可见范围取交集。按资产 ID 去重，列不另算表。局部搜索与类型只筛列表。仅表可关注和取消，047 团队资产只读。主协调已修正公共事件，联合稿新增项优先。已执行 specify，见 [规格](spec.md)。本次确认不代表功能验收。

## 2026-12-18 统一澄清 · 当前版本

[联合稿](../phase2-prototypes/batch-1/review.html#assets) SHA-256 为 `e7298ff621ff66e9264128308f99f754fca566cf9e76e9bbff43a0e60677e609`，[统一澄清记录](../phase2-prototypes/batch-1/review.md#2026-12-18-统一澄清) SHA-256 为 `ecfc1ad4219eed5afef5dfb5ce1ef2432b345ee13dd64b97fe1f2b91eb51a43d`。两份只读副本与主工作区逐字节一致。保留下方原始确认与整改历史。

产品负责人确认 Q6（048 原问题 Q048-01）采用 A。每次检索最多浏览去重后的前 10,000 条，超出时提示缩小检索范围。三项拥有统计按完整拥有范围计算，无法核实的项明确提示并允许重试。见 FR-005、006、012，故事 2 场景 1、4，浏览上限边界和 SC-001、002。其他分区的决定按统一记录引用。

依据为 [006 规格](../006-asset-search-summary/spec.md) 第 172 行、B/adapters/om_search.py:62,253–256,652–665 及 W/Pagination.tsx:3–18,51–55。006 将可翻页范围与结果总数分开。该证据不能证明 048 的全量去重统计可由底座直接返回。无论是否超限，当前页、已加载数量和窗口大小均不能代替未核实的统计。

**分项复验** 以当前联合稿为底稿，复用“超出上限”评审场景及提示。仅在 048 离线演示中生成隔离样本，见 windowSample、myData、myDataHeader。25 条一页及“末页”用于快速验证边界，不增加生产控件要求。

1. 以默认身份选全部领域、“超出上限”。两个标签各有 10,001 张符合条件的样本表，末页止于 sample_10000，下一页禁用。搜索 sample_10001 后能读摘要，超限提示消失。拥有总数和表数仍为 10,001。
2. 清空检索，选质量域，两个标签各有 10,000 条，无超限提示。切回全部领域恢复提示。
3. 在“我的数据”依次选“单项待核实”和“统计待核实”。前者保留表数和数据库数，后者三项均为占位符。两者均提示暂时无法核实，仍可浏览并重试。重试仅模拟恢复，完整聚合、排序、跨页去重和真实错误仍待集成验证。

## 2026-12-18 审核整改与版本（历史）

产品负责人同意[规格审核整改](../phase2-prototypes/batch-1/review.md#2026-12-18-规格审核整改)。主协调提供的[联合修订稿](../phase2-prototypes/batch-1/review.html#assets) SHA-256 为 `f73e788dcfe89bd5209cfa046b6ebb0f8e6b4a67eb28c04ffa4b625a0bd80bc4`，与说明一并原样同步，尚未提交。旧版指纹保留如上。原 048 分项稿 SHA-256 为 `eef5f0308523c36b8a24a4a9c591bc931abbf68ee779b93827366c9fa33ea6d1`。当时的分项稿沿用修订稿的公共外壳、四种评审身份、独立导航和管理入口、默认值反馈、团队只读及返回行为。仅补 048 演示并默认打开本面板。导航资格不授予资产写权。

| 整改 | 本地证据与复核重点 |
| --- | --- |
| R01 · FR-003、006 | [042 FR-058](../042-ai-shell/spec.md) 与 047 FR-015。B/adapters/om_client.py:64–73,91–117,140–166 以具体索引名区分豁免。B/adapters/om_search.py:281–283,667–696 使用类型名或 dataAsset。当前无域分支只判断领域缺失，未限定页面类型。须验证实际别名和混合范围不放入无域普通表。列表与同范围计数同规则，固定统计取未加局部条件的混合范围。 |
| R02 · FR-005、006 | S/search/indexes/ColumnSearchIndex.java:123–131 与 B/adapters/om_assets.py:133–160 证明列引用父表关系。分项稿 myData 对拥有统计及关注排除继承列。按 006 的列标识查询和展示，不能从列推导额外的独立资产或关注。 |
| R03 · FR-014 | 042 FR-037、038 和保存失败场景，apps/web/src/shell/DomainPicker.tsx:55–65、browser.ts:8–24。现有重载取路径和查询参数，不能依赖旧弹窗状态自动恢复。与 045 外壳的分工按联合决定执行，外壳重核资格并恢复面板和当前标签，048 重新取数并清除分页及旧选择。失败不重载。 |
| R04 · FR-011 | S/jdbi3/EntityRepository.java:5616–5652,6350–6383 与 B/adapters/om_search.py:652–666。关系写入和检索为两次独立操作，成功响应不能证明索引已同步。恢复时核对实际本人关系和检索结果，不重放写入。 |
| R05 · FR-008、SC-003 | 下表逐类定位只证明源码结构。Plan 必须逐行补充检索和摘要、本人及团队归属、本人关注可读性、检索例外与计数、依据、能力缺口和集成用例。20 组路由不能证明 20 类可可靠读回。未实测、缺少样本、拒绝访问和不支持分别登记，均不可伪报为空或验收通过。 |

## 原始设计输入

[打开离线原型](prototype/index.html#assets)。本轮止于只读源码对照和静态演示，所有人物、关系、描述与反馈均为示例。未访问部署、服务或真实接口。

- 工作树 `/root/src/OntoContexture-worktrees/048-my-data`，分支 `048-my-data`，起始 HEAD `219153a8b42bf65c5d83cf119ff91176bb07620f`，起始无改动，无特性指针或已有 048 目录。
- 产品负责人已于 2026-12-18 确认整体原型 `641f5d0cb76fbb2f0d32386cc49413ccae5fc1f2:specs/phase2-prototypes/batch-1/index.html`，blob `a52a6b4343b635105b54f7d193c7041c18e3f40f`。首轮分项稿从该对象派生。范围见 `specs/Phase2-特性列表与开发计划.md:72,88,94`、`specs/Phase2-个人中心与工作空间设置实施建议.md:18,26,41,54`。

## 对照依据

OM 2.1.1 根目录为 `/root/src/OntoContexture/third_party/openmetadata/src`，HEAD `69b4f4211cb35ae92d48a50c3f1d3da073520db7`。以下行号均指上述两份基线，原型细化单列。

| 简写 | 路径 |
| --- | --- |
| U | OM 的 `openmetadata-ui/src/main/resources/ui/src` |
| P | U 下的 `components/discovery/personal-space` |
| S | OM 的 `openmetadata-service/src/main/java/org/openmetadata/service` |
| E | OM 的 `openmetadata-spec/src/main/resources/json/schema/entity` |
| B | 织境的 `services/bff/src/contexture_bff` |
| W | 织境的 `apps/web/src/features/assets` |

| 核对项 | 源码证据与 048 边界 |
| --- | --- |
| 入口和门禁 | P/AIUserMenu/AIUserMenu.tsx:529–534、P/PersonalSpaceModal/PersonalSpaceModal.tsx:85–100、P/PersonalSpaceGate/PersonalSpaceGate.tsx:35–66。独立面板检查 OM 管理员或本人 USER 的派生 canViewAll。织境 `apps/web/src/shell/UserMenu.tsx:70–136` 的入口由 045 统筹。原型沿用两种示例身份及无权限场景，不能据此推定普通用户实权。 |
| 本人与团队 | B/adapters/om_shell.py:16,189–198 从委托上下文读取 loggedInUser，含 teams。S/resources/teams/UserResource.java:613–655 按主体查用户，E/teams/user.json:132–156 区分 teams 和 follows。P/MyData/MyData.tsx:31–63、P/UserAssets/UserAssets.utils.ts:23–41 只取本人及返回的团队 ID，不展开祖先，不因管理员身份扩大范围。 |
| 拥有与关注 | U/utils/SearchPureUtils.ts:162–202,276–283 把每个 owners.id 精确条件包在 nested(path=owners) 内。各项 should 至少命中 1 个，双重拥有仍是同一命中。关注单独匹配 followers 中的本人 UUID，不附加拥有条件。S/search/indexes/SearchIndex.java:208–221、S/search/SearchIndexUtils.java:433–445 显示前者为引用，后者为扁平 ID 字符串数组。 |
| 列表与统计 | P/UserAssets/UserAssetsView.tsx:49–100、useUserAssetsList.ts:58–131、useUserAssetStats.ts:124–153（后两者同目录）。切标签重置，搜索去空白、转义后检索，翻页按 ID 去重，忽略过期请求，后页失败保留已有行。拥有统计按完整拥有范围聚合，不随局部搜索或类型改变。P/UserAssets/UserAssetStats.tsx:83–146 还有仪表板、工作流等示例及其他统计。沿用已确认的总数、表、数据库和单选，不增加健康度、事件或查询统计。 |
| 006 搜索 | B/api/assets.py:153–165,192–200，B/adapters/om_search.py:27–65,88–90,210–225,273–283,309–334,652–701。复用搜索、类型计数和摘要。展示名分面 ownerDisplayName 不能代替所有者 UUID。将身份条件作为必需子句并入未删除、领域等条件，内部明确 minimum_should_match=1。完整列表、计数及首条查询均需带身份，拥有统计去掉局部关键词和类型。禁止仅过滤当前页。 |
| 领域与权限 | B/adapters/om_client.py:64–73,91–117,129–166。搜索追加 domains.fullyQualifiedName 精确值或带点子域前缀，全部领域不追加。S/resources/search/SearchResource.java:106–122,207,250–274,1018–1078 显示 GET /v1/search/query 与 /entityTypeCounts 都接收 query_filter，并另取非管理员所属域。当前浏览域不能扩大 OM 授权。单实体按名读取和非 GET 写入不自动附加浏览域。切域须消除越界选择，不能靠摘要接口限制列表。 |
| 摘要缺口 | W/queries.ts:90–97、W/SummaryPanel.tsx:20–35,77–116,150–166 与 B/adapters/om_assets.py:41–49,121–184。按类型和 FQN 取摘要，支持描述缺省与错误重试。当前 fields 未取 followers，B/adapters/om_search.py:372–387,423–452 也未输出本人关注态。需在 BFF 依据本人 UUID 判定，读取失败不能当成未关注。摘要展示的团队和个人是 owners 中的不同引用，示例各一个，不据此限定真实数量。 |
| 表关注 | U/rest/tableAPI.ts:104–128、S/resources/databases/TableResource.java:879–904,1690–1715。PUT /v1/tables/{id}/followers，JSON 体为用户 UUID，DELETE /v1/tables/{id}/followers/{userId}。S/resources/EntityResource.java:213–229,241–256 两者都校验 ViewBasic，代他人还查管理员。048 仅本人，用户 ID 由 BFF 确定。S/jdbi3/EntityRepository.java:5616–5652,6350–6383 增删 FOLLOWS，重新填充并 postUpdate，成功返回 200 ChangeEvent。索引何时可见待验证。 |

## 006 全部 24 类的读取和写入证据

类型清单见 W/labels.ts:7–32 与 B/adapters/om_search.py:27–52。下表按 B/adapters/om_assets.py:16–40 的集合路径逐项匹配。Schema 列相对 E，资源列相对 S/resources，后面三列均为对应 Java 文件行号。按名读为 GET 集合路径加 `/name/{fqn}`，可请求 fields。followers 字段和路由只说明有源码依据，实际投影、索引命中、委托读写均待验证。读授权及引用裁剪见 S/resources/EntityResource.java:176–182,1181–1199。

20 类有成对的 PUT `/{id}/followers` 和 DELETE `/{id}/followers/{userId}`，最后一列为转交通用授权方法的位置。破折号表示在该类型 Schema 或资源类未找到对应项。glossaryTerm、tag、apiCollection 的通用 includeRelations 注释不证明支持关注。**只演示表写入**，包括数据库在内的其余类型均未开放写入口。

| 类型 | Schema 文件与 owners / followers 行 | 资源文件与集合路径行 | 按名读 | PUT, DELETE | 通用方法调用 |
| --- | --- | --- | --- | --- | --- |
| table | data/table.json:1153 / 1200 | databases/TableResource.java:99 | 392 | 880,1691 | 904,1715 |
| storedProcedure | data/storedProcedure.json:165 / 170 | databases/StoredProcedureResource.java:39 | 250 | 480,511 | 507,535 |
| databaseSchema | data/databaseSchema.json:73 / 143 | databases/DatabaseSchemaResource.java:77 | 325 | 385,416 | 412,440 |
| database | data/database.json:80 / 150 | databases/DatabaseResource.java:75 | 318 | 926,955 | 951,979 |
| chart | data/chart.json:144 / 148 | charts/ChartResource.java:69 | 272 | 497,519 | 515,534 |
| dashboard | data/dashboard.json:103 / 107 | dashboards/DashboardResource.java:69 | 281 | 511,534 | 530,550 |
| dashboardDataModel | data/dashboardDataModel.json:163 / 197 | datamodels/DashboardDataModelResource.java:71 | 284 | 514,537 | 533,553 |
| pipeline | data/pipeline.json:480 / 464 | pipelines/PipelineResource.java:80 | 365 | 781,810 | 806,835 |
| topic | data/topic.json:138 / 142 | topics/TopicResource.java:75 | 442 | 752,780 | 776,803 |
| container | data/container.json:135 / 183 | storages/ContainerResource.java:61 | 322 | 520,549 | 545,574 |
| directory | data/directory.json:106 / 110 | drives/DirectoryResource.java:72 | 274 | 612,641 | 637,666 |
| file | data/file.json:156 / 160 | drives/FileResource.java:73 | 277 | 622,650 | 646,674 |
| spreadsheet | data/spreadsheet.json:117 / 121 | drives/SpreadsheetResource.java:70 | 275 | 592,623 | 619,648 |
| worksheet | data/worksheet.json:86 / 90 | drives/WorksheetResource.java:71 | 339 | 643,672 | 668,697 |
| searchIndex | data/searchIndex.json:224 / 228 | searchindex/SearchIndexResource.java:73 | 352 | 641,672 | 668,696 |
| mlmodel | data/mlmodel.json:222 / 226 | mlmodels/MlModelResource.java:70 | 326 | 522,551 | 547,576 |
| dataProduct | domains/dataProduct.json:178 / 249 | domains/DataProductResource.java:85 | 268,1607,1635 | 990,1020 | 1016,1043 |
| metric | data/metric.json:295 / 308 | metrics/MetricResource.java:101 | 546 | 900,930 | 926,953 |
| glossaryTerm | data/glossaryTerm.json:122 / — | glossary/GlossaryTermResource.java:124 | 806 | — | — |
| tag | classification/tag.json:116 / — | tags/TagResource.java:88 | 323 | — | — |
| apiCollection | data/apiCollection.json:62 / — | apis/APICollectionResource.java:69 | 280 | — | — |
| apiEndpoint | data/apiEndpoint.json:121 / 125 | apis/APIEndpointResource.java:67 | 351 | 581,612 | 608,636 |
| page | data/page.json:79 / 92 | knowledge/KnowledgePageResource.java:83 | 544 | 680,734 | 705,759 |
| tableColumn | 父表索引，见下文 | 无独立集合 | 父表 | — | — |

S/search/indexes/ColumnSearchIndex.java:123–131 把父表 owners、domains、followers 写入列索引。B/adapters/om_assets.py:133–160 从父表定位列，列引用使用 FQN。列命中不能证明单独关注了该列，禁止把列操作转成父表写入。按 R02，列可在我的数据中检索、查看摘要，继承命中不增加拥有总数、表数或关注结果。

## 复验分项原型

下列操作只用于断网检查演示交互。测试和验收另备隔离样本，以规格场景为准。

1. 普通工程师在“我的数据”选质量域。全部类型显示无域页面“检验说明”，排除无域普通表“临时记录”和域外“生产标识”。只选分类标签后可见“生产标识”，统计不随筛选改变。见 myData、myDataHeader。
2. 管理员在全部领域筛列。检验项的两列可查看所属表，统计与切换类型前一致。本人已关注检验项，切“关注”再筛列无结果。成员页查看团队表没有关注按钮。见 assetSummary、myData。
3. 管理员在“关注”选生产工单。评审栏切“部分失败”，尝试切质量域，提示保存失败，关闭选择器仍保留原项。切“正常”重试，回到质量域的关注首项。见 setAssetDomain。原型以重绘模拟重载，未模拟完整保存、重登、跨页或权限变化。
4. 管理员选质量域，在“关注”用“部分失败”取消检验项。提示已保存且列表同步中，重新核对仍提示同步。切“正常”后再核对，确认不会恢复已取消项。在“我的数据”选检验项可反向演示添加。见 follow、checkIndex。其他可操作表在部分失败时演示拒绝。离线模拟不代表真实索引延迟或写入结果。
5. 保留首轮关键词上限、清除筛选、空结果、失败重试、切换身份与返回的复验路径。首轮发现的内联事件同名属性冲突已由主协调在公共稿修正。

本轮 Chromium 断网检查通过上述领域例外、列与统计、两种切域结果、关注及取消同步提示、团队摘要只读和 390px 宽度检查。没有外部请求或页面脚本错误。真实委托权限、领域别名、分页、索引延迟及 24 类实际能力均未接入验证。
