# 048 实施验证记录

起点 21c818c，联审 aaa903b，规格清单 22/22。仅本地离线。分组通过不能替代全套或真实验收。

|门禁|状态和所需证据|
|---|---|
|G1|待 045 交付公共审计与本人资格，核实委托、可见性和目录规则。当前分支没有该接入点。|
|G2|待 047 同组夹具联验和 OM 69b4f421 的 24 类映射、列和领域实际证据。|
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
