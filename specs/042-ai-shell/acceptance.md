# 042 AI 视图外壳与信息架构：验收文档（草稿）

**状态**：有条件合入（负责人决定，2026-12-17）。第 3 节 1–4、7、11、12 步已在云端开发模式下由负责人验收通过。集群窗口在 042+044 合起来的版本（7449189）上：044 登录的联合检查通过；工具箱内 `make test`（含需要 Docker 的集成测试与真实 PostgreSQL 迁移测试）全部通过；`make cloud-e2e` 整体通过（含按 042 重写的 T055）；044 的 cluster 测试通过；部署后快照比对通过。第 5、6、8、9 步本轮**未验收**：engineer1 当时只持有一个 Persona（“数据工程师”没有建成），导航定制也没有保存（负责人 2026-12-17 确认，此前“全部通过”为转达有误）；其中首次选择、切换 Persona、管理员定制后成员生效已由 T055 在集群上自动化覆盖，负责人手动验收待补。合入后跟进项：第 3 节 5、6、8、9（手动验收）、第 3 节 10（US4）、第 3 节 13 与第 5 节（005 回归）、T054（未编写）。以上跟进项完成前 042 不视为完成，见第 9 节。
负责人手动验收通过后，才可视为完成。

- 分支：`042-ai-shell`（本地提交，未推送），起始提交 `2acd1fa`。
- 依据：[spec.md](spec.md)、[om-parity.md](om-parity.md)、[quickstart.md](quickstart.md)、[contracts/openapi.yaml](contracts/openapi.yaml)、
  [contracts/om-client-rules.md](contracts/om-client-rules.md)；确认原型 `dd839fa`。
- 断言以测试夹具与真实环境（044 建立的 Persona、团队与领域）的数据为准，不使用原型中的示例名称与数字。

## 1. 前置条件与数据准备

| 项 | 要求 | 当前状态 |
| --- | --- | --- |
| 044 两页登录适配 | 044 完成 Keycloak Organizations 两页登录的适配，e2e 能自动登录 | 已完成（044 合入，集群窗口 2026-12-17 e2e 自动登录通过） |
| 044 夹具 F1–F6 | 双 Persona（经两个岗位团队继承）且无默认的用户；单 Persona 用户；无 Persona 用户；至少两个顶层领域，其中一个有子领域，并有同名前缀的兄弟领域；无领域资产（F6） | **未落地**。T055 改用自建夹具（见第 6 节）；T054 仍依赖 |
| 云端集群窗口 | DOKS 云端环境（OM 2.1.1 + Keycloak + PostgreSQL），由主协调会话预约 | 2026-12-17 执行（7449189） |
| 042 部署 | BFF 迁移 `0002_shell_state` 已执行；Web 与 BFF 为本分支构建 | 已部署（bff/web `ws-74491890799d`，迁移 0002） |
| 测试账号 | 织境管理员（realm 角色 `admin`，044 的平台管理员通常不持有 Persona）、上述三类业务用户 | 由 044 提供 |

本地自检命令（不依赖集群）：

```bash
uv sync --all-packages
corepack pnpm install
uv run pytest services/bff/tests/unit services/bff/tests/contract -q
corepack pnpm --filter @contexture/ts-api check
corepack pnpm --filter @contexture/web test
make lint
```

## 2. 云端环境与测试账号风险

- 领域选择会写入用户在 OM 中的 `defaultDomain`，Persona 选择会写入 `defaultPersona`，二者对 OM 自身界面同样生效。验收后应把测试账号恢复为验收前的值。
  验收前先记录 OM `GET /v1/users/loggedInUser?fields=defaultPersona,defaultDomain` 的结果。
