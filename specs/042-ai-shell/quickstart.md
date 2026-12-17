# Quickstart：验证 042 AI 视图外壳

本指南用于开发自测与验收前核对；正式手动验收以实施收尾的 `acceptance.md` 为准。

- 接口：[contracts/openapi.yaml](contracts/openapi.yaml)；OM 调用公共规则：[contracts/om-client-rules.md](contracts/om-client-rules.md)
- 判定与投影：[data-model.md](data-model.md)；技术决策：[research.md](research.md)

断言依据测试夹具或真实环境（044 建立的 Persona、团队与领域）的数据，不使用原型中的示例名称与数字。

## 0. 前置

- 044 已合入或与 042 同环境部署：至少一个用户经两个岗位团队继承两个 Persona，一个用户只持有一个 Persona，一个用户没有 Persona；
  至少两个顶层领域，其中一个有子领域，并有同名前缀的兄弟领域（如 `质量` 与 `质量部`），另有无领域资产。没有时如实记为环境阻塞。
- 开发机无 Docker（Phase 2 计划 §7）：集成测试与 e2e 经主协调会话预约云端集群执行；单元与契约测试在本地执行。

```bash
uv sync --all-packages
corepack pnpm install
```

## 1. 本地自动化（不依赖集群）

```bash
uv run pytest services/bff/tests/unit services/bff/tests/contract -q
corepack pnpm --filter @contexture/ts-api generate && corepack pnpm --filter @contexture/ts-api check
corepack pnpm --filter @contexture/web test
make lint
```

预期：全部通过。重点用例（对应 SC）：

| 用例 | 覆盖 |
| --- | --- |
| `test_shell_persona_resolution.py` | data-model 3.1 每个分支；系统默认视为未选择；残留默认值（不在持有集合）视为未选择（P2） |
| `test_om_client_rules.py` | om-client-rules 第 2、3、4 节每行的正反用例（SC-006） |
| `test_shell_contract.py` | 6 个 shell 接口的 2xx / 4xx / 502 形状 |
| `test_navigation_merge.py` | 未知项原位保留、全部隐藏 422、缺少 more 节点 |
| `shell-collapse.test.tsx` | FR-015 表每一行（普通宽度与窄屏），不出现两个展开面板（SC-011） |
| `shell-routes.test.tsx` | FR-011 路由表每一行的页面与选中态，11 个二级入口（SC-011） |
| `i18n-split.test.ts` | 拆分前后所有文案叶子路径与值一致，键不重名（SC-010） |

## 2. 集群集成（`-m cluster`，真实 OM 2.1.1 + Keycloak）

```bash
uv run pytest services/bff/tests/integration -m cluster -k shell -q
```

预期：

- 双 Persona、无默认值的用户：`GET /bff/v1/shell/session` 返回 `currentPersona.state = unselected`、`needsChoice = true`。
- `PUT /bff/v1/shell/persona {select}` 后再读 OM `loggedInUser`，`defaultPersona` 为所选；再次初始化返回 `selected`。
- 把该用户移出提供所选 Persona 的团队（044 工具），重新初始化：所选不在 `personas`，`currentPersona` 按 FR-031 重算；OM 中 `defaultPersona` 仍在（P2 不清理）。
- 选择领域后，经 BFF 的搜索结果只含该领域及子领域资产，不含同名前缀兄弟领域与无领域资产；清除后恢复。与直接用 OM 同条件查询的 ID 集合一致。
- `task-count` 与 OM `GET /v1/tasks/visible?statusGroup=open&limit=1&domain=<D>` 的 `paging.total` 相同（SC-007）。

## 3. 端到端（Playwright，1280 与 768 视口）

```bash
make e2e   # 含 tests/e2e/shell-navigation.spec.ts（重写）、assets.spec.ts、sources.spec.ts 回归
```

## 4. 手动走查（与 spec 验收场景一致）

1. 以管理员登录：侧栏无全局顶栏，五个一级模块，顶部“新对话”“最近会话”标“未开放”（US1）。
2. 依次打开 FR-011 表中每个地址，核对页面与选中态；`/approvals` → `/inbox/tasks`；不存在地址 → 带外壳 404（US1）。
3. 点“治理”：主栏为图标条、二级栏展开；收起二级栏、点指标图标；进入上下文中心再后退，二级栏重新展开（框架联动验收表）。
4. 缩窄窗口到 850px 以下：两栏均为图标条，路由与选中项不变；恢复宽度后按普通布局初始化。
5. 以双 Persona 用户首次登录：弹出“选择你的 Persona”，Esc 与点外部不关闭；选“稍后”后刷新不再弹出，重新登录再弹出（US2）。
6. 选择 Persona：侧栏按该 Persona 定制刷新，提示“已保存为默认 Persona”；若所选恰为系统默认且原无默认值，只提示“已切换”。
7. 应用领域：页面重新加载，用户卡片显示领域；探索结果只含该领域；“全部领域”恢复（US2）。
8. 管理员在“设置 → Persona 导航”移动“更多”、移入治理、保存；展开与图标态各检查；隐藏全部时保存不可用（US3）。
9. 个人空间按钮：待办数与 OM 一致，超过 99 显示 99+；有待办进入 `/inbox/tasks`（US4）。
10. 回归：006 探索页搜索框在页面自身页头，浏览树在探索页左侧；005 数据源管理在“连接”下正常（SC-001）。
