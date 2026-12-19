# 048 实施验证记录

起点 21c818c，联审 aaa903b，规格清单 22/22。仅本地离线。分组通过不能替代全套或真实验收。

|门禁|状态和所需证据|
|---|---|
|G1|已接 045 本人资格、会话和审计。真实委托、可见性与目录规则仍待实证。|
|G2|047 同组离线联验及 OM 69b4f421 的 24 类静态比对通过。列、实际语言映射和领域仍待现场核对。|
|G3|未证实跨索引唯一性、稳定顺序与准确全量，禁止将样本结果当运行保证。|
|G4|未证实完整关系、写后读回及非拥有表证明，写入关闭。|
|G5|真实集成、E2E、全量 CI、覆盖率、评审及手验未完成。|

## 首轮红灯

正式契约增量 22236d2。使用当前树 PYTHONPATH 及已有解释器执行 python -m pytest -q services/bff/tests/{contract,unit}/test_my_data*.py。静态契约通过，32 项失败。六个 FastAPI operationId 尚未注册，请求命中 404，查询、前缀及计数模块不存在。沙箱内 TestClient 跨线程挂起，获准的本地内存 ASGI 复跑取得上述结果。Web Vitest src/features/my-data --maxWorkers=1 缺 scope.ts，套件失败。pnpm 11.20.0 使用本树离线缓存副本，下载 0。

## 基础绿灯

红测 e03b2c2 后生成并 check 客户端。首组离线 BFF 33 passed，Web scope 1 passed。实际覆盖请求结构、会话边界、缺公共依赖时拒绝、检索和统计的独立算法。未证明 045 资格、公共审计、OM 身份与分片等价，也未启用写入。测试中的有效前缀由独立夹具提供，不证明环境支持。

## 读取与面板红灯

基础重构 1370d91 前后同组 BFF 33 项均通过。新增 test_my_data_summary.py 得 24 通过、4 失败，授权夹具下检索、统计、列摘要及核对均仍为 503。Web scope 通过，面板套件缺 MyDataPanel 模块。24 类仅验证构造的投影，不证明实际映射可用。

## 读取与面板局部绿灯

红测 92cf01d 后，BFF 同组 61 passed。pytest-cov 限 api.my_data、app.my_data、adapters.om_my_data 的语句覆盖率 88.03%。Web 新增后页失败、切域失败、摘要和统计重试测试后 7 passed，Vitest 单 worker 对 my-data 目录的行覆盖率由 67.39% 提升至 92.75%。Ruff、ESLint、Prettier、Web tsc 通过。按本树源路径与项目严格选项运行 Pyright，0 错误，78 警告。局部覆盖不能代替变更行和全套门禁。

048 导出 features/my-data/section.ts 的 assetsSection。待 045 包装其 scope、signal、restored、pickDomain 和 applyDomain。范围键或主体变化重挂载，无持久化用户缓存。T011 仅验证本区隔离，真实外壳恢复另按 T025–026、T058 验证。T036、T037 在内存组合下完成。BFF Services.my_data 缺省为空，未接入公共权限和审计时拒绝服务。写路由不执行 OM 变更。G1–G5 未签通过。

## 读取重构回归

ccc260a 后提取共用约束和重置操作，BFF 61 项与 Web 7 项复跑通过。按原型静态核对标题、两标签、统计、领域与筛选、分栏摘要。尚未通过真实外壳进行桌面和窄屏视觉验收。

## 关系与聚合红灯

python -m pytest -q services/bff/tests/unit/test_my_data_identity.py 结果 10 failed、1 passed。本人关系读取尚未接入，重复桶、列桶、超总数与负值仍会泄露不可信总数，残缺 followers 标识被判未关注。独立空页保护已通过。

## 身份与统计局部绿灯

6d9239e 先提交红测。随后 identity 和 owned 两组 18 项通过，Ruff 通过。read_scope 只接受受信端确认的本人 UUID、同次团队类型和完整关系证明，缺失时相关结果为未知。按类型识别 Organization，不按名字排除组。真实委托与 045 准入仍待验证，未将测试组合接入生产。

## 输出约束红灯

7e2699c 分离回查与分桶证据后 18 项通过。新增输出校验 2 failed、3 passed。缺少严格非负统计模型，摘要保留重复 user 以及无关 role 引用。独立统计超时、缺映射和异常分页形状断言已通过。

## 输出约束绿灯

bb101af 新增的五项均已通过。严格 Stats 在 app/my_data.py 定义并由 api/my_data.py 作为响应模型应用。公开引用按类型和 UUID 去重，额外角色或不可核字段标记 unavailable，实体类型不符拒绝。T013 的拒绝和超时场景分别位于 test_my_data_access.py 和 test_my_data_summary.py。

## 组合边界红灯

d90729d 提取投影后 3 个相关单测通过。新增身份组 2 failed、11 passed，缺少可供后续公共组合使用的 OmReads。AssetSummary.test.tsx 失败，部分不可核实时丢失已获准展示的领域和负责人。

## 组合边界局部绿灯

27fc786 后身份组 13 项、摘要组件 1 项通过。T019、T023、T035 只表示本区代码和内存验证。OmReads 使用已有 OmClient，先经授权回调取得本人 OM UUID，读取真实类型排除 Organization，检索保留 042 自动领域约束。注册六条方法，未绑定生产实例。只有在 045 本人准入、公共审计及真实证据齐备后才可由组合点注入，verified 默认空集，complete_follows 默认 false。G1–G5 仍未通过，禁止将这些任务勾选解释为真实授权。

## 只读路径重构

d07f8ff 后提取 OM GET 路径白名单。使用 flock /tmp/onto-phase2-b1-heavy.lock 复跑 048 组。BFF 79 passed，三个 048 模块语句覆盖率 90.66%。Web 8 passed，my-data 目录行覆盖率 92.85%。生成 check、Web tsc、Prettier、ESLint、Ruff 均通过。Pyright 按项目严格选项及本地解释器路径检查，0 errors、108 warnings，含 JSON 动态类型警告。未运行集群测试、生产访问、全仓验证或变更行覆盖率门禁。

## 本轮交接