- Persona 侧栏定制写入 OM docStore 的 `persona.<fqn>` 文档，OM 的 AI 模式也读取同一文档。验收用的 Persona 应选 044 测试 Persona，不要改动其他团队正在使用的 Persona。
- 只做读取核对时，对集群只发 GET；不改动 OM 全局配置与 Persona 定义；不读取 Kubernetes Secret 中的客户端密钥。
- 两页登录（Organizations）为 2026-12-16 手动开启，e2e 在 044 适配前可能无法自动登录。

预计用时：手动走查约 60 分钟。集群集成与 e2e 自动化约 30 分钟，与 044 共用一次集群窗口。

## 3. 逐步操作与预期结果（对应 quickstart §4）

| 步 | 操作 | 预期 | 对应 |
| --- | --- | --- | --- |
| 1 | 以管理员登录 | 没有全局顶栏；五个一级模块依次为首页、探索、连接、治理、上下文中心；顶部“新对话”“最近会话”标“未开放” | US1，FR-001–FR-010、FR-016，SC-009 |
| 2 | 依次打开 FR-011 表中每个地址；打开 `/approvals`；打开不存在的地址 | 页面与选中态正确；`/approvals` 替换为 `/inbox/tasks`；不存在的地址显示带外壳的“页面不存在”，可“返回首页”“去探索” | US1，FR-011–FR-014，SC-001、SC-011 |
| 3 | 点“治理”；收起二级栏，点“指标”图标；点二级图标条顶部的展开按钮，再收起后点主栏“治理”；点“首页”；收起主栏后点“探索”；进入上下文中心后后退 | 主栏图标条没有展开按钮，二级图标条顶部有展开按钮且图标从上到下排列；点“指标”只切换页面、二级栏仍为图标条；点展开按钮或主栏“治理”展开二级栏、主栏不展开；点“首页”“探索”主栏展开；打开二级栏时一级图标位置不变；后退后二级栏重新展开 | FR-003、FR-007、FR-015（2026-12-17 修订），SC-011 |
| 4 | 把窗口缩窄到 850px 以下，再恢复 | 窄屏时两栏均为图标条，路由与选中项不变；恢复后按普通布局初始化 | FR-015 |
| 5 | 以双 Persona、无默认值的用户首次登录 | 弹出“选择你的 Persona”，Esc 与点击外部不关闭；点“稍后”后本会话不再弹出，重新登录再弹出 | US2，FR-032、FR-034，SC-003 |
| 6 | 在用户菜单 → 当前 Persona 中切换 | 3 次点击以内完成，2 秒内侧栏按新 Persona 显示；提示“已切换到 …，侧栏已按该 Persona 更新；已保存为默认 Persona”。所选为系统默认且原无默认值时，不提示“已保存” | US2，FR-033、FR-035，SC-004 |
| 7 | 用户菜单 → 当前领域 → 选择领域 → 应用；再选“全部领域” | 页面重新加载；用户卡片显示领域名；探索结果只含该领域及其子域；清除后恢复 | US2，FR-037、FR-038、FR-058，SC-005、SC-006 |
| 8 | 管理员：设置 → Persona 导航。选 044 测试 Persona，隐藏“连接”，把“治理”移入“更多”，保存；再把全部项隐藏 | Persona 下拉列出 OM 中的全部 Persona；保存后提示已保存，成员下次进入时生效；全部隐藏时保存不可用，并提示“至少保留一个可见的导航项” | US3，FR-043–FR-045，SC-008、SC-012 |
| 9 | 以该 Persona 的成员登录 | 侧栏按定制显示，“更多”在保存的位置；当前页属于“更多”中的模块时，“更多”为选中态 | US3，FR-042 |
| 10 | 检查个人空间按钮；在 OM 中制造 0、3、超过 99 项未结待办 | 徽标与 OM 一致，超过 99 显示 99+；有待办时点击进入 `/inbox/tasks`；个人空间页只有“待办”标签，显示“待办尚未开放”与当前未结待办数 | US4，FR-050–FR-052，SC-007 |
| 11 | 进入治理、上下文中心的每个二级项 | 各项标“未开放”，可点击进入“<页面名>尚未开放”；上下文中心下方有快捷操作（点击后提示尚未开放）、最近查看、收藏 | US5，FR-017–FR-025 |
| 12 | 回归：探索页与连接页 | 006 的搜索框在探索页自身页头，浏览树在探索页左侧；005 数据源管理在“连接”下正常 | SC-001 |
| 13 | 005 回归（选定领域后，逐行按 spec FR-058 补充表核对） | 见第 5 节 | FR-058 |

