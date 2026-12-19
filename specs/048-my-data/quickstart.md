# 048 验证指南

本轮仅离线评审。以下命令供契约获批、实现和隔离测试环境就绪后使用。禁止在真实客户数据上试写。独立环境须使用已锁定的身份、OM 与索引服务、测试会话和受控审计接收端。通过已批准的公开接口预置夹具并记录 ID、权限、关系、排序和预期集合。禁止用被测统计自身作为基准。

## 准备和运行

先将 DIFF_BASE 设置为实际实施前基线提交。在项目根目录使用 Python 3.12、uv、Node 22+、pnpm 11.20.0。先审 [契约](contracts/my-data.yaml)，在实施阶段合入主契约后执行生成。各层先针对新增用例观察并记录预期失败，再在实现后运行全量。

```bash
uv sync --all-packages --frozen
pnpm install --frozen-lockfile
pnpm --filter @contexture/ts-api generate
pnpm --filter @contexture/ts-api check
uv run pytest services/bff/tests/unit services/bff/tests/contract -k my_data
pnpm --filter @contexture/web test:coverage
pnpm --filter @contexture/ui test:coverage
make lint
make test
make coverage-check DIFF_BASE="$DIFF_BASE"
make e2e
```

确认执行报告包含 048 的真实依赖集成与 E2E。若跳过、依赖不可用或无样本则单列阻塞。离线可先打开 [原型](prototype/index.html#assets) 对照 [联合稿](../phase2-prototypes/batch-1/review.html#assets)，只比较流程和文案。

## V1 本人和容器

用有 Web 角色的 A（本人 ViewAll）、B（OM 管理员）、C（仅织境管理员，无本人资格）从头像和 #assets 进入。A、B 默认我的数据，逐层 Esc 后背景选择不变。C、资格未知、仅 Bearer、伪造 userId 或越权摘要不得返回受保护数据。切人、退登、撤权后重放旧请求，旧响应、历史和统计均不得显示。桌面与窄屏均验证键盘返回和可见错误。

## V2 归属、领域和列

A、B 各在全部、父域、子域分别打开两个标签，共 12 组。用本人独有、同名异 ID、两个团队共同拥有、祖先独有、无团队占位、他人关注、已删除、同名前缀兄弟域及失权样本，对照清单逐页比顺序和 ID，重复和误入均为零。

- 隔离一张共同拥有且本人关注的表及两列。列名和类型筛选能区分同末段路径，摘要核对父表，三项统计为 1、1、0。关注只出表，筛列为空。取消后关注为空且统计不变。
- 同一 Group 的域内表、域外 tag、无域 page、无域表及无权页面，与 047 同组混合结果比对。只含域内表和可见无域页，统计 2、1、0。纯 tag 才显示域外标签并提示口径，单查 page 保留无域页。清域后重新比对。

## V3 逐类型能力与筛选

按 [R7](research.md) 每行各记录版本和映射、测试 UUID、本人及团队正反例、关键词检索、选中摘要、领域、本人及他人关注、写入口、计数贡献和证据。明确标记通过、能力缺失、无权限、无样本、待验证或失败。可核实空集另记。验证多所有者、无描述、无泄露、非表 23 类和 047 写入口为零。去首尾空白后分别输入空、200、201 码点及特殊字符，叠加类型，检查超长清旧结果、快速切换响应乱序、清除和切标签重置。逐项注入未配置、空集、无匹配、加载失败、摘要失败、后页失败并重试。

## V4 窗口与完整统计

为两个标签各预置去重后 9,999、10,000、10,001 个有序合格项，同排序值跨页。逐页核对前缀及第 400 页末项，禁止请求 401，只有第三组显示超限提示。缩小条件能找到原窗口外唯一项。独立清点全部非列资产及表、数据库，第三组拥有统计含末项。翻页、搜索、类型、清除及关注操作前后差值为零。分别制造缺单桶、全部不可证、零有效分片、重复文档和近似总数，未知项不得报零或窗口值，其他可证项保留，重试恢复准确数量。

## V5 关注和核对

A、B 各自从表摘要关注，再到关注取消并重进。比对两次成功、一方操作不影响另一方及所有权。对关注和取消各延迟索引一次，核查同步提示、列表和选中、重新核对失败再成功，写请求始终一次。检查双击、ViewBasic 被收回、明确拒绝、超时已写与未写、审批中和读取失败，误报成功、重复行和旧状态回退均为零。检查审计主体、目标、动作、结果与 trace 可串联且不含敏感正文。

## V6 切域

两个标签各从后页带词、类型和选择发起切域，分别保存成功、保存失败、重载后失权，共六组。成功只恢复面板、标签、词和类型，新域首页重选。失败保留原域原页原选择。失权无旧内容。追加清域、普通菜单、身份变更和重放一次性意图，不能错误打开面板。逐项记录 [规格](spec.md) 三个故事全部场景和边界，恢复测试关系并清理隔离夹具，结果进入实施期 acceptance.md。

## 联审追加断言

1. 真实验证前先在离线测试逐操作断言 045 公共审计。读、写、拒绝、未知均核对受信主体、调用方、签名身份与令牌来源类别、租户、授权依据、实际目标及范围、结果与追踪关联。拒绝自报身份，审计中无凭据或核对证明。故事测试只证明该组，正式合并重生成后执行全套。
2. V4 制造第 25/26 项与第 9,999/10,000 项重复、跨索引窗口外重复、同分换序、插删漂移、错误前缀和分片超时。重算前缀并与独立清单比较。中断显示原因且只能从首页重查，保留仍获准的已核页，不显示正常末页或虚假空集。实测最末页前缀成本和全局唯一依据，无法保证则阻断 G3。
3. V5 在不同 BFF 副本重取两标签，取消后旧索引仍有表，新关注尚未进入 followers。验证完整 F 只返回符合条件项，F 裁剪、请求过大或索引缺表时不得报告同步完成。检查任意 UUID、无证明、错表、过期、跨域、换人、撤权均不透露范围外状态。无可信证明能力时验证非拥有表取消被前后端拒绝，保留未通过记录。能力核准后再测合法只读核对和完整闭环。
4. 仅在实施期保留分组与全量测试证据。完成所有自动化后按 T060 编写完整验收文档，随后按 T061 独立评审和负责人手验。

## B1-R4 定向离线复核

Web 六个测试文件位于 `apps/web/src/features/my-data/__tests__/`。从仓库根目录运行下列命令，重型项目共用同一把锁。使用现有离线依赖和本树 PYTHONPATH。覆盖率工具按 LCOV 文件上两级解析相对路径，保留报告原件。

```bash
export PYTHONPATH="$PWD/services/bff/src:$PWD/packages/py-core/src:$PWD/services/bff/tests"
lock=/tmp/onto-phase2-b1-heavy.lock
flock "$lock" python -m pytest -q services/bff/tests/{contract,unit}/test_my_data*.py \
  services/bff/tests/unit/test_{members_asset_pages,members_asset_scope,members_paging,settings_batch,settings_audit}.py \
  --cov=contexture_bff.api.my_data --cov=contexture_bff.app.my_data \
  --cov=contexture_bff.adapters.om_my_data --cov-report=json:.venv/048-r4.json
(cd apps/web && flock "$lock" node_modules/.bin/vitest run src/features/my-data/__tests__ \
  --maxWorkers=1 --coverage --coverage.include='src/features/my-data/**/*.{ts,tsx}' \
  --coverage.reportsDirectory=coverage/048-r4)
cp apps/web/coverage/048-r4/lcov.info apps/web/coverage/048-r4.info
python tools/coverage_gate.py --base c4f4f2a --python .venv/048-r4.json --lcov apps/web/coverage/048-r4.info
node_modules/.bin/playwright test --config tests/e2e/playwright.config.ts --list --project=chromium 'my-data-.*spec.ts'
```

仅针对本轮基线。正式门禁仍须使用实施前基线与完整报告。Playwright 命令只列用例。

### V5 预约与独立对账

- `my-data-follow.spec.ts` 默认跳过。经授权后才提供隔离标记 CTX_E2E_048 和 045 的 ADMIN、MEMBER 两个不同专用账号。只读用例要求 ADMIN 可见并拥有全部非表类型样本。CTX_E2E_048_GROUP_PATH 为 047 团队树逐层唯一显示名，以斜杠分隔，每层在首批可见。CTX_E2E_048_TABLE_FQN 是该组资产首批的目标全名。
- 写用例还要求独立核准 G4 与 CTX_E2E_048_G4=approved。标记只控制测试选择，不能开启生产能力。CTX_E2E_048_TABLE_ID 对应两人均拥有且初始都未关注的唯一可见表。每次写后夹具应令原索引滞后，第一次 GET 核对返回临时失败，再次 GET 已同步。测试不会设置故障、发起自动重写或请求任何范围外对象。成功闭环恢复双方初态，异常时暂停，由隔离夹具负责人按原始关系人工核查与恢复，未恢复不得验收。
- `python services/bff/tests/my_data_reconcile.py --follow < 脱敏记录.json` 仅读标准输入。字段见 `services/bff/tests/unit/test_my_data_reconcile.py` 的 follow_log。记录 A 关注、B 关注、A 取消、B 取消四个步骤。每步 writes 为该段全部写入的动作、主体和表标识。direct、following 分别从两人的直接关系与列表独立提取，counts 与 before 按总数、表、数据库排列。index 和 locked 分别记录滞后、读取失败、收敛时的原索引状态及按钮锁定情况。命令只检查独立记录间一致性，不读取凭据、不采集环境数据、不证明证据来源。禁止以测试样例充当现场结果。