- 使用本树 PYTHONPATH、已有 Python 解释器及 flock，执行 python -m pytest -q services/bff/tests/{contract,unit}/test_my_data*.py --cov=contexture_bff.api.my_data --cov=contexture_bff.app.my_data --cov=contexture_bff.adapters.om_my_data。86 passed，三个模块 91.17%。T014 跨索引仅断言未证实唯一性时混合读取被拒，未证明实际唯一性。团队夹具在 my_data_samples.team_fixture(group_id)，待与 047 联验。
- pnpm --filter @contexture/web test:coverage src/features/my-data --maxWorkers=1 --coverage.include='src/features/my-data/**/*.{ts,tsx}' --coverage.reportsDirectory=coverage/my-data 得 9 passed，行覆盖率 92.85%。T030 用例拆分在 AssetBrowser 和 MyDataPanel 测试中。T033 的引用约束位于 app/my_data.py，投影校验位于 adapters/om_my_data.py。T003 仅完成 E2E 辅助文件类型检查、格式和 lint，未执行真实 E2E。
- Web tsc、ESLint、Prettier、Ruff 和生成客户端 check 通过。契约仅按 Prettier 规范化本区新增段，解析前后完全相同。Pyright 局部检查零错误、108 个警告。没有运行全仓检查或计算变更行门禁。
- 仍需 045 的公共准入和审计、域规则及 SettingsHost 注册与恢复，047 同组对账，主协调串行合入，真实身份、索引完整性、字段授权和 G4 可信只读证明。Services.my_data 默认 None，无法接入时返回 503。未开放任何关注写入。未编写最终 acceptance.md，未验收任务保持待办。

## B1-R2-048 联合基线 fead068

沿用规格、方案、公共评审基线 741ff97、OM 69b4f421 和本树联审。上文「本轮交接」为首轮历史状态。本轮以本节为准。只运行内存和离线测试，未使用实际服务。原型 index.html 的资产列表、关注反馈、重新核对和筛选流程按文字验收，未复用原型代码。

|门禁|离线证据|待交接或验证|
|---|---|---|
|G1|233307c 四项失败，28c5c88 转绿。经 045 require_settings_context、SettingsAccessService.require_personal、audit_operation。POST 查询按读取审计。混用 Bearer 与会话被拒，凭证、关键词和核对证明不入审计。|045 在 Services 装配点将同一 shell.om 传给 contexture_bff.adapters.om_my_data.build_my_data(om: OmClient) -> OmReads，赋给 Services.my_data。当前默认 None。还需真实委托、字段和索引权限等价、审计接收验证。|
|G2|同一 team_fixture 交给 047 member_assets 与 048 所有权和领域谓词，核对去重、删除、完整域路径、同名异 ID 和无域页。实际 045 apply_domain_rule 验证纯标签、混合与统计约束。|24 类实际检索、关系、语言索引、列和撤权未经现场核实。只读工厂 verified 为空，complete_follows 为 False。|
|G3|b04c638 缺模块失败，5c7f737 离线对账器 11 项通过。跨索引唯一性或授权未证实时拒绝检索，统计不能核实时为 null。|仍需全局唯一、稳定补键、分片、完整关系与精确统计证据。|
|G4|e32322b 红测 3 失败、4 通过，140c5a9 转绿。f8fafbc 的无效 follower 引用 3 失败，7c5a775 后摘要及关注 38 通过。3d0f7f5 提取回执处理和公共谓词。|生产无 FollowPort，未发起任何写入。PUT、DELETE 始终拒绝。只读核对仅限当前可证范围，非自有表取消和例外核对没有安全证明。未用 loginInstance、会话或令牌代签。|
|G5|f237e68 指标缺失失败，2e0ff19 转绿。OTel 仅按操作及结果区分授权、分页、计数、摘要和关系核对。3ad8862 提供预约后入口、双标签只读场景。|观测收集链路、全量 CI、变更行门禁、真实集成、E2E、双用户写闭环和手验均未完成。|

### 可复跑检查

- 使用主仓已有 Python 解释器，本树 PYTHONPATH 包含 services/bff/src、packages/py-core/src 和 services/bff/tests。重型检查以 flock /tmp/onto-phase2-b1-heavy.lock 串行。以下联验得到 140 passed，三个 048 模块语句覆盖率 91.90%。之后增补同一 Web 管理员的 OM 本人 ViewAll 允许、撤销和未知场景，单独复跑 test_my_data_runtime.py 得 10 passed，逐次重新核权。未重跑全仓。

```bash
python -m pytest -q services/bff/tests/{unit,contract}/test_my_data*.py \
  services/bff/tests/unit/test_members_asset_pages.py services/bff/tests/unit/test_settings_audit.py \
  services/bff/tests/contract/test_assets_search_contract.py \
  --cov=contexture_bff.api.my_data --cov=contexture_bff.app.my_data --cov=contexture_bff.adapters.om_my_data
pnpm --filter @contexture/web test:coverage src/features/my-data --maxWorkers=1 --coverage.include='src/features/my-data/**/*.{ts,tsx}' --coverage.reportsDirectory=coverage/my-data
python services/bff/tests/my_data_reconcile.py < "$REDACTED_EVIDENCE"
```

- Web 共 22 passed，分区行覆盖率 92%。host.test.tsx 经实际 App、045 batch.tsx、SettingsHost 和选择器验证两标签各自的切域成功、失败、重载失权，使用内存接口并模拟重载。TableFollow.test.tsx 仅模拟已核实自有表的内存端口，涵盖互斥、审批、待核对、滞后、移除最后一项、换人和重新读回。没有以此认定 G4 通过。
- T001 为接入点检查，T022 为应用层组合，T025、T026 的注册、焦点和恢复意图由 045 承担。T044 仅为离线交互测试。T055 的断言集中在 test_my_data_runtime.py，使用实际路由与审计。T017、T032 仅编写部分只读路径，未预约执行。完整选择保留、真实写和读后收敛、现场权限及其他未完成项仍留空。
- 对账器输入结构见 unit/test_my_data_reconcile.py。预期清单须独立获取，按相同脱敏映射提供两个主体、全部域、父域、子域及两标签的有序标识、逐页结果、窗口标志和前后计数。列标识须含完整路径。类型矩阵 verified 表示独立核实，unsupported 须另附缺能力依据。脚本仅检查记录间一致性，无法验证来源、实际身份与支持声明，不能单独用作门禁证据。
- Ruff、Web tsc、ESLint 和 Prettier 通过。Pyright 局部检查 0 errors、113 warnings。两个新增 E2E 文件格式及 ESLint 通过，单独 tsc 因本树及离线缓存缺少 @types/node 而报 TS2580，影响现有 login.ts、settings.ts 和新增预约标记。未修改依赖。E2E 仅供专用夹具获准后使用，要求两个可见主体、可核实统计及多列样本。
- 006 仅在内存用 FakeOM 对照。GET 建议接口对空格、制表符和全角空格返回 422 search.invalid_criteria，带首尾空格的 x 返回 200。contracts/openapi/bff.yaml:727 只有长度限制，api/assets.py:185 同样只限长度，adapters/om_search.py:215、731–733 去空白后拒绝空串。建议主协调仅在该参数现有 schema 加单引号正则 pattern: '\S'，保留 test_contract.py:91 之后的正向检查，另补确定性样例并重新生成。未修改 006，未把已知全仓差异计作通过。