## 4. 与用户故事和成功标准的对应

| 成功标准 | 自动化覆盖（本地） | 需云端或手动 |
| --- | --- | --- |
| SC-001 004/005/006 深链与页面不变 | `shell-routes`、`shell-pages`、`navigation`、`assets-*`、`sources-*` 组件测试 | e2e 回归 `assets.spec.ts`、`sources.spec.ts`（T055） |
| SC-002 一次会话初始化，定制只读一次 | `test_navigation_apply`（docStore 只读 1 次）、`shell-pages`（请求列表） | — |
| SC-003 首次选择出现率 | `test_shell_persona_resolution`、`shell-persona` | 三类真实用户（T054） |
| SC-004 3 次点击、2 秒内 | `shell-persona`（点击次数、加载状态） | 计时（T055） |
| SC-005 新会话保持 Persona 与领域 | `test_shell_persona_switch`、`test_shell_domain`（写入与读回） | 新 Cookie 会话核对（T054） |
| SC-006 Persona 头与领域过滤 | `test_om_client_rules`、`test_shell_scope`、`test_shell_scope_005` | 与直接调用 OM 的 ID 集合一致（T054） |
| SC-007 待办数一致 | `test_shell_task_count`、`shell-inbox` | 0、3、>99 实测（T054） |
| SC-008 定制 1 分钟内完成 | `shell-nav-editor`、`test_navigation_merge` | 计时与成员生效（T055） |
| SC-009 无顶栏、对比度 ≥ 4.5:1 | `shell-layout`、`shell-contrast` | 目视 |
| SC-010 文案拆分 | `i18n-split` | — |
| SC-011 折叠联动与 11 个二级入口 | `shell-collapse`、`shell-routes`、`shell-modules` | e2e 1280 / 768 视口（T055） |
| SC-012 框架联动、“更多”往返、岗位变化 | `test_navigation_merge`、`shell-nav-editor`、`shell-persona` | 岗位变化记录持有来源（T054）、联动表（T055） |

逐条 OM 对照与测试文件见 [om-parity.md](om-parity.md) 第 2 节（2.7 为回填说明）。

## 5. 005 回归项（FR-058 补充表，负责人确认 2026-12-16）

用户选定领域后，按 spec FR-058 补充表逐行核对 005 页面。缩小列表的是 OM 服务端，依据用户已保存的默认领域，见 research R8a：

| 页面或接口 | 预期 |
| --- | --- |
| 连接页数据源列表 | 只列属于该领域或其子域的数据源；没有领域的数据源不显示 |
| 数据源详情、编辑、测试连接、触发运行、运行记录与日志 | 不缩小；按地址可打开不属于该领域的数据源 |
| 表数、字段数和子项计数 | 数据源属于该领域时完整计数；不属于时只计自身属于该领域的库、Schema 与表（通常为 0） |
| 目录详情（库、Schema、表） | 不缩小 |
| 治理选项：负责人与团队 | 不缩小 |
| 治理选项：分类与标签 | 保留无领域项与系统提供项 |
| 治理选项：数据产品、术语 | 只列属于该领域的项 |

**已知表现**：`ctx031-mes` 与 `devtest-*` 只在表级设置了领域，服务本身没有领域。用户选定任一领域后，它们不出现在连接页列表中，但按地址仍可打开。
这是预期结果，不是缺陷。无领域资产（044 夹具 F6）分两条断言：列表路径由 OM 服务端排除；搜索路径由 om-client-rules 第 3 节第 7 行（普通搜索）排除。

