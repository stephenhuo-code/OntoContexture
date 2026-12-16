# Data Model：042 AI 视图外壳与信息架构

本特性不新增业务实体（宪法 VII）。正本全部在 OpenMetadata；BFF 只在自有会话行上增加 3 个列（R6），其余为接口投影。

## 1. OM 原生数据（正本）

| 数据 | OM 来源 | 042 用法 |
| --- | --- | --- |
| 用户 | `User`（`loggedInUser`）：`id`、`name`、`displayName`、`personas`、`inheritedPersonas`、`defaultPersona`、`defaultDomain`、`teams` | 持有集合、默认 Persona、当前领域；写 `defaultPersona`、`defaultDomain`（R5） |
| Persona | `Persona`：`id`、`name`、`fullyQualifiedName`、`displayName`、`default` | 可选列表、请求头、系统默认判定（R4） |
| Persona 界面定制 | docStore `Document`，`fullyQualifiedName = persona.<personaFqn>`，`data.askCollateSidebar: NavigationItem[]` | 侧栏定制读写（R2） |
| 领域 | `Domain` 层级（`/domains/hierarchy`）：`id`、`name`、`fullyQualifiedName`、`displayName`、`children` | 领域选择器（R13） |
| 任务 | `/tasks/visible` 的 `paging.total` | 待办徽标（R12） |

`NavigationItem`（OM `generated/system/ui/uiCustomization`）：`{id: string, pageId: string, title: string, isHidden: boolean, children?: NavigationItem[]}`；
只有 `id = "more"` 的节点有 `children`。

## 2. BFF 会话行扩展（`bff.sessions`，迁移 `0002_shell_state`）

| 列 | 类型 | 含义 | 写入时机 |
| --- | --- | --- | --- |
| `persona_id` | text，可空 | 当前 Persona 的 OM ID | 会话初始化（R4 判定后）、切换成功 |
| `persona_state` | text，可空：`selected` / `deferred` | 本会话的明确选择或“稍后”；空 = 未做会话内选择（按 R4 自动判定） | 首次选择确定、切换、点“稍后” |
| `domain_fqn` | text，可空 | 当前领域 FQN 缓存；空 = 全部领域 | 会话初始化、应用领域成功 |

生命周期与会话相同（会话过期或登出即删除）。浏览器从不提交这些值用于授权；每次会话初始化与切换前按 OM 最新持有集合重新核对（FR-036）。

## 3. 运行时投影（不持久化）

### 3.1 当前 Persona 判定（FR-030–036）

输入：`personas`、`inheritedPersonas`、`defaultPersona`、`defaultPersona` 的 `default` 标志、会话行 `persona_id` / `persona_state`、是否新会话。

```
holdings = personas ∪ inheritedPersonas（按 id 去重，保持 personas 在前的顺序）
validDefault = defaultPersona ∈ holdings 且 not defaultPersona.default
if 会话行有 persona_state = selected 且 persona_id ∈ holdings → current = persona_id
elif 会话行 persona_state = deferred 且 |holdings| ≥ 2 且 not validDefault → unselected（不弹框）
else（新会话或会话选择失效，清空会话列）:
    validDefault → current = defaultPersona
    |holdings| = 1 → current = 唯一项（不回写）
    |holdings| ≥ 2 → unselected，needsChoice = true
    |holdings| = 0 → none
```

状态：`selected(persona)` / `unselected(needsChoice: bool)` / `none`。界面文案：未选择 →“未选择（使用默认导航）”，无 → “未设置”。

### 3.2 Persona 切换

```
目标 ∉ 最新 holdings → 拒绝（shell.persona_not_held，409），返回最新列表；不写 OM
否则 → 会话行 persona_id = 目标、persona_state = selected
       → PATCH defaultPersona → 读回：本人默认值 == 目标 ? savedAsDefault = true : false（附原因）
       → 读目标 Persona 的侧栏定制
```

“稍后”：`persona_id = null`、`persona_state = deferred`。

### 3.3 侧栏导航投影（FR-042）

`ShellNavigation = { source: "default" | "persona" | "fallback_error", items: NavNode[], raw?: NavigationItem[] }`，
`NavNode = {type: "module", id} | {type: "more", children: string[]}`。
`fallback_error` 时 `items` 为默认导航并附错误码供界面提示重试。`raw` 只在管理员编辑器读取时返回（含未知项）。

默认导航：`home, explore, connections, govern, context-center`（无 `more` 节点）。

### 3.4 编辑器保存合并（FR-044）

```
known = 织境模块 id ∪ {more}
已存原文档 R：未知项 u ∈ R 记录其相对前一个已知项的位置
新列表 = 编辑器输出（已知项，含 more 及其 children） + 把每个 u 插回其原位置（前一个已知项之后；原在首位则置首）
more.children 中的未知项同理保留在 more 内
保存前校验：至少一个已知模块最终可见（顶层未隐藏，或在未隐藏的 more 内且自身未隐藏），否则 422 shell.navigation_all_hidden
```

### 3.5 领域作用域（FR-058）

`OmScope = {persona_id?: str, domain_fqn?: str}`，每个浏览器会话请求一个；规则见 [contracts/om-client-rules.md](contracts/om-client-rules.md)。

### 3.6 写结果（FR-060）

`WriteOutcome = {status: completed | pending_approval | in_progress, changeRequestId?: uuid, pendingChangeCount?: int, jobId?: string, message?: string}`，
识别规则见 research R9。

### 3.7 模块声明（前端，FR-020）

```
ShellModule {
  id: OM 模块 id（R1）; label; icon; entry: 默认入口路径
  owns(path): 路由归属判定（最具体匹配；连接优先于探索的通用详情）
  subItems?: SubItem[]; blocks?: ("quickActions" | "recent" | "favorites" | "quickLinks")[]
}
SubItem { id: OM subNav key; label; icon; path; availability: "open" | "not_open"; requiredPermission?; countKey? }
```

### 3.8 折叠状态（FR-003、FR-015）

上下文键 = `(当前模块 id, 是否窄屏)`。键变化时：`mainCollapsed = 窄屏 || 有二级导航`、`subCollapsed = 窄屏`、`mainTempExpanded = false`；
手动操作只改内存状态，两个面板最多一个展开（展开其一即收起另一个）。不读写本地存储。
