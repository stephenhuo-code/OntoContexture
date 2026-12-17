# 契约：Keycloak 组路径 → OM 团队名

044 的登录同步（BFF）与另行特性的初始化脚本 MUST 使用同一规则（spec FR-001；负责人决定 N1、O2、T1）。

## 输入

- `alias`：部署配置的组织别名（`CTX_KEYCLOAK_ORGANIZATION`），如 `demo-factory`。
- `path`：令牌 `groups` 声明中的 realm 组完整路径，如 `/工厂/质检/QC-A`（以 `/` 开头，段间以 `/` 分隔；research E1）。

## 规则

1. 组织根团队（OM `BusinessUnit`，挂在 OM 内置 `Organization` 下）的名称 = `alias`。
2. 组团队名 = `alias` + 对路径每一段依次追加 `"--"` + 段名。例：`/工厂/质检/QC-A` → `demo-factory--工厂--质检--QC-A`。
   - 分隔符用 `--`：OM 团队 FQN 即名称，含 `.` 会被加引号（按名读取需转义），名称里的 `/` 在 URL 路径中会被编码为 `%2F`，有的服务器会拒绝这种请求。
     `--` 两个问题都没有，也不易与班组编码（如 `L1-A`）中的单个 `-` 混淆。
   - 段名原样保留（可含中文和空格）；显示名（`displayName`）用组名（最后一段），由预建方设置。
3. 合法性：结果 MUST 匹配 OM `entityName`（1–256 字符，不含 `::`、`>`、`"` 与控制字符）。
   不合法时，BFF 跳过该组并以 `reason=invalid_group_name` 记审计（预建方应拒绝这种配置）。
4. 组织团队的范围：名称以 `alias + "--"` 开头的团队。BFF 只在这个范围和职能团队（`admin`、`ai-engineer`）内移出成员（FR-004）。

## 类型约定（T1，预建方负责）

叶子组 → `Group`（可放成员）；其余 → `Department`。BFF 只读取类型：类型不是 `Group` 时跳过，`reason=team_not_group`。

## 待实测

- 中文、空格与 `--` 的名称在 OM 2.1.1 按名读取（`GET /teams/name/{name}`，URL 编码）与搜索中表现正常：在临时 OM 的集成测试中覆盖（research R13）。