## 6. 开发方已执行的自动化验证（2026-12-17 同步 main 后重跑，开发机，无 Docker）

同步 main（合并提交 `abf248e`，含 044 PR #5 与 vite 8.3.7 PR #6）并把 bff.yaml 顺延到 0.5.0（`75e05b3` 红 → `a3c928f` 绿）之后，在 `a3c928f` 上重跑：

| 检查 | 命令 | 结果 |
| --- | --- | --- |
| Python 静态检查 | `uv run ruff check .`、`uv run ruff format --check .` | 通过 |
| 类型检查 | `uv run pyright`（全仓） | 0 errors |
| 前端静态检查 | `corepack pnpm lint`（eslint + prettier） | 通过 |
| TypeScript | `corepack pnpm --filter @contexture/web exec tsc --noEmit` | 通过 |
| BFF 单元与契约 | `uv run pytest services/bff/tests/unit services/bff/tests/contract` | 626 passed，0 failed |
| 全仓 Python（`make test` 等价） | `uv run pytest --cov --cov-report=json:coverage.json` | 873 passed，0 failed；36 errors，均为需要 Docker 的集成测试（`deploy/components/keycloak/tests/test_realm.py` 10、`services/bff/tests/integration/test_auth_flow.py` 18、`services/bff/tests/integration/test_session_shell_store.py` 3、`testdata/tests/integration/*` 5），在测试准备阶段报错 |
| Web | `corepack pnpm --filter @contexture/web test:coverage` | 39 files / 305 passed；语句覆盖率 92.6% |
| UI 包 | `corepack pnpm --filter @contexture/ui test:coverage` | 4 files / 24 passed（042 未修改 `packages/ui`） |
| 契约生成 | `corepack pnpm --filter @contexture/ts-api check` | 通过（bff.yaml 0.5.0；重新生成的 `bff.d.ts` 与合并结果一致） |
| 渲染对比 | `tools/cloud/tests/render-compare.sh` | local、lite 与基线一致；cloud 断言通过。042 不改渲染结果，未更新基线 |
| 变更行覆盖率（宪法 ≥ 80%） | `uv run python -m tools.coverage_gate --base 2acd1fa --python coverage.json --lcov apps/web/coverage/lcov.info --lcov packages/ui/coverage/lcov.info` | **1247/1283（97.19%）** |

提交顺序保持测试在前：每个阶段先提交 Red，再提交 Green（US1 `5cb009a`→`91dc470`，US2 `496566b`→`ff1d4d3`，US3 `a266a5d`→`ebc2763`，
US3 修正 `189c4b5`→`274d61e`，US4 `d0be79d`→`4db34eb`，US5 `7b7d77a`→`2f487ed`）。

### 集群窗口（2026-12-17，集群 7449189（bff/web `ws-74491890799d`，迁移 0002，含 044））