## B1-R3-048 · 2026-12-18

基线 214d645，分支与指针均为 048-my-data，清单 22/22。对照第二轮审核和已确认原型。仅使用离线夹具和内存 ASGI。以下先列红测提交，再列对应修复。

|提交顺序|核对内容|
|---|---|
|a6313f3 → 71e28b1|请求结束前重读会话，退出、换人、Persona、切域或令牌变化时拒绝旧结果。拒绝分片异常、失真删除标志。|
|bbc684d → 878a22f|将搜索、拥有、关注、摘要、统计和混合能力分别核验。关系及回执拒绝无效状态组合。|
|4e0287c → 221915f|筛选后仅保留结果内同一引用，列同时匹配父表和完整路径。清除错配摘要。区分不支持与失败。未知回执和不完整核对结果保持互斥，不重发。|
|51df698 → 764a6f3|摘要重验搜索前缀、权限和引用，按需读取字段，标明失效引用。正式契约已有可选 recheckProof，核对头仅在 GET 声明，不能凭头扩大范围。|
|217afee → 86f94e9|离线对账拒绝能力声明与命中矛盾、列继承关注、空标识和中断页。|
|50dd0d8 → b70fc83|本人直接表集合缺失、失真或非空集合容量未证实时中断相关查询。覆盖带引号嵌套列、同末段列和父表改名。|
|82a2bf2 → 7edb776|按契约类型顺序独立生成 24 项拥有键和 20 项可模拟直接关注键，检查无实际组占位隔离。配合既有共同拥有、撤权、删除、域和窗口样本。数量仅适用于夹具。|

- BFF 定向 pytest 包括 tests/contract/test_my_data*.py、tests/unit/test_my_data*.py 以及 unit 下的 test_settings_batch、test_settings_audit、test_members_asset_pages、test_members_paging。228 passed。048 三个生产模块 668/710 行，94.08%。Web 的 src/features/my-data 单 worker 覆盖测试 28 passed，213/219 行，97.26%。重型检查经统一 flock 串行。按 git diff -U0 214d645..7edb776 的新增行与 coverage JSON 和 LCOV 可执行行交集，BFF 63/63、Web 25/25。未运行全仓检查。
- Ruff、Web tsc、ESLint、Prettier 通过，定向 Pyright 0 errors、123 warnings。沙箱内 TestClient 阻塞的运行已中止，采用本地内存测试重跑。没有连接真实服务。
- 本轮勾选 T002、T028、T029、T034、T038、T047。T034 的证据判断由 app/my_data.py 与 adapters/om_my_data.py 分担。T047 只确认模型及契约边界，未签发证明。T009、T010 仍需授权代次与审计全路径核对。令牌轮换可能使在途读取被拒绝，需重读。无域页面须有明确空领域证据，缺失或 null 不按无域放行。
- 045 继续使用 build_my_data(om)，生产默认无已验证类型。须协调同权样本、混合搜索、统计时限、完整关注集合与过滤容量，不能从测试矩阵推定可用。G4 未放行，写端口关闭，不接受证明代替本人关系。刷新后仅凭真实可见归属或当前关注重读，取消后非自有表的核对仍受阻。现场验证、E2E 和手验待预约，保留第二轮 E2E 类型依赖限制。

## B1-R4-048 · 2026-12-19

