# 046 验证指南

第四轮开发限离线检查，使用文末定向命令。完整构建与真实环境命令保留给获准的集成窗口。对照 [规格](spec.md)、[接入约定](contracts/integration.md) 和 [门禁](plan.md)。门禁未通过时先验证安全拒绝，正向场景登记阻塞，不能计为验收通过。

## 准备与命令

在仓库根目录核实特性指针。实施时准备锁定工具链、Docker、Playwright 及独立测试环境，真实 Keycloak、OM 和 BFF 版本须匹配组件清单。仅用隔离租户中的人工夹具。记录原配置、预期 UUID、来源和身份矩阵，不输出凭证。每个场景独立初始化，结束后按授权恢复测试夹具，避免全局默认污染并行用例。

```bash
git branch --show-current
cat .specify/feature.json
uv sync --all-packages --frozen
pnpm install --frozen-lockfile
# 仅主协调在串行集成窗口合并契约后重生成
pnpm --filter @contexture/ts-api generate
pnpm --filter @contexture/ts-api check
uv run pytest services/bff/tests/unit services/bff/tests/contract -q
pnpm --filter @contexture/web test
pnpm --filter @contexture/web build
make lint
make test
pnpm --filter @contexture/web test:coverage
pnpm --filter @contexture/ui test:coverage
make coverage-check DIFF_BASE=ed6862a
```

先以契约验证失败测试确实失败，实施后上述检查须全部通过。若已整合其他分支，覆盖率基准换成实际 PR 合并基线。新增和修改代码行覆盖率至少 80%。下列命令仅在另行获准且已准备好隔离 kind-contexture 的情况下执行。真实集成不得用 OM 假服务代替。

```bash
uv run pytest -m cluster -o addopts="--import-mode=importlib" services/bff/tests/integration -k 'persona or shell' -q
make e2e
```

基础阶段只跑契约结构、客户端、授权与审计测试。各故事先确认新增行为测试失败再提交实现，按故事测试文件加既有回归复验。上列全套命令用于最终集成。G3 未过时默认变更正向场景标为阻塞，禁止将排除场景的结果记为全套通过。首次真实验证前，须先提交并转绿 045 公共审计接入测试，覆盖读、写、拒绝、受信主体、调用方、令牌来源类别、授权依据、目标范围、结果、trace_id 和敏感信息排除。

## 独立场景

1. **V1 身份**。以双管理员、仅 OM 管理员、仅织境管理员（分别有无本人 ViewAll）、普通成员、已撤权会话进入设置、#personas 和详情，直接请求七项新操作。仅前两类能管理，独立导航仅织境管理员，管理详情预选仅双管理员。无 ViewAll 的仅织境管理员不加载个人数据。各路由无会话、仅 Bearer 均 401，伪造标头不得改变身份。撤权和切人后旧响应不得显示。042 原认证与普通成员持有项切换不变。
2. **V2 目录**。先用忽略 offset、只认 after 的契约夹具复现 042 重复首批，再对真实稳定集合 100、101、200、201 项分别核管理和导航 UUID 差集与重复数均为零。改变资产领域、只持有一项，结果仍按对应权限。检查固定名、显示名、仅描述、无匹配、首尾空白和英文大小写。首页与末页同名，含回退到固定名，过滤后仍在 FR-004 各处正确消歧。注入重复游标、空中间页带后续游标、缺页与超时，验证沿有效游标继续或提示不完整并重试，无假空结果。记录批次、延迟和内存。
3. **V3 新建与资料**。在空页、过滤页及权限变化后核实两个创建信号的三种合法组合，缺证不放行。绕过 UI 提交仍须拒绝，禁止静默忽略成员。仅名称、带初始成员、重复名称并发、空白、双冒号、英文双引号、大于号、控制字符、两类名称 128/129 字符分别验证。有效创建进入详情，失败无残留。只改显示名或描述、清空、取消，重新读取固定名、名单、默认不变。未知字段及篡改固定名被拒。验证同一目标旧版本不能覆盖新资料。
4. **V4 成员**。分别预置直接、仅团队、二者皆有、均无四类用户。从 046 与 047 打开同一详情比对授权内容，来源团队可辨。多页搜索增删，检查未选关系不变，重叠移除直接后仍由团队持有。以唯一直接 UUID 核人数，完整空为零，关系缺页为不可用。甲乙从同一版本增删，互换先后并让两个请求都通过初读后同时写。仅一个提交可成功，另一项 409，读回无副作用，重新加载、选择和确认后两项均正确。复测用户侧变更和同版本合并。联合 043、044、047，以普通用户对照唯一授予团队、重叠直接来源、另一团队来源，交叉有无本人默认及系统默认。记录离组前、刷新、044 重登同步后 047 来源、042 持有与旧项切换、本人委托下 OM /v1/personas/{id}/context 与 /v1/personas/me/context 的授权结果及实际对象。浏览器仅经 BFF，底座核对由获准的集成测试完成。最后来源失效后旧项不可切换，残留默认不得恢复资格。保留其他来源时仍持有。若上下文仍可访问失效目标，记录差异并阻塞撤权验收，禁止通过清默认或改 043 规则规避。
5. **V5 默认**。独立检查设置、替换、取消后默认数为 1、1、0。按故事 4 第 8、9 项覆盖 A→C 与 A→B、空→C 与空→B、取消 A 与替换或取消 A、重确认期间再次变化。旧确认均 409，展示最新值，过期取消不切换为设置。并发修改当前默认项资料和名单不能清除新默认。个人原为空或 A 时主动选择系统 B，仅提示已切换，个人默认未设置。替换或取消系统默认后分别刷新、重登，以本人新读到的有效 B 或 FR-009 顺序重判。覆盖失去持有、单项、多项、无项、个人保存失败和读取失败，不恢复旧 A。
6. **V6 导航**。两入口分别核本人有权和拒绝，预选失效禁止改到首项。移动、排序、更多、隐藏、恢复默认和取消逐项验证。空组、未知项不抵消全隐藏。保存后重读，比较其他字段、未知项位置和其他职能不变。本人当前项立即生效，他人重进读取。无文档与读取失败分别呈现。按 042 SC-004 记录从打开头像菜单至完成切换的点击次数（≤3）及切换完成至新侧栏可见的时间（≤2 秒），超限失败。验证窄屏、Esc、焦点恢复及 042 首次选择、头像切换和侧栏回归。
7. **V7 异常与证据**。逐项注入 403、404、409、422、依赖失败、超时、已写但读回失败、审批与异步，保留有权的可修正草稿，无自动重发。逐次比对 trace_id、操作者、对象、动作及结果，完整率 100%，敏感信息、误报成功和假数据均为零。