| 检查 | 命令 | 结果 |
| --- | --- | --- |
| 全量测试（含 Docker 集成与真实 PostgreSQL） | `make cloud-test` | 909 passed；`test_session_shell_store.py` 3 passed；Web 39 files、UI 4 files 通过；变更行覆盖率 1250/1283（97.43%） |
| 044 身份同步 cluster 测试 | `pytest -m cluster services/bff/tests/integration/test_identity_sync_cluster.py` | 首次 1 passed、1 failed：集群上的 Keycloak 导入仍是 044 之前的版本，缺 groups 映射器（审计原因 `groups_claim_missing`）。主协调会话在 main aacacf0 上执行 `tools/cloud/deploy.sh` 同步导入（Job `keycloak-import-cade7771`，bff/web 不变）后重跑：**2 passed** |
| 端到端 | `make cloud-e2e` | **通过**（最终一轮）：Python 端到端 16 passed；浏览器端到端 38 passed、1 skipped（T078 性能用例按设计跳过），含 T055 的 8 个用例和两条 `@om-down` 用例；006 SC-003 搜索 p95 1223 ms。`pnpm e2e:ui` 失败不计：030 已知限制 A1（工具箱中启动本地 Vite，localhost 拿不到云端会话），044 同样记录。修订过程中前几轮的失败：T055 夹具 Persona 字段格式、选择器歧义（已修）；“OM 不可用”与其他用例并行造成的连接失败（改为最后单独运行后消失）；006 SC-003 搜索 p95 一次 2111 ms 超过 2 秒，同一代码的前后两轮为 1372 ms、1223 ms，判断为并行负载波动，未放宽阈值 |
| 部署后快照（OM） | `make cloud-om-inventory` 导出并与部署前（09:37Z）比对 | 241 条，缺失 0、变化 0、新增 0，结论“通过” |
| 部署后快照（realm） | 044 的 `e5b_realm_snapshot_readonly.py`、`t039_realm_members_readonly.py` | 两份快照与部署前均无差异。快照只记录客户端与 scope 名称，不含协议映射器；另行只读核对：`contexture-bff` 客户端的 `groups-full-path`（oidc-group-membership-mapper）已存在，来源为主协调会话恢复稳定版 90d61a6 时退掉、本次同步恢复 |

e2e 修订（T055 与回归，只改测试，不改产品行为）：

- **首次选择框**：登录辅助在“选择你的 Persona”出现时点“稍后”（只记在本会话，不写 OM），使依赖外壳的用例不受测试账号 Persona 状态影响；专门验证首次选择的用例不点“稍后”。
- **T055 夹具**：044 的 F1–F6 夹具未落地，`tests/e2e/shell_fixtures.py` 自建专用用户 `t042-e2e-member` 与 Persona `t042-e2e-a`、`t042-e2e-b`（无默认、无定制），结束时按精确名称撤除；不使用、不修改 engineer1 等既有账号。
- **T055 覆盖**：1280 与 768 视口的 FR-011 深链与选中态、FR-012 前进后退、FR-014 404；FR-013 模块切换不重新初始化；框架联动表“双图标条”“空间不足”两行；首次选择、“稍后”、切换 Persona（SC-004：3 次点击、2 秒内）与新会话保持（SC-005）；领域应用与新会话保持；管理员定制（隐藏“连接”、“治理”移入“更多”）后成员生效、“更多”顺序重新加载后一致（SC-008、SC-012 的“更多”部分）。框架联动表的“稍后与保存失败”“岗位变化”“搜索”“扩展”四行需要 T054 的真实 OM 夹具或测试配置，不在 e2e 覆盖。
- **外壳变化导致的过时断言**：“退出”移入用户菜单；OM 不可用时刷新显示整页“暂时无法加载工作空间”（不在 main 内）；连接页不再显示浏览树与“目录”抽屉（plan.md、research.md），sources US1、US3 改为经“探索”核对浏览树；二级栏宽度用例改为探索页的“调整浏览栏宽度”。
- **并行干扰**：assets 与 sources 的“OM 不可用”用例会把 OM 缩容到 0，与其他文件并行时让其他用例及其清理连不上 OM。两条用例打 `@om-down` 标签，在其余用例全部结束后依次单独运行（`playwright.config.ts` 的依赖项目）。

### 待验收执行（本轮未执行，没有用假实现替代）

| 项 | 内容 | 前置条件 |
| --- | --- | --- |
| T054 集群集成 | `services/bff/tests/integration/test_shell_cluster.py`（`-m cluster`）：SC-003、SC-005、SC-006、SC-007、SC-012 与 005 回归的真实 OM 核对 | 044 两页登录适配完成；F1–F6 夹具落地；主协调会话排定集群窗口 |
| 非管理员写定制的实际结果 | 非管理员直接以本人身份写 OM docStore 时 OM 的实际响应（om-parity 2.3“定制入口与权限”【推断】） | 同 T054 |