基线 c4f4f2a，048-my-data 分支、指针一致，清单 22/22。统一原型 e7298ff6，按 FR-003 至 FR-014 核对。仅限本地离线。命令和夹具约定见 [验证指南](quickstart.md#b1-r4-定向离线复核)。

|先提交的失败测试|修复|验证范围|
|---|---|---|
|b193fbc，5 项失败|998d59c|返回和准入分别比对请求内 Persona、域及会话。无效主体或团队 UUID 不发搜索。资格超时映射 504。拒绝时保留经结构校验的操作目标和权限依据，不含关键词、列路径或证明。定向 71 项通过。|
|50e9413，30 项失败|e845e81|24 类逐项验证稳定排序条件，混合域独立核实，剩余分桶和精确总数矛盾时阻断。原始索引临时失败保留已核直接关系且同步未知，权限拒绝不得降级。拥有和关注组 76 项通过。扩展回归首次 294 通过 1 失败，3ba3916 为该摘要夹具显式补单表稳定证据，保留原断言。|
|012a458，4 项失败|b3ca5b8|取消后旧值不得恢复，审批未生效保持锁定，移除写端口清除旧提示。后页末项取消后按现有筛选从首页取新前缀。14 项关注交互通过。|
|5b72f75，9 项失败|e9e478a|双主体只读对账。对账单测 28 项通过，命令行对完整输入返回 0，对重复写入返回 1。|
|1f83eb9，4 项失败|14d32da|主体或团队删除标志失真、同一引用删除状态冲突时隔离受影响的范围。身份、拥有和关注组 97 项通过。|

- b2a8da4 单独迁移 6 个文件，迁移后原有 28 项全部通过。7f44efa 增加头像菜单、逐层退出、返回历史、配置失败、重试与撤权。T007、T015 的验证分布在 scope、host、MyDataPanel、AssetBrowser 和 TableFollow。Web 共 6 文件 34 项通过，分区行覆盖率 221/226（97.78%）。未改 CI 规则。
- T009 复用 045 require_settings_context 和 require_personal，按当前签名租户、Web 主体、OM 管理员或 ViewAll 准入。会话代次以请求内会话快照和结束前重读比对，授权代次以每次新核权和当次 MyData 实例隔离，不缓存或外发授权状态。团队证据不足仅阻断相应归属计算。令牌轮换仍可能拒绝在途结果。
- T020、T021 仅完成离线实现与缺证阻断。verified 承载逐类检索同权与完整性，stable 还要求全局唯一及稳定补键。混合读取要求 mixed，有域还要求 mixed_domain，精确计数逐类要求 counts。无证据时拒绝、分页中断或按项返回 null。计数独立查询 23 类，不以翻页数推算。build_my_data 默认未核实任何类型，未从测试导入证据。
- 只读核对 OM 69b4f421 的 openmetadata-spec/src/main/resources/elasticsearch/indexMapping.json 与 en 下映射。dataAsset 成员、006 类型、048 INDEXES 的 24 个键和索引名逐一相符。24 类均有 owners、domains，apiCollection、glossaryTerm、tag 缺 followers。列不继承关注，余 20 类只具有静态候选依据。逐行来源见 research R7。b559aee 将拥有、关注及 entityTypeCounts 分别经过公共 apply_domain_rule，并复用 047 Group 样本，4 项定向通过。045、047 仍需在获准环境联合核对 dataAsset 与显式知识页面索引、权限、稳定补键、聚合时限、跨索引唯一性及逐类关系裁剪。
- 5f6171e 联验三态及 G4 拒写，8 项关注契约通过。3126c34 完成 T046 用例编写，Playwright --list 收集 3 文件共 7 项。仅检查脚本，未启动浏览器、真实服务或部署。按锁文件从离线缓存补齐 @types/node 22.20.8，E2E 单独 tsc、ESLint、Prettier 通过。
- T010 仍缺实际未知写入的审计闭环，T050 缺直接关系完整性与真实写后证据，T052、T053 缺已批准端口、证明寿命与撤权恢复实证。自有表端口只在内存交互测试提供，非自有取消无受信复核证明，生产端口未接，PUT 和 DELETE 拒绝。不得以 Cookie、登录实例或会话令牌补证，范围丢失不得依靠旧行越权核查。G1–G5 未放行，不生成验收结论。
- 最终串行复跑覆盖 048 单元与契约、045 设置装配和审计、047 资产范围与分页，314 项通过。BFF 三个生产模块 702/742（94.61%）。Web tsc、Ruff 检查和格式通过，定向 Pyright 0 errors、156 warnings。上一次 304 项运行期间适配器仍在改动，已舍弃该轮覆盖数据。
- 仓库 tools/coverage_gate.py 相对 c4f4f2a 通过，59/60（98.33%），其中 Web 9/9、BFF 50/51。使用同一工具函数仅对本特性报告内的生产文件相对实施起点 21c818c 复算，Web 221/226、BFF 702/742。未运行全仓 CI，不能据此确认整批覆盖率。T007、T009、T015、T020、T021、T046 对应本地工作已完成，清单 35/61，实测与手验待办。

## B1-R5-048 · 2026-12-19

本轮从 9f492f5 开始。全部运行限本地源码、内存 ASGI、内存传输、静态页面和离线浏览器。未访问真实环境、未接入真实会话、未调用底座。没有解除 G1–G5，也未重新解释验收条件。

|失败测试提交|实现提交|定向复核|
|---|---|---|
|1fa17e7，2 失败|29e0e76|62 项通过。审计只记录交付的已核实行与可见字段，未知不记为零。|
|3a82f1c，4 失败|3abf22d|048 单元与契约 190 项通过。先验证可用范围依据，再读取表。重复直接关系、错表、重复索引文档不能确认同步。|
|f6b2592，5 失败|636fd54|TableFollow 19 项通过。多表核对信息彼此独立，保留跨标签提示，撤权中止，冲突或校验失败阻止盲重发。|
|c97f410，工具缺失|c75eff7|预约工具首批 6 项通过，验证身份和分页。|
|cba5005，4 失败|57b37f8|预约工具 10 项通过。单次提交，超时、未知回执及相反直接状态不重发。|

ebc315e 后，预约工具 11 项、test_my_data_follow_read.py 5 项、test_my_data_access.py 5 项分别通过。六操作拒绝逐条对照签名主体、租户、授权依据、动作、令牌来源、调用方、范围、trace 和敏感项排除。三个关注操作撤权后无数据，授权超时均为一次尝试。T006、T010 部分完成，缺允许写入后的成功、回执未知和真实审计串联。不能用手工调用审计函数填补实际写链路。

### 逐项核对与交接

- T016、T031、T045 在 services/bff/tests/integration/test_my_data_{owned,types,follow}.py 编写。离线 --collect-only 共 62 项（7、54、1）。清单字段、初态、分场安排和恢复见 quickstart。使用真实 BFF 契约，不从录制结果推断端点能力。T045 还要求写窗口、可控延迟与当前请求同步审计流，不满足时不写。已编写不等于 G1–G4 通过。
- T017、T032 补 tests/e2e/my-data-{owned,filter}.spec.ts，T046 复核 my-data-follow.spec.ts。三文件 Playwright --list 共 13 项。域写与关注各有独立预约开关。拒绝与断网注入只验证 Web 处理。T057 待真实两主体三域双标签、24 类逐行、同组、9,999 至 10,001 的对账及异常证据。T058 待六组真实切域、撤权、两人关注和取消、拒绝审计、跨副本读取、延迟与清理。两任务均未执行。
- T040 已覆盖当前范围 GET、未知关系、独立索引、撤权和任意证明不得扩权，仍缺获准证明的有效、过期、错绑及跨副本验证。T041、T042 缺已获准写路径的重复目标、审批、ViewBasic 及错主体、未知回执验证。T043 缺真实委托写之前核权、提交前后超时和证明生命周期，已覆盖完整集合缺失、裁剪、超限、中断和直接关系与原索引差异。
- T048 缺核准的 OM 写委托。T049 缺非拥有表取消后的受信只读证明和写前后核验。T050 已独立读取原索引，未证实生产完整 F、过滤预算和两向真实写后核对。T051 保持生产 G4 拒写，不能声称成功写入或未知写结果的审计已接通。045 只提供会话和公共准入，loginInstance、会话 ID、Cookie、令牌均不得用作签发能力。
- T052、T053 已验证内存端口下的互斥、跨标签提示、列表回退、撤权及重读，缺核准写端口、证明短期保存和刷新后真实 F 证据。T054 即使回执重构通过，T040–043 正向行为未齐前仍待办。T056 仍缺集成后统一重生成、042/006 及整批全套复核、成功写和未知写审计。T059 还需真实场景、全量 CI、性能分布、SBOM、许可与漏洞结果。T060 等 T056–059 完整通过后单独编写 acceptance.md，T061 等独立评审和负责人手验。
- 045 继续负责公共认证、审计与外壳，047 需联合核实 Group 路径及同组结果。静态复核沿用锁定 OM 69b4f421 的 24 类 R7 证据，20 类有独立关注候选，列及 tag、glossaryTerm、apiCollection 排除。静态映射不能证明索引可用、有效授权、分页补键与精确计数，不向生产注入 verified、mixed、mixed_domain、counts 或完整 F。

### 重构后定向复跑

- T027 的 94181f5 提取 target_types、covers_scope，T039 的 d5f971d 共用重新检索与回退重置，T054 的 e0d4e74 分离写回执和只读核对。重构前 Web 两次并发复跑发生单例等待超时，分别在关注入口与宿主加载，未改断言或 CI。共享锁下前后均为 6 文件 39 项通过。
- 按 quickstart 的 R5 命令串行复跑 048 单元、契约及 045、047 联合分组，351 项通过。单独核对同名测试在 importlib 模式下可同时收集，048 默认 285 项，另有 cluster 62 项未执行。Ruff 检查与格式 24 文件通过，定向 Pyright 0 errors、173 warnings。
- tools/coverage_gate.py 相对 9f492f5 为 60/61（98.36%），其中 Web 28/28，BFF 32/33。针对报告覆盖的 048 生产文件，以实施前 21c818c 复算 Web 229/231（99.13%），BFF 725/766（94.65%）。不代替整批或全仓门禁。

### T027、T039、T054、T059 离线界面对照

cae8430 的 tests/e2e/my-data.offline.mjs 对照分项稿、联合稿 e7298ff6 与本树 Vite 静态构建。两档分别为 1440×844 和 390×844。断网 Chromium、Service Worker 禁用、全请求本地路由，未启动 Web 服务。首次启动缺 libatk，使用已有离线动态库。沙箱禁止启动浏览器，在获准的本地进程内保留断网约束完成。Vite 构建成功，现有 vite.config.ts 的 dev-server 无扩展名触发未来加载方式提示，未调整公共配置。

|对照场景|1440 / 390 实际结果|限制|
|---|---|---|
|默认我的数据、搜索、类型和关注标签|两份稿件均能进入及切换。构建显示列表与摘要，统计单项不可核显示破折号，其余保留，重试更新。面板、长全名摘要无横向溢出。|联合稿仅示例表和数据库，分项稿另有列、分类标签与页面。构建依 006 提供完整类型。|
|列只读、筛选、错误与返回|分项选择列类型后有所属表，构建切列不变更统计，无写按钮。超长词清摘要、无匹配提示、Enter 切关注清条件、Esc 退出均通过。|构建展示父表 UUID，原型有示例表名。当前仅有父表 ID，不补造名称。切域重载和保留原域由 host.test.tsx 的 045 宿主夹具复核，真实六种组合仍待 T058。|
|权限与关注|无分区资格直达无受保护请求，两档均未发写请求。分项稿复现索引滞后、重新核对仍未同步。构建不显示未授权写按钮。|生产没有已批准写端口，写反馈、超时与互斥仅由 TableFollow.test.tsx 内存测试验证。不得把原型操作记为真实成功。|

9d61a1f 的预约浏览器脚本及原 T046 脚本通过独立严格 tsc、ESLint、Prettier 与 Playwright 收集。断网脚本通过 ESLint 和 Prettier。Web tsconfig 的 tsc --noEmit、packages/ts-api 的 openapi-typescript --check 均通过，未改正式契约或生成文件。本轮勾选 T016、T017、T027、T031、T032、T039、T045，累计 42/61，剩余 19 项。T027 与 T039 仅表示对应分组复测和重构已完成，未替代未通过的公共门禁。

## 第五轮最终联合复核 · T056（未完成）

核对基线 f2b0e8f。bcbe651 仅改 046 的三份文档。本节补充前述待联合复核项，未重跑全量或进入环境。证据目录为主协调提供的 `/tmp/b1r5.MbGTCk/`，下列名称均为目录内文件。已核对 results 与分项日志。现有离线回归、客户端一致性、变更覆盖率和静态检查通过。**仍不具备进入真实验证的条件**。

### 回归范围

- T005 的 `services/bff/tests/contract/test_my_data_schema.py` 验证六个唯一操作、仅 session、默认错误引用及 MyData 模型，逐路由对照 FastAPI 方法和 operationId。行为断言另见同目录 `test_my_data_search.py`、`test_my_data_stats.py`（owned）、`test_my_data_summary.py`（summary）和 `test_my_data_follow_{read,put,delete}.py`（follow）。GET 核实直接关系及独立索引三态，PUT、DELETE 当前只证明未授权、参数错误和 G4 拒写，回执模型校验不代表生产写成功。
- T006、T043、T055 分别核对 `services/bff/tests/unit/test_my_data_access.py`、`test_my_data_follow.py` 和 `test_my_data_runtime.py`。已有六操作拒绝审计、读取行数、未知关系、敏感字段排除、直接集合与索引冲突、授权超时、日志和低基数指标关联。G4 缺少成功写入与未知写结果的实际审计链路，仍需验证两主体隔离、超时后不重发、撤权和只读恢复。
- 042/006 旧路径核对 `test_shell_persona_integration.py`、`test_assets_search_contract.py` 及生成类型一致性。045 入口和恢复见 `my-data/__tests__/host.test.tsx`、`shell/settings/__tests__/JointSections.test.tsx`，047 只读同组见 `test_same_visible_group_and_personal_union` 和成员资产范围与分页分组。048 从 69be452 至联合基线的本区生产文件与对应测试无差异。联合日志为汇总输出，分组范围依据测试源码和前述定向结果，不据此推断逐例实测。
- 45d8ff4、2949142 为集成时重生成客户端的提交。只读解析核对 2949142 与 f2b0e8f 的 bff.yaml 内容相等，生成文件无差异。最终 tscheck 执行 openapi-typescript --check 通过。此次没有重写客户端。

### 联合结果和覆盖率

- bfffinal 为 1770 通过、28 未选、10 警告，pycorefinal 为 56 通过，以最终复跑替代 pycore 的退出码 4。web6 为 75 文件 651 项，ui5 为 4 文件 24 项。build6、uibuild、tsc6、ruff6、fmt6、pyright6（0 错误、1119 警告）、lint6 退出码均为 0。五区 *-final 离线 Chromium 均通过，my-data-final 两档为 1440 和 390。collect 仅收集 048 的 62 项，list6 仅列出 048 的 13 项，均无实测结论。clusterextra 列出的 28 项来自其他特性，不能从 bfffinal 的 28 未选推定 048 的集成用例已运行。
- 以仓库 tools.coverage_gate 的 read_lcov、read_python 读取 web6cov/lcov.info（前缀 apps/web）与 snapcov.json，再用 delta.json 按文件替换 adapters/om_my_data.py 和 app/my_data.py。对两基线到 f2b0e8f 的 Web、BFF 生产差异分别调用 changed_lines 和 check_diff 复算。snapbff、delta 是两次覆盖率采集，不与 bfffinal 相加。

|基线与范围|Web|BFF|合计|
|---|---:|---:|---:|
|main（cc488f1）联合|1691/1765|3053/3230|4744/4995（94.97%）|
|main（cc488f1）仅 048|229/231|724/766|953/997（95.59%）|
|9f492f5 联合|124/127|143/147|267/274（97.45%）|
|9f492f5 仅 048|28/28|32/33|60/61（98.36%）|

与本树 21c818c 定向报告相比，联合 048 报告少命中 `adapters/om_my_data.py:753` 的无效或已删除主体拒绝分支。保留联合结果，不拼入本地命中。上述范围均超过 80%，未替代全仓 CI。

### 尚缺门禁

按宪法及 `.github/workflows/ci.yml` 核对。components 日志显示组件和主题一致性通过，补丁检查沿用主协调报告的同工具、登记和锁定版本主树结果。未据此声明本树跑过补丁或完整 CI。全仓 make test 含真实依赖集成、cloud-scripts、完整 Python/Web/UI/脚本覆盖率、oasdiff 兼容性、镜像构建、SBOM、许可及漏洞扫描仍须正式证据。未执行离线交付、真实依赖、平台端到端或实际 CI。T056 保留未勾选，T057–T061 不提前放行。

## 第六轮 · 0991a13 · 关注操作的离线核验

前置脚本定位到本树 specs/048-my-data，需求清单 22/22。复查本区规格、原型、第五轮联合记录、ADR 0003 和对接约定。管理功能的架构补充没有授予 048 新的权限。依赖、公共装配、接口、生产能力清单和 CI 配置均未改。以下为新增结果，取代上轮“仅有只读 API 与 Web 替身”这一阶段性状态，生产仍受相同门禁约束。

|测试提交|观察到的失败|实现与复核|
|---|---|---|
|5878999|新增 27 例因缺少受信变更能力失败|f86c103 后关注契约与身份、关系分组共 55 例通过。|
|9a07c97|真实面板未接生成客户端，5 例缺失受权操作按钮|e8883dc 后 Web 6 文件 44 例通过。|
|b88dd39|摘要在撤权、未知 ViewBasic、直接关系缺失或冲突时错误返回原状态，4 例失败|d3fbb69 后明确撤权拒绝、资格不明不可用、关系冲突显示未知。|
|e77d44d|403、写后退出或切人、普通异常及取消遗漏，分组复现|d3fbb69 后与 runtime 合计 66 例通过。取消继续传播，审计 unknown。|
|4358f90|审批 UUID 缺失或非法仍接受，4 例失败。重新授权覆盖 ViewBasic 依据，2 例失败|b76d475 后关注全链路文件 49 例通过。|
|eaa188d|明确未配置被误报待核对，单例失败|88e71e9 后，未配置与连续变更后超时两例通过。明确撤去写能力时隐藏按钮，未知结果仍保留最后确认的星标，允许只读核对。|

### 边界和可复跑性

- 在仓库根使用 quickstart 的本树 PYTHONPATH。BFF 定向运行 `python -m pytest -q services/bff/tests/{contract,unit}/test_my_data*.py`，覆盖率参数沿用 R5 并替换为 048-r6。Web 在 apps/web 运行 `node_modules/.bin/vitest run src/features/my-data/__tests__ --maxWorkers=1`，覆盖率同样替换报告名。重测试使用同一把 flock 锁。只对基线 0991a13 及本区增量复核，不代替主协调全量。
- `test_my_data_follow_flow.py` 用 TestClient 或 ASGITransport 经真实路由、会话门禁、业务层和 045 公共审计，委托仅注入内存对象。另以 042 OmClient 和 httpx.MockTransport 核对本人交换、方法、UUID 字符串、空 DELETE、审批和断连。未直接调用审计函数制造正向证据。未接入真实 OM 写入，未申请凭据。生产 build_my_data 仍返回空 verified、无 FollowActions 的 OmReads，PUT 和 DELETE 在授权后拒绝，摘要不授予变更能力。
- 重新授权前检查原会话快照，授权后比对 OM 主体和原能力对象。只对 completed 且直接关系符合目标的操作确认，原始索引独立判定同步。已达目标只读确认。非拥有且已关注的表可在核权后读，取消仍拒绝。已发出而回执或后续核验不可确定时记 unknown，未知时不得自动重发。审批只返回已校验的标识和受控字段，不透传上游消息。审计原始主体、目标、结果及凭据排除均有路由断言。
- Web 从 045 面板默认使用现有生成客户端。表摘要必须明确允许、本人关系已知且无证明要求，才展示按钮。显式撤去端口的宿主仍只读。MyDataPanel.test.tsx 使用浏览器请求对象断言无正文、无代理参数、无证明头和 PUT → GET → DELETE 顺序。沿用已批准双标签、星标、同步提示、重新核对、失权清除和取消后回退设计。未执行预约脚本或将夹具结果用作真实验收。

### 第六轮任务与证据核对

逐项前置及未满足条件见 [19 项拆分](tasks.md#第六轮逐项拆分0991a13)。先前轮次中关于未覆盖正向审计与浏览器请求的说明保留为历史。

- T006、T041、T042 的离线测试编写完成。原 access 和 PUT、DELETE 分文件继续覆盖未获准路径，新增 test_my_data_follow_flow.py 同时验证两个方向。T010、T051 已覆盖同一路由入口、操作归属及结果审计，仍未验证生产委托。
- T040、T043 的无证明、错主体、裁剪、撤权、集合与异常测试不等于持有效证明的正例。T048、T049 的委托在内存传输中止步，非自有取消前拒绝，不能以登录连续性标记代签。T050 的 d27dd1c 用 27 条直接关系复核关键词、第二页、前缀漂移和删除，不足以证明生产索引完整、预算或延迟。
- FR-012 回归在 test_revocation_drops_summary_and_audits_denial 中验证 401、403、404 无 item、无审计行数且拒绝。test_summary_and_change_recheck 覆盖 ViewBasic 明确为假，test_summary_does_not_infer_authority_from_stale_index 覆盖未确认时 503。test_no_further_read_after_session_loss 覆盖退出、换人、非业务异常及取消，提交后不继续取数，不认定写失败或成功。c605271 提取回执投影并消除类型诊断。
- T052、T053、T054 由 TableFollow、MyDataPanel 和断网脚本核对。未签发证明，无法验证持证恢复。T056 仅计本区定向检查。T057、T058 尚未获准执行，T059 保留现场性能与交付检查，T060、T061 保持验收前置，未生成验收报告。

### 定向检查结果

- BFF 本区契约与单元在最终测试改动后串行复跑，335 项全部通过（40.24 秒）。三个生产模块覆盖 823/870 行。关注流程单文件 49 项通过，a0f8026 补强写前拒绝与无法核实的审计断言后单独复跑 7 项通过。Ruff 与格式检查通过。定向 Pyright 0 错误、173 警告，末次追加审计断言后复跑 Ruff、格式和本区测试，未再跑类型检查。
- Web 6 文件 46 项通过，行覆盖 241/244。ESLint、Prettier、Web tsc --noEmit 与 Vite 构建通过。00d0c3a 使用新构建执行 node tests/e2e/my-data.offline.mjs，1440 和 390 均通过。另起夹具场景只中止一次无正文 DELETE，切标签后人工点击一次 GET 返回 403，原面板消失。无证明头、无其它变更、无真实请求。
- tools/coverage_gate.py 使用 --base 0991a13 --python .venv/048-r6.json --lcov apps/web/coverage/048-r6.info，Web 12/13、BFF 113/118，合计 125/131（95.42%）。此基线只核验本轮改动。联合全量由主协调另行验证，以上检查未触及外部依赖或部署。

## 第七轮 · 9155e31 · 窗口准备

- T057 的 c55db9b 先复现 15 项资格预检缺失，558171a 后预约工具 26 项全部通过，Ruff 检查通过。按 042 默认域行为拆分逐类型用例。cluster 初始收集 62 项，拆分后 161 项，包括资格 3、C 拒绝 1、有序窗口 6、逐类型 144、同组 6、关注 1。三个领域选择器分别收集 50 项类型与同组检查。显式关闭预约和写授权时 161 项全部跳过。
- T058 的 Chromium 只收集 13 项，头像入口选择器收集 4 项。窗口命令、数据和恢复见 quickstart 第七轮。未访问集群，未读取任何现场凭据，以上均不计作现场通过。T056–T061 保持未完成。

## 第七轮 · 共享环境只读核验 · 2026-12-19

仅在主协调分配的两个演示账号窗口使用现有身份，独立浏览器上下文登录、登出。不改业务数据、Persona、默认领域或关注，不注入故障，不保存原始响应、会话、标识、截图或追踪。下列结果仅适用于观察到的同权范围。两个账号均在全部领域，工程师账号有活动 Persona，管理员账号没有。没有从织境角色推定 OM 管理员权限。

|部署与操作|工程师账号|管理员账号|解释|
|---|---|---|---|
|9155e31 资格与统计|可见，三项未知|可见，三项未知|不计作零，不计统计通过|
|9155e31 拥有混合与单表|503|503|未配置完整性证据，初始功能未通过|
|9155e31 关注混合与表|中断|中断|原实现将缺失证据误报为同步中|
|9155e31 标签和术语关注|不支持|不支持|无独立关注能力，不是空集证明|
|351cf88 含 37b2317 的拥有混合|2 页全部 200|5 页全部 200|每页沿用实际上一页前缀，结果无重复，末页结束|
|351cf88 表与列摘要|两项 200|两项 200|分别选取首个表与列，ID、FQN、父表引用匹配且无写权限|
|351cf88 独立表列表、统计|集合一致，数据库未知|集合一致，数据库未知|表集合与混合结果中表集合相同，拥有总数、表数均与去重表数一致。仅在全量核实只含表与列时成立|

### G1–G3 证据与边界

- 006 同会话 type-counts 正桶和首屏对照覆盖下表六类。两人各类检索都返回 200，total 与对应桶一致，首个摘要均为 200。初次按索引 ID 比较列时不一致。根据 om_search.project_hit 和 om_assets 的列分支，改用 FQN 加父表 ID 及父表 FQN 复核通过。只有表样本可从两份响应核对非空所有者引用。006 的全局结果不构成本人关系证明。
- 主协调提供同轮只读对照 compare、groups、index_matrix、mixed、verify_columns 和 relations 的脱敏结论。两主体实际 Group 的 nested 类型与 ID 约束和直接清单一致。本人委托表清单各自完整，两次表检索同序，命中的每张表均按 ID 读回归属。混合原始排序三元组全异，父表 UUID 与列 FQN 集合一致。24 索引两人各自检查均分片健康，只有表、列在拥有范围命中。无 Persona 探针不能替代活动 Persona。351cf88 通过真实会话逐次核对同一作用域；活动 Persona 也由 042 转发，离线用例同时检查请求头和切域拒绝。
- 生产逻辑依赖当次证据，未写入账号、样本总量或固定通过类型。一次最多 100 个表实体且清单无后续游标，单表结果最多 25，混合与纯列最多 200。所有者、删除标识、ID、父表、完整列集合、排序或精确分片有缺口则不放行。关键词需先验证完整无词集合，再核对检索子集。统计用无词独立请求，只有表及其列全部核实且没有其他类型才计拥有总数，列不另计。以上是临时核验预算，不代表 10000 窗口通过。单表场景外有其他类型、嵌套列、无样本、非空领域等均未普遍放行。
- 关注原探针中的表条件会按 F 为空生成 match_none，不能作为独立索引证据。63f2256 改用原始 followers 检索，需本人直接清单明确空、完整表清单逐表 followers 一致、原始索引精确零同时成立。混合还核对支持关注的全部目标，保留能力提示。数据库只在非空完整实体清单中逐个排除本人及团队、独立数据库索引精确零时确认。任一缺口不能推为零。未证明关注正例、生产写入或非自有表取消后核对。
- G1 尚缺第三主体、撤权、跨域及完整反例。G2 尚缺未命中类型的正反样本和领域例外。G3 尚缺大窗口、跨索引特殊情形与性能复核。G4 禁写，G5 联合套件、交付与验收待主协调核定。

### SC-003 逐类型记录

两个账号在上述观察范围的结果相同。未命中表示此次独立拥有查询没有合格样本，不证明类型无数据，也不证明可在生产开放。除表和列外均未通过 048 正样本验收。

|类型|006 首项与摘要|同权拥有检索|048 现场范围|
|---|---|---|---|
|table|匹配|有命中|混合、单表、摘要、表数通过，写关闭|
|tableColumn|匹配|有命中|混合分页与父表列摘要通过，不计数|
|storedProcedure|无正桶|未命中|无本人正样本|
|databaseSchema|匹配|未命中|无本人正样本|
|database|匹配|未命中|90c88cd 精确零计数，未验正例|
|chart|无正桶|未命中|无本人正样本|
|dashboard|无正桶|未命中|无本人正样本|
|dashboardDataModel|无正桶|未命中|无本人正样本|
|pipeline|无正桶|未命中|无本人正样本|
|topic|无正桶|未命中|无本人正样本|
|container|无正桶|未命中|无本人正样本|
|directory|无正桶|未命中|无本人正样本|
|file|无正桶|未命中|无本人正样本|
|spreadsheet|无正桶|未命中|无本人正样本|
|worksheet|无正桶|未命中|无本人正样本|
|searchIndex|无正桶|未命中|无本人正样本|
|mlmodel|无正桶|未命中|无本人正样本|
|dataProduct|无正桶|未命中|无本人正样本|
|metric|无正桶|未命中|无本人正样本|
|glossaryTerm|匹配|未命中|独立关注不支持|
|tag|匹配|未命中|独立关注不支持|
|apiCollection|无正桶|未命中|独立关注不支持|
|apiEndpoint|无正桶|未命中|无本人正样本|
|page|无正桶|未命中|无本人正样本|

### 90c88cd 复验

- 含 048 的 63f2256。两账号在真实浏览器内调用本人 BFF。统计三项均为整数，数据库为已核实的零。混合和表关注均为 200，end、无后页、无溢出、无记录。混合保留 3 项 unsupported，单表无提示项。未使用 match_none 证明关注为空，未回放录制结果。
- 两账号另从头像菜单进入真实 Web。工程师账号 1440 像素、活动 Persona，管理员账号 390 像素、无 Persona，均为全部领域。首项摘要可见，三项统计有值，面板宽度无溢出，没有关注变更按钮。点击下一页出现第 2 页和摘要，统计不变。切换关注出现暂无记录，原摘要和统计移除。两次检查每个独立会话均正常退出。
- 351cf88 覆盖完整混合翻页与摘要引用核对。90c88cd 复核三方空态、数据库零值及真实界面首页至第 2 页，没有将前版全页结果重复计为新版全量。未尝试更改任何业务数据、配置、领域、Persona 或关注，没有使用故障注入。两账号均有资格，不能替代 C 的拒绝检查。

### 第七轮本地红绿历史

|测试先行|失败现象|修复及复核|
|---|---|---|
|0e28be9、ec3e4b0|关注集合缺失误报 syncing，Web 范围不足误报通用失败。首次混合用例错误传 null，修正为省略字段后两例均复现|ee5ca3c，BFF 352、Web 47 项通过。仅运行单文件覆盖率不足，扩大到本区契约和单元整组后达标|
|66a02e0|完整同权清单无法获得表数|d09d6c5，12 项通过。首次类型检查直接调用内部脚本未正确加载类型库，改用项目入口后发现两处键类型诊断，在下一次适配器修改时补明确字符串检查|
|e3a0d44|默认混合检索缺少受核实页|51cc577，22 项通过，含排序、重复、类型、父表及漂移|
|e0482d8|活动 Persona 下总数未知|37b2317，23 项通过，含同头委托和切域后拒绝|
|34d33a6|混合和单表关注空态、数据库独立零及 Web 空态提示共四个正例失败|63f2256，40 项工厂测试及 Web 专项转绿|

本轮本区覆盖复跑需已激活项目 Python 环境和本树依赖。仅执行本区内存测试，不加载预约变量。

```bash
export PYTHONPATH="$PWD/services/bff/src:$PWD/packages/py-core/src:$PWD/services/bff/tests"
lock=/tmp/onto-phase2-b1-heavy.lock
flock "$lock" python -m pytest -q services/bff/tests/{unit,contract}/test_my_data*.py --cov=contexture_bff.app.my_data --cov=contexture_bff.adapters.om_my_data --cov=contexture_bff.api.my_data --cov-report=json:.venv/048-r7.json
(cd apps/web && flock "$lock" node_modules/.bin/vitest run src/features/my-data/__tests__ --maxWorkers=1 --coverage --coverage.include='src/features/my-data/**/*.{ts,tsx}' --coverage.reportsDirectory=coverage/048-r7)
cp apps/web/coverage/048-r7/lcov.info apps/web/coverage/048-r7.info
python tools/coverage_gate.py --base 9155e31 --python .venv/048-r7.json --lcov apps/web/coverage/048-r7.info
```

最终本区回归 BFF 契约和单元 392 通过，三个生产模块行覆盖 94.54%。Web 6 文件 48 通过，覆盖 244/247 行。按 9155e31 变更行 Web 3/3，BFF 150/162，合计 153/165（92.73%）。Web tsc、改动范围 ESLint、Prettier、Ruff 检查和格式均通过。定向 Pyright 0 错误、203 警告。仅为本区证据，未宣称全量 make lint、make test、make e2e、镜像或发布检查通过。

## 第八轮 · 本区配色回归 · 2026-12-19

依据联合原型 `specs/phase2-prototypes/batch-1/review.html`（e7298ff6）、048 分项原型和主仓 `test-results/phase2-batch1-colors-90c88cd.html`（b0ca423f）。沿用基线 a4170a7 的外壳，在本区选择器中使用 045 约定变量和回退色。联合原型另有资产选中底色、左侧标记、名称、星标及明细标签专色，分别取自 .picked、.picked b、.star、.key。没有修改原型、组件逻辑、权限或全局样式。

|实测点|基线构建|修复后|
|---|---|---|
|两标签切换前后|选中和未选同为 #295bc0，选中字重 400、底边 0px|选中 #245edc、600、同色实线 2px，未选 #627087、400、透明实线 2px。静止背景均透明|
|统计、搜索与提示|分隔线和输入边框共用 #dfe5ee，提示沿用正文色|统计边框 #e4e9f1，搜索和类型边框 #d9e0e9，聚焦 #6292ef。提示文字 #53627a、底色 #f5f7fb|
|资产及明细|已选行背景透明、无左侧标记，名称沿用外壳按钮色|底色 #f1f6ff、左侧 3px #2563eb、名称 #2056ca、星标 #df9313。明细标签 #5a6980、值 #172338|
|操作状态|悬停沿用外壳导航色，禁用透明度 0.5|未选标签和普通资产悬停 #edf1f7，主按钮悬停 #194bb7，禁用文字 #627087、透明底、透明度 0.56|

- b007db9 先提交红测。用 Chromium 的 getComputedStyle 读取两份原型与实际构建，在 1440 × 844 和 390 × 844 各发现 49 个属性差异，包含切换前后重复测量。c0407e8 重新构建后两宽度差异均为零。原有键盘切换、局部统计、列摘要、空状态、撤权清除、禁写和断连后只读核对断言保留并通过。
- 仅执行本区断网 Chromium、Vite 静态构建、ESLint、Prettier 与 git diff --check。浏览器禁用网络和服务工作线程，仅加载本地文件和内存响应，不启动服务。未合入 045 或访问 DOKS。联合构建和全量 Web 检查由主协调执行，不改变既有现场和手验门禁。

在已安装依赖的本树根目录复跑，任一步失败即停止。

```bash
set -e
(cd apps/web && flock /tmp/onto-phase2-b1-heavy.lock node_modules/.bin/vite build)
LD_LIBRARY_PATH=/tmp/ctx-preview/usr/lib/x86_64-linux-gnu node tests/e2e/my-data.offline.mjs
node_modules/.bin/eslint tests/e2e/my-data.offline.mjs
node_modules/.bin/prettier --check apps/web/src/features/my-data/my-data.css tests/e2e/my-data.offline.mjs
```
