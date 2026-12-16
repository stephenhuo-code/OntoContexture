# BFF 调用 OM 的公共规则（`services/bff/src/contexture_bff/adapters/om_client.py`）

本文件是 042 交付给其他特性的内部契约（Phase 2 计划 §6）：各特性的 BFF 适配器只经 `OmClient` 调用 OM，不各自实现以下规则。
测试：`services/bff/tests/unit/test_om_client_rules.py`、`test_write_outcome.py` 对本文件每一行各有正反用例（SC-006）。依据见 [research](../research.md) R7–R9。

## 1. 作用域来源

| 调用来源 | Persona 头 | 领域 |
| --- | --- | --- |
| 浏览器会话请求（Cookie） | 会话行 `persona_id`（为空则不带） | 会话行 `domain_fqn`（为空则不过滤） |
| Bearer 直调（无会话） | 不带 | BFF 不注入（OM 服务端仍按已保存领域缩小列表，见 3.1） |
| 后台任务、服务账号（如 `OmUserSync`） | 不经 `OmClient`，不适用 | 不适用 |

## 2. Persona 请求头（FR-057）

- 有当前 Persona 时带 `X-OpenMetadata-Persona: <Persona ID>`；`unselected`、`none` 时不带。
- 例外：会话初始化与持有核对使用的身份读取（`/users/loggedInUser`、`/personas/{id}`）显式 `persona=False`，先于 Persona 确定执行。

## 3. 领域过滤（FR-058）

判定顺序：显式声明 → 豁免 → 搜索 → 列表。所选领域记作 `D`。

| # | 请求 | 处理 |
| --- | --- | --- |
| 1 | 调用方显式 `domain_rule=NONE`（仅限本表登记的用途：外壳领域列表、身份读取） | 不附加；移除调用方带的 `domain` |
| 2 | 写操作（PUT、PATCH、DELETE、非搜索 POST） | 不附加 |
| 3 | 单实体读取：`GET /{资源}/name/{fqn}`、`GET /{资源}/{uuid}` 及其子路径 | 不附加；移除调用方带的 `domain` |
| 4 | 关于指定资产的任务与活动：`/tasks*` 带 `aboutEntity`、`aboutEntityIds` 或 `dataset`；`/activity/entity/*` | 不附加；移除调用方带的 `domain` |
| 5 | 身份与外壳：`/users/loggedInUser*`、`/personas*`、`/docStore*`、`/domains*` | 不附加 |
| 6 | 搜索，`index` 全为 `tag_search_index`、`user_search_index`、`team_search_index`（含逗号组合与数组） | 原样 |
| 7 | 搜索：`GET /search/query`、`POST /search/query`（正文 `queryFilter`）、`GET /search/entityTypeCounts`（`query_filter`）、`GET /search/aggregate`（过滤在 `q` 的 JSON 中） | 解析原过滤（非法或为空视为空），把 `{bool: {should: [{term: {F: D}}, {prefix: {F: "D."}}]}}` 追加进 `query.bool.must`，保留原有 must、should、must_not 与非 bool 子句；`F` = `domain_search_index` 时 `fullyQualifiedName`，否则 `domains.fullyQualifiedName` |
| 8 | 第 7 行中 `index` 含 `knowledge_page_search_index` | `should` 另加 `{bool: {must_not: {exists: {field: F}}}}` |
| 9 | 其他 GET（普通列表，含 `/tasks/visible`） | 追加查询参数 `domain=D` |

不在浏览器对单页结果做二次过滤；领域是筛选条件，不是权限（OM `user.json` `defaultDomain` 说明）。

### 3.1 OM 服务端的领域缩小（research R8a）

上表只描述 BFF 注入的部分。OM 2.1.1 另在服务端按用户**已保存的** `defaultDomain` 缩小可设领域的用户数据列表（含父实体下的子项列表），
对用户令牌的全部请求生效，包括第 1 节中的 Bearer 直调；单实体读取与 `/search/*` 不在服务端缩小。因此第 9 行追加的 `domain` 对这类列表只是与服务端一致的显式声明；
对 `ingestionPipelines` 等服务端不识别 `domain` 的列表不产生效果。各特性评估列表行为时须同时考虑这一点（005 的影响见 spec FR-058 补充表）。

## 4. 写结果识别（FR-060）

`OmClient.request_write()` 返回 `(body, WriteOutcome)`：

| OM 响应 | WriteOutcome |
| --- | --- |
| 202，头 `X-OpenMetadata-Pending-Change: <uuid>` | `pending_approval`，`changeRequestId` |
| 2xx，正文含 `jobId` | `in_progress`，`jobId`；有头 `X-OpenMetadata-Pending-Change-Count: n` 时 `pendingChangeCount = n` |
| 其他 2xx | `completed`；有 `X-OpenMetadata-Pending-Change-Count: n > 0` 时同时附 `pendingChangeCount` |
| 4xx / 5xx | 沿用现有错误映射（`upstream.unavailable`、`auth.om_forbidden`、`upstream.not_found`、`upstream.rejected`） |

## 5. 界面公共反馈（FR-061）

`apps/web/src/shell/feedback/` 提供 `<WriteOutcomeNotice outcome>` 与错误呈现组件，各特性按 `WriteOutcome.status` 与错误码复用，不自写文案。