## 7. 已知限制

1. **领域并入 aggregate 与 entityTypeCounts**（research R8）：OM 界面对 `/search/aggregate`、`/search/entityTypeCounts` 只追加服务端不识别的 `domain` 参数。织境把领域条件并入查询，使 006 的筛选计数与结果在同一领域范围内一致。这与 OM 界面的计数不同，属于有意的改写。
2. **领域选择器规模**（research R13）：选择器一次读取全部领域层级（每页 100 条，分页取完），在浏览器内搜索。超过 500 个领域时应改为服务端搜索。
3. **系统默认 Persona 的已知代价**（FR-036）：OM 返回值不区分“本人设定”与“系统回落”。选择系统默认 Persona 时一律视为“未保存为默认”（`notSavedReason: not_persisted`）。原本没有本人默认值的用户，在新登录会话中仍会再次被询问。
4. **残留默认值（P2）**：用户离开提供某 Persona 的团队后，织境按 FR-031 重新判定，但不清理 OM 中的 `defaultPersona`，OM 自身界面仍可能使用它。
5. **非管理员写定制的权限**：BFF 只允许织境管理员保存（`shell.admin_required`）。OM 对 docStore 的实际写权限有待 T054 实测，结论回填本节。
6. **应用领域后去掉的分页参数**（FR-038，research R5a）：织境地址中目前没有分页参数，`PAGING_PARAMS` 为空表，应用领域后按原地址（含其余查询参数）整页重新加载。后续特性引入分页参数时登记到该表。
7. **单实体详情不附加领域**（FR-058）：这是织境的取舍。OM 前端几乎对所有 GET 都附加领域参数。
8. **编辑器 Persona 列表**：列出 OM 中的全部 Persona（新增 `GET /bff/v1/shell/personas`，仅管理员）。首版曾只列本人持有的 Persona，经主协调会话复核后修正。
9. **测试环境说明**：
   - 031 的契约测试原先断言 bff.yaml 版本号等于 0.3.1，已放宽为不低于 0.3.1，只增不改。044 先合入，占用 0.4.0，其版本测试已放宽为不低于 0.4.0；042 顺延为 0.5.0（主协调会话 2026-12-17）。
   - 同步 main 时，044 加在 `zh-CN.ts` 的 `failure.not_member` 文案已迁入 `zh-CN/session.ts`，内容不变；登录失败页由 044 负责，042 未修改。
   - 本地 vitest 转换缓存（工作树根目录的 `node_modules/.vitest-cache`）曾保留旧的 `import.meta.glob` 结果，导致误报，删除缓存后恢复。
   - 外壳会话的查询键为 `["session","shell",用户]`：SessionProvider 换用户时只保留以 `session` 开头的查询。SessionProvider 本身未修改。

## 8. SC-009 菜单区文字对比度（按 `shell.css` 实际取值计算，WCAG 相对亮度）

D11 于 2026-12-17 由负责人云端验证后修订：浅灰底 `--ctx-background` 上两块白色悬浮区域（菜单区、内容区）；菜单区内一级菜单整列浅灰底，二级栏白底。

一级菜单（展开与图标条）：

| 前景 | 浅灰底 `#f2f4f7` | 悬停 `#e5e9ef` | 选中 `#e2eafc` |
| --- | --- | --- | --- |
| 品牌名、用户名 `#172338` | 14.29 | 12.92 | 13.05 |
| 导航文字 `#344054` | 9.49 | 8.59 | 8.67 |
| 未开放项、说明、领域名称 `#5d6779` | 5.18 | 4.68 | 4.73 |
| 选中文字 `#1d4ed8`（`--ctx-primary-hover`） | 6.08 | 5.50 | 5.56 |

二级栏（治理、上下文中心）：

