# 048 Phase 0 研究与取舍

2026-12-18。只读证据来自规格提交 `9ddf4db` 的宿主代码（与 `219153a` 相同）及 OM 2.1.1 `69b4f421`。`S` 为 OM 的 `openmetadata-service/src/main/java/org/openmetadata/service`，`B` 为 `services/bff/src/contexture_bff`，`W` 为 `apps/web/src`。逐类 Schema、资源和行号见 [原型对照](om-parity.md#006-全部-24-类的读取和写入证据)。下列选择均不代表线上已验证。

## R1 本人、实有团队和可见性

**决定** 045 负责个人空间准入。048 所有请求同时要求已验证 Web 会话。仅在授权成立后以同一主体的 OM UUID、明确的团队引用计算范围。个人和团队所有者是两种主体，按 type + id 匹配。同 047 的相同组范围对照时只取该组的分支，047 自身不包含个人或其他团队。Q5 只约束树路径，不能用目录中可见的团队列表重建本人的归属。组织默认引用不当作实际成员关系。

**依据** B/api/deps.py:29–96,106–112 的 Web 准入也能接受无会话 Bearer，需额外要求 session_row。B/adapters/om_shell.py:16,189–198 已用 loggedInUser。S/resources/teams/UserResource.java:613–655 和 S/jdbi3/UserRepository.java:547–551,735–736,758–785,818–827 显示 fields 可请求 teams、follows，后者读 FOLLOWS。没有团队时 OM 会返回 Organization。须通过公开团队类型及实际引用识别该占位，不能按名字或固定 UUID 猜。仅确认无成员关系时退到本人，关系缺失或被裁剪则阻断拥有清单与统计，关注清单独立。044 同步与浏览时刻可能不同，刷新重新读取。

**弃选** 不信任请求传入的 userId、团队、领域、角色或查询表达式。不递归加入祖先，不按权限角色推断资产，不用建档身份代查。浏览器菜单显隐、搜索命中和缓存均不能单独证明授权。

## R2 搜索与权限证据

**决定** 复用 006 的类型白名单、转义、定位和最小摘要投影，新增 048 独立条件构造和严格响应检查。检索用 OM 公开 `/v1/search/query`。作用域组合见[内部对接](contracts/integration.md)。不将原始 hit、关注者数组、个人联系方式、任意 HTML 或 OM 错误正文交给浏览器。

**依据** B/adapters/om_search.py:210–225,273–283,309–334,423–452,615–665 会将非对象或缺总数归为空或零，不能证明空结果。S/resources/search/SearchResource.java:160–219,249–275,346–362,1062–1084 传主体、角色和缓存条件。S/search/SearchUtils.java:370–383、OM `openmetadata-spec/src/main/resources/json/schema/configuration/searchSettings.json:11–15` 和 S/search/security/RBACConditionEvaluator.java:305–319 表明搜索策略依赖配置及规则可翻译性。搜索未证明与实体查看权限等价前，禁止暴露列表、名称、数量和超限信号。取得授权证据后仍在查看摘要、核对和写入时逐对象复核。发现一个反例即停止相应范围，清除旧值，报告门禁失败。

**弃选** 不能在浏览器过滤当前页，不能直接把 `SearchService.search` 结果用于本人统计。S/search/SearchRepository.java:239–244,4807–4828 在关闭列索引时能给出 HTTP 200、精确零和零分片。缺索引、零有效分片、字段裁剪、不可确认的空响应均不可认定真实空。S/search/opensearch/OpenSearchSearchManager.java:1156–1166,1838–1851 的 post_filter 解析失败可被忽略，所有关键约束放 query_filter。

## R3 领域组合与列

**决定** 按 042 FR-058，混合目标显式选取经验证的物理索引名集合（通过 OM 公共 API，不直连索引）。仅分类标签传 `tag_search_index` 触发豁免。含页面时显式列入 `knowledge_page_search_index`，并在有领域的混合请求额外要求“有领域字段或类型为 page”，避免无域普通对象穿透。该保护由 045 统筹，与 042 追加条件取交集，048 只供用例。统计不接受局部类型和关键词。父表派生列在拥有检索保留，关注和拥有统计均从查询源排除列。

**依据** B/adapters/om_client.py:64–73,91–166 以索引串决定豁免、追加精确或点前缀，并对含知识页的索引追加字段不存在条件，未限定文档类型。S/search/SearchIndexUtils.java:209–244 展开计数索引。S/search/indexes/ColumnSearchIndex.java:67–108,123–130 生成列 ID 并继承父表的 owners、domains、followers。B/adapters/om_assets.py:54–57,133–160 用 FQN 作为列引用，按末段查列有同名嵌套列风险。必须验证路径、引号及父表 ID，不能误返回另一列。

**弃选** 仅传 dataAsset 或 tag 不能触发指定的公共索引分支。若多索引搜索与计数支持不一致，须验证分开请求页面与其余索引后的稳定合并、无重叠和权限；无法等价则阻断，不修改 042 或 006 公开路径、不让前端透传豁免。

## R4 精确统计与 Q6

**决定** 默认一次 `GET /v1/search/entityTypeCounts`，q 为 *，禁用 top hit，显式 23 个非列目标及同一完整查询谓词。使用返回的精确总数与 table、database 分桶，只有在目标完整、索引健康、可见范围一致、授权过滤生效、每一资产 ID 恰对应一文档、计数与清点一致时才可采信。仅文档数不能证明上述条件。单桶只有在该桶独立可证时保留。缺桶不当零，可按同一归属和领域单独对相应类型作 size=0、track_total_hits=true 精确查询验证。全量不可证时隐藏总数，子项独立。不可核实为可重试状态，不能用窗口、近似去重、当前页或旧快照做精确值。若隔离验收无法获得所需精确值，SC-002 不通过。

**依据** S/search/SearchEntityTypeCounts.java:141–179,230–249,279–283,351–366 按索引聚合 doc_count 并检查超时、分片和数值，不能证明跨索引 ID 唯一性。B/adapters/om_search.py:62,253–256,667–701 及 W/features/assets/Pagination.tsx:3–18,51–55 给出 006 浏览约束。048 固定每页 25 项，避免 15 的尾页跨界。按 Q6 最多 400 页。改变检索条件重新对完整范围查询；只有确认存在第 10,001 个合格唯一项或等价精确数量时提示超限，恰好 10,000 不提示。独立的拥有统计不受浏览窗口限制。

**弃选** 不按页累加算总数，不将大于等于的下界当精确值。S/search/opensearch/OpenSearchSearchManager.java:1854–1889 支持 search_after 和排序补键，但不保证跨页快照。采用有界分页和固定排序，不引入持久游标。重复或乱序导致无法保证完整性时作废受影响的分页并重查，不能跳过重复而漏项或向用户开放越界页。

## R5 本人关注的确认和写入

**决定** 以本人直接关系作为写入核对依据，以搜索结果作为可检索投影。关注列表排除列，非表要求本人 followers UUID 命中。表按每次重读的本人直接关注 ID 集合过滤，原始 followers 命中只用于核对同步。写前和重读以表 UUID 获取有权限的表及 followers，必要时用本人 loggedInUser.fields=follows 对照。明确可读且未裁剪才可将缺席认定为未关注。对索引延迟、失权与结果未知分别建模，见[数据模型](data-model.md)。

**依据** S/jdbi3/EntityRepository.java:789–792,851,3862–3865,8445–8452 依据允许字段决定是否取 FOLLOWS。S/resources/EntityResource.java:213–229,241–256 的两种写操作都要求 ViewBasic。S/resources/databases/TableResource.java:879–904,1690–1715 与 S/jdbi3/EntityRepository.java:5616–5652,6350–6383 处理当前主体及 ChangeEvent。B/adapters/om_client.py:178–193,256–269,283–340 将请求交给本人委托令牌，传 JSON 字符串时要用 UUID 的字符串值，不能包对象或二次编码。响应按 042 WriteOutcome 分类。超时或连接中断不证明未写入。

**弃选** 不缓存全体关注者，不把本人所有关注引用一次性发给浏览器，不以索引中的旧值覆盖确认结果。无业务库写入，不补 OM 接口或平行关注表，不对其他 19 种存在路由的实体开放写入。

## R6 工作空间恢复

**决定** 由 045 容器和 042 领域选择器处理应用、重载、身份和权限，048 提供恢复所需的最小视图条件，失败不丢弃当前页。W/shell/DomainPicker.tsx:55–65、browser.ts:8–24 仅证明现有成功重载会去掉分页，不能证明恢复 048 的标签和局部条件。恢复顺序以[对接约定](contracts/integration.md)为准。弃用在地址写本人身份、角色或把旧摘要序列化到页面的方案。


## R7 逐类证据与验证矩阵

OM 的 openmetadata-spec/src/main/resources/elasticsearch 下，M 是 indexMapping.json 的行号，EN 列为 en/ 下文件及 owners、followers、domains 的顶层字段行号（— 为未声明）。006 的 EntityType 枚举和 dataAsset 的 24 个成员逐项相同。摘要路径相对 OM /v1，按名读取。23 个独立实体的 006 SUMMARY_FIELDS 均在相应 Schema 中声明，仍需验证实体允许字段、引用权限与响应形状。Schema 和资源的具体行号按同名行查 om-parity.md。

每行都要分别以本人独有、团队独有、共同拥有、无关、失权、已删除和跨域样本执行搜索、按名摘要及统计清点。直表示可按 owners 的 user/team 匹配，包含 OM 已生效的所有者投影。读表示独立关系具有字段和路由证据，须验证本人和他人正反例。缺表示不能推断本人关注，不进入关注查询。写仅表示获准做表的委托正反测试。普通域依 FR-003，统计列指对拥有总数的贡献，只有 table 与 database 另计分类。**全部 24 行的运行结果均待验证**。

|类型|M / 具体索引|EN 文件与 O/F/D 行|006 摘要|本人和团队|本人关注 / 写|领域 / 统计|
|---|---|---|---|---|---|---|
| table | 2 / table_search_index | table_index_mapping.json 489/739/538 | /tables | 直 | 读 / 写 | 普通 / 计 |
| tableColumn | 22 / column_search_index | column_index_mapping.json 401/651/450 | 父表 + 列 FQN | 父表 | 仅父表 / 禁 | 普通 / 排除 |
| storedProcedure | 29 / stored_procedure_search_index | stored_procedure_index_mapping.json 393/455/548 | /storedProcedures | 直 | 读 / 禁 | 普通 / 计 |
| databaseSchema | 43 / database_schema_search_index | database_schema_index_mapping.json 290/339/239 | /databaseSchemas | 直 | 读 / 禁 | 普通 / 计 |
| database | 63 / database_search_index | database_index_mapping.json 353/402/302 | /databases | 直 | 读 / 禁 | 普通 / 计 |
| chart | 83 / chart_search_index | chart_index_mapping.json 367/416/541 | /charts | 直 | 读 / 禁 | 普通 / 计 |
| dashboard | 96 / dashboard_search_index | dashboard_index_mapping.json 511/659/412 | /dashboards | 直 | 读 / 禁 | 普通 / 计 |
| dashboardDataModel | 110 / dashboard_data_model_search_index | dashboard_data_model_index_mapping.json 242/347/659 | /dashboard/datamodels | 直 | 读 / 禁 | 普通 / 计 |
| pipeline | 122 / pipeline_search_index | pipeline_index_mapping.json 446/552/352 | /pipelines | 直 | 读 / 禁 | 普通 / 计 |
| topic | 141 / topic_search_index | topic_index_mapping.json 414/465/180 | /topics | 直 | 读 / 禁 | 普通 / 计 |
| container | 153 / container_search_index | container_index_mapping.json 686/783/522 | /containers | 直 | 读 / 禁 | 普通 / 计 |
| directory | 165 / directory_search_index | directory_index_mapping.json 365/461/414 | /drives/directories | 直 | 读 / 禁 | 普通 / 计 |
| file | 179 / file_search_index | file_index_mapping.json 417/513/466 | /drives/files | 直 | 读 / 禁 | 普通 / 计 |
| spreadsheet | 191 / spreadsheet_search_index | spreadsheet_index_mapping.json 419/515/468 | /drives/spreadsheets | 直 | 读 / 禁 | 普通 / 计 |
| worksheet | 205 / worksheet_search_index | worksheet_index_mapping.json 490/586/539 | /drives/worksheets | 直 | 读 / 禁 | 普通 / 计 |
| searchIndex | 217 / search_entity_search_index | search_entity_index_mapping.json 454/503/540 | /searchIndexes | 直 | 读 / 禁 | 普通 / 计 |
| mlmodel | 236 / mlmodel_search_index | mlmodel_index_mapping.json 501/649/352 | /mlmodels | 直 | 读 / 禁 | 普通 / 计 |
| dataProduct | 270 / data_product_search_index | data_products_index_mapping.json 250/298/361 | /dataProducts | 直 | 读 / 禁 | 普通 / 计 |
| metric | 291 / metric_search_index | metric_index_mapping.json 373/370/203 | /metrics | 直 | 读 / 禁 | 普通 / 计 |
| glossaryTerm | 323 / glossary_term_search_index | glossary_term_index_mapping.json 250/—/174 | /glossaryTerms | 直 | 缺 / 禁 | 普通 / 计 |
| tag | 344 / tag_search_index | tag_index_mapping.json 339/—/234 | /tags | 直 | 缺 / 禁 | 仅纯标签豁免 / 计 |
| apiCollection | 497 / api_collection_search_index | api_collection_index_mapping.json 346/—/295 | /apiCollections | 直 | 缺 / 禁 | 普通 / 计 |
| apiEndpoint | 511 / api_endpoint_search_index | api_endpoint_index_mapping.json 495/546/217 | /apiEndpoints | 直 | 读 / 禁 | 普通 / 计 |
| page | 652 / knowledge_page_search_index | knowledge_page_search_index.json 140/287/189 | /contextCenter/pages | 直 | 读 / 禁 | 含无域页面 / 计 |

### 映射差异及结论

OM `conf/openmetadata.yaml:650` 默认 en，S/search/SearchRepository.java:1399–1409 按配置取语言。按上表同名文件检查 en、ru、zh、ko、jp 的静态映射，en 中 owners 的 id、type 可在同一 nested 引用上匹配，21 类有 followers（其中列继承，20 类可独立查证），3 类缺失。仅表允许写。zh、ko、jp 的 chart 在 412、409、419 行将 followers 映射为对象，四种网盘项 directory、file、spreadsheet、worksheet 缺显式 followers。jp 的 database、apiCollection 及 zh、ko、jp 的 tag 缺 domains。zh、ko 的 chart 和 databaseSchema 以及 jp 的 tag 有 deleted 文本映射差异。zh、ko 的 glossaryTerm 无 entityType.keyword，ru 网盘项缺 owners.id.keyword。不能假定追加 .keyword 一定可用。

**决定与替代** 对每种实际启用的映射分别以本人、同组、无关主体、已删除和跨域样本验证谓词，记录在 [V3](quickstart.md)。未通过的字段不能参与肯定或否定判断。已知不支持的关系显示能力限制。预期支持但未证实的范围标部分失败，影响完整计数时返回不可核实。不能猜测字段、跳过失败类型后报完整或自行修改底座配置。

## R8 跨特性约定

按同批工作树 `specs/045-personal-settings/contracts/integration.md` 和 `specs/047-members/contracts/integration.md`，选择 045 统一准入和切域、047 与 048 共用归属谓词样本。原因是逐层返回、本人范围和组路径各有独立授权条件。弃用各面板重复认证、用目录树推断团队或从 048 调 047 浏览器接口。接口边界见 [integration.md](contracts/integration.md)。静态证据不能保证真实委托、搜索授权、全量计数与索引收敛，分别设为 Plan 的集成门禁。

## R9 联审后补核

- **连续性** S/resources/search/SearchResource.java:178–202,249–259 只证明 size、search_after 和 track_total_hits 入参。R4 的排序补键不能证明跨请求快照。放弃独立 offset 拼接，选择每次校验有界前缀及上次摘要，规则见 [对接约定](contracts/integration.md)。同值顺序、全局唯一、精确总数、大前缀容量均待验证。证据不足禁用依赖它的能力，不能以清点几个样本替代不变量。
- **关注** R1、R5 支持研究本人 follows 与表 followers 的交叉核对，尚未证明前者全量、不裁剪且及时。采用每次重建表 ID 正向集合，拒绝依赖 BFF 内存待核列表、浏览器自报差异或旧索引。关系不完整或 ID 条件超限时阻断相关路径。取消非拥有表后不再有当前关系，普通 ViewBasic 不证明原范围。短期核对证明仅为受限设计条件，当前无已核实实现，保留禁用与验收阻塞。
- **审计** 依据宪法 IV 和联审分工复用 045 公共审计。先验证受信上下文和授权依据，再开展真实联验。不得用前端身份、普通日志或缺失字段的操作计数代替。

## R10 关联核对记录（049 目录，仅供 045 和 049 协调）

048 工作树的 `specs/042-ai-shell/contracts/om-client-rules.md:25–33` 只登记外壳领域、身份、按名或 UUID 单实体等例外。B/adapters/om_client.py:64–73,129–140,150–167 显示有当前域时，GET `/permissions/type` 及 field 目录集合 GET `/metadata/types?category=field` 均未命中身份、单实体或搜索规则，默认落入第 9 行追加 domain。按名的 `/metadata/types/name/{fqn}` 属第 3 行，不能作为集合豁免依据。

**结论** 已有通用不注入机制，但这两个目录用途在本基线没有显式豁免登记。按联审由 045 在公共规则中分别登记精确路径、方法及目录参数边界，049 补有域、无域、非目录对照与授权不变的测试。登记和核实前不自行套用 none，不推断 OM 忽略额外参数。此处仅核对 BFF 现行规则，不宣称 049 或 OM 已验收，不在 048 增加生产职责。