## 写入能力证明

契约测试验证 045 request_versioned 读取同一实体，request_write_if_match 只使用由本人可信版本生成的 `W/"<version>"`。1 对应 1.0，1.25 不截断。GET 强标签投影变化不应误拒。缺版本、跨实体、星号、猜测值、请求头注入不能触发无条件写。确认 OM 412 转 409，无条件能力时返回 503。

真实依赖中逐条对照条件传递到持久化的源码和测试证据，比较修改前后版本、完整关系和全局默认。制造条件失败和中途错误，验证事务回滚、延迟审批与多实例交错。只能观察到一次正确读回、无法证明所有写者受保护或出现版本不变均不足以放行。G3 必须有跨记录条件，单实体通过不能替代。最终在 acceptance.md 登记各项证据、未通过原因、遗留风险和负责人手验。

## 第四轮离线复验

测试已迁移到字面目录 `apps/web/src/features/personas/__tests__`。下列命令以本树锁定依赖为准。专项 T060 用例在 c4f4f2a 上预期复现三处失败，待 045 修复后须全部转绿。

```bash
export PYTHONPATH="$PWD/services/bff/src:$PWD/packages/py-core/src:$PWD/services/bff/tests:$PWD"
PY=/root/src/OntoContexture/.venv/bin/python
T=services/bff/tests
F=specs/046-personas
LOCK=/tmp/onto-phase2-b1-heavy.lock
"$PY" "$F/check_web_paths.py"
(cd apps/web && flock "$LOCK" node_modules/.bin/vitest run --maxWorkers=1 --testTimeout=15000 \
  src/features/personas/__tests__ src/features/members/__tests__/MemberDirectory.test.tsx \
  src/shell/settings/__tests__/JointSections.test.tsx src/__tests__/shell-{nav-editor,persona}.test.tsx \
  --coverage --coverage.include='src/features/personas/*.{ts,tsx}' --coverage.reportsDirectory=/tmp/046r4cov)
flock "$LOCK" "$PY" -m pytest -q "$T"/unit/test_persona_*.py "$T"/contract/test_persona*.py \
  "$T"/unit/test_shell_persona*.py "$T"/unit/test_settings_persona.py "$T"/unit/test_navigation_*.py \
  "$T"/contract/test_shell_contract.py --cov=contexture_bff.api.personas --cov=contexture_bff.app.personas \
  --cov=contexture_bff.adapters.om_personas --cov-report=term-missing --cov-report=json:/tmp/046r4.json
git diff -U0 --no-color c4f4f2a HEAD | "$PY" "$F/check_changed_lines.py" /tmp/046r4.json /tmp/046r4cov/lcov.info
"$PY" -m pytest --collect-only --no-cov -q -m cluster "$T"/integration/test_persona_*.py
"$PY" -m pytest --no-cov -q "$F/probe_navigation.py"
```

### 隔离夹具要求

V3–V5 真实依赖测试只能在另行批准的隔离窗口运行。未提供安全测试构建、G1 范围核准及相应受保护能力时，保持关闭。上方 cluster 实跑命令也受此限制。当前仓库没有可用的双管理员隔离夹具。仅收集不执行，禁止在常规集群试跑。测试不提供开启写入的开关。

授权测试运行器需以独立 pytest 插件按每个参数场景提供 `persona_lab` 夹具，返回 `services/bff/tests/persona_probe.py` 的 Lab，负责完整隔离、授权以及 finally 清理和复查。first、second 为同租户不同主体的已认证 BFF httpx.Client，各自有独立会话及防伪造配置。observer 为能完整读目标范围的本人委托 OM 只读 client，base_url 止于 /v1/。禁止向输出或 pytest 参数传凭据。所有客户端限制为隔离目标，禁重试和重定向。targets 是三个独立 Persona UUID，首项为原系统默认，empty 用例须无默认。add 和 remove 为两个有效普通用户 UUID，原直接关系含 remove、不含 add。

stage 由获准的运行器实现，不能空操作。confirm-isolation-and-authorization 校验构建与租户隔离、身份和授权范围。delay-first 与 approve-and-wait-for-stale-rejection 控制第一项审批并核实过期拒绝。remove-via-user-and-wait 触发授权的用户侧移除。enter-version-merge-window、verify-version-merge-path 必须核实实际版本合并路径。fail-after-first-persistence-step 与 verify-injection-and-wait-for-rollback 必须核实真实故障点、事务结束、历史及关系无残留。任一阶段缺证直接阻塞。竞态启动屏障只同步客户端，须另附同一次运行两请求均通过初读、条件进入存储层及提交顺序的证据。不得把 HTTP 状态或重读单独作为准入证明。