| 前景 | 白底 `#ffffff` | 悬停 `#eef1f5` | 选中 `#eaf0fd` |
| --- | --- | --- | --- |
| 二级标题 `#172338` | 15.74 | 13.90 | 13.78 |
| 导航文字 `#344054` | 10.46 | 9.23 | 9.16 |
| 未开放项、分组标题、说明 `#5d6779` | 5.70 | 5.03 | 4.99 |
| 选中文字、展开收起 `#2563eb` | 5.17 | 4.56 | 4.52 |

全部不低于 4.5:1。`shell-contrast.test.ts` 从 CSS 读取实际取值自动断言。

## 9. 验收记录

| 步骤 / 项 | 结果（通过 / 不通过 / 阻塞） | 记录人 | 日期 | 备注 |
| --- | --- | --- | --- | --- |
| 第 3 节 1–3（US1） | 通过 | 负责人（Claude 代记） | 2026-12-17 | 云端开发模式（DOKS，bff-dev `dev-71289466a7bf`、web-dev `dev-fd38022f2b26`，迁移 0002），管理员 admin1。验收中按负责人意见修订并复验：内容区铺满宽度；二级栏浅色；D11 改为浅灰底白色悬浮区域、一级菜单整列浅灰；FR-015 点击一级模块展开、主栏图标条无展开按钮、二级图标条顶部有展开按钮且顶端对齐；FR-007 一级图标纵向对齐、二级栏 224px；FR-004 探索页页头去掉数据源按钮。对应提交 `61ca8c5`–`7565583` |
| 第 3 节 4（US1 窄屏） | 通过 | 负责人（Claude 代记） | 2026-12-17 | 云端开发模式，admin1 |
| 第 3 节 5（US2 首次选择） | 未验收（自动化已覆盖，负责人手动验收待补） | 负责人（主协调会话转达，Claude 代记） | 2026-12-17 | 集群 7449189（bff/web `ws-74491890799d`，迁移 0002，含 044）：engineer1 当时只持有一个 Persona（“质量分析员”；“数据工程师”没有建成），按 FR-032 单个 Persona 直接使用，不弹出选择框，本步无法验收（负责人确认；此前转达“通过”有误）。T055“首次选择、稍后与切换 Persona”在集群上通过：双 Persona 无默认时弹出、Esc 不关闭、“稍后”后刷新不再弹出、新会话再次弹出。合入后由负责人手动补验 |
| 第 3 节 6（US2 切换 Persona） | 未验收（自动化已覆盖，负责人手动验收待补） | 负责人（主协调会话转达，Claude 代记） | 2026-12-17 | 原因同第 5 步（只有一个 Persona，无从切换）。T055 在集群上通过：从打开用户菜单起 3 次点击完成切换，2 秒内提示已切换并“已保存为默认 Persona”（SC-004）；新会话保持（SC-005）。合入后由负责人手动补验 |
| 第 3 节 7（US2 领域切换） | 通过 | 负责人（Claude 代记） | 2026-12-17 | 云端开发模式，admin1；领域取自 044 E7（生产、质量）及现有领域 |
| 第 3 节 8（US3 Persona 导航编辑器） | 未验收（自动化已覆盖，负责人手动验收待补） | 负责人（主协调会话转达，Claude 代记） | 2026-12-17 | 集群 7449189（bff/web `ws-74491890799d`，迁移 0002，含 044）：负责人确认本步没有保存导航定制，也没有看到“已保存”提示（此前转达“通过”有误；OM 中也查不到 persona.* 定制文档）。2026-12-17 开发模式下曾部分验证。T055 在集群上通过：admin1 隐藏“连接”、把“治理”移入“更多”并保存，1 分钟内完成（SC-008），提示已保存。合入后由负责人手动补验 |
| 第 3 节 9（US3 成员按定制进入） | 未验收（自动化已覆盖，负责人手动验收待补） | 负责人（主协调会话转达，Claude 代记） | 2026-12-17 | 原因同第 8 步（没有保存定制）。T055 在集群上通过：成员新会话中一级导航为“首页、探索、上下文中心、更多”，从“更多”进入治理且“更多”高亮，隐藏的“连接”深链仍可用且无一级项高亮，重新加载后顺序一致。合入后由负责人手动补验 |
| 第 3 节 10（US4） | 未验收 | 负责人（Claude 代记） | 2026-12-17 | 本轮未测；负责人决定合入后补测（2026-12-17） |
| 第 3 节 11（US5） | 通过 | 负责人（Claude 代记） | 2026-12-17 | 云端开发模式，admin1 |
| 第 3 节 12（探索页、连接页回归） | 通过 | 负责人（Claude 代记） | 2026-12-17 | 云端开发模式，admin1 |
| 第 3 节 13、第 5 节（005 回归，FR-058 补充表） | 未验收 | 负责人（Claude 代记） | 2026-12-17 | 本轮未测；负责人决定合入后补测（2026-12-17） |
| T054 集群集成 | 未编写 | 负责人（主协调会话转达，Claude 代记） | 2026-12-17 | 测试文件 `test_shell_cluster.py` 尚未编写；集群窗口不写，外壳的真实环境行为由负责人联合手动检查覆盖；合入后跟进 |
| T055 端到端 | 通过 | Claude | 2026-12-17 | 集群 7449189（bff/web `ws-74491890799d`，迁移 0002，含 044）：`shell-navigation.spec.ts` 按 042 重写，8 个用例通过；e2e 回归见第 6 节“集群窗口” |
| 真实 PostgreSQL 集成 | 通过 | Claude | 2026-12-17 | 工具箱内 `make cloud-test`（7449189）：`test_session_shell_store.py` 3 passed。CI 首次运行时因测试代码在事件循环里调用迁移而失败，已在 7449189 修复（只改测试）；评审后新增的“刷新不覆盖外壳列”用例由 CI 覆盖 |
| 负责人验收结论 | 有条件通过（本轮） | 负责人（Claude 代记；集群窗口部分由主协调会话转达） | 2026-12-17 | 已验项（第 3 节 1–4、7、11、12）通过；044 登录联合检查通过；第 3 节 5、6、8、9 未验收（自动化已覆盖，负责人手动验收待补）；第 3 节 10、13 与第 5 节未验收；T054 未编写。以上待补验项完成前，042 不视为完成 |
| 合入方式 | 有条件合入（负责人决定） | 负责人（主协调会话转达，Claude 代记） | 2026-12-17 | 先在集群窗口验证 042+044 合起来的版本（7449189），e2e 在合入前修好并整体通过后再合并 PR #7。合入后跟进项：第 3 节 5、6、8、9（负责人手动验收）、第 3 节 10（US4）、第 3 节 13 与第 5 节（005 回归）、T054（未编写） |
| 联合手动检查：044 登录 | 通过 | 负责人（主协调会话转达，Claude 代记） | 2026-12-17 | 集群 7449189（bff/web `ws-74491890799d`，迁移 0002，含 044）：outsider1 登录被拒并显示 not_member 提示；engineer1 两页登录正常 |
| 联合检查测试数据 | 保留 | 负责人（主协调会话转达，Claude 代记） | 2026-12-17 | 负责人在 OM 中手工新建 Persona“质量分析员”并把 engineer1 加入（OM 变更事件：09:47:33Z 创建、09:48:22Z 加入 engineer1，均为 admin1）；这些数据保留，部署后快照比对中归为“负责人手动检查”。“数据工程师”没有建成，导航定制没有保存（负责人确认）。只读调查：OM 近 30 天的 Persona 变更事件中没有“数据工程师”的任何记录，按名称查 Persona、Role、Team 均 404，042 的 BFF 不对 `/personas` 发写请求；因此不是缺陷，也没有被删除 |
