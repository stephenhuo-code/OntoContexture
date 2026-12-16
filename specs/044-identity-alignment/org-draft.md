# 044 示例配置与测试夹具：组织、岗位组、Persona、领域与资产归属

> **定位（负责人澄清 2026-12-16）**：Keycloak 是组织层级的唯一来源，组织层级由组织管理员在 Keycloak 中创建、维护；
> 具体组织数据属于部署配置，不是平台功能，不由产品负责人在 spec 中逐项拍板。本文改为**示例配置 / 测试夹具**：按 testdata 填写，
> testdata 没有的值用标注为【示例】的占位。044 spec 只写平台能力（见 research.md R5）。
> 2026-12-16 · 特性会话起草 · OM 约束见 [research.md](research.md) R2、R5。
>
> **负责人决定 2026-12-16：044 收窄范围**（research R12）：本文的组织、岗位组、团队默认值、Persona、领域与资产归属
> 都由初始化脚本从声明式配置预建（Keycloak 侧用管理接口脚本，OM 侧扩展 `om_config.py` 或单独脚本），标注为测试环境专用；
> BFF 登录时只同步成员，不建团队。文中“BFF 从令牌读取”“BFF 建团队”的表述以 R12 为准。

## 0. 示例配置取值（原“负责人决定”降级而来，2026-12-16）

| 项 | 示例取值 | 说明 |
| --- | --- | --- |
| Keycloak Organization | 1 个，名称【示例】“示例零部件厂”，alias【示例】`demo-factory` | 一个部署一个组织（负责人决定 2026-12-16）；testdata 没有工厂名 |
| 组织层级 | 方案甲：工厂 → 1 号线 / 2 号线 / 质检 → 各班组；MT、ENG 直接在工厂下 | 由 testdata 推出；放在 realm 组还是组织级组见 research R5 |
| 岗位组 | 做法 1：与组织组并列的岗位组，只承载 Persona，不绑定角色 | |
| Persona | 质量工程师、供应商质量工程师 | 其余岗位不放进示例 Persona |
| 测试用户 | 约 10 人，覆盖各组：每个 Persona 2 人，另加各产线班组长、检验员、设备维修工各 1–2 人（工号作用户名） | Q5 按选项 B（主协调会话 2026-12-16） |
| 平台账号 | `admin1`、`engineer1`、`user1` 不进组织树，保留职能团队 `admin`、`ai-engineer` | 005 R13 现状 |
| 领域 | 生产（MES）、质量（QMS），数仓归质量 | 云端已按此设置（`production`、`quality`；`mock-mes`→生产，`mock-qms`、`mock-dw`→质量；research R11，2026-12-16）；合入前由初始化脚本声明式产生 |
| 资产归属 | 只给经 005 真实采集的服务；先采集 QMS、mock_dw 并统一命名（由主协调会话排期） | 云端核对见第 5 节 |
| 系统默认 Persona | 不设（配置项）；平台规则：没有 Persona 的用户使用默认侧栏。设与不设时 042 都把它视为“未选择”（042 负责人决定 2026-12-16，research R5.11） | 主协调会话 2026-12-16 |
| 领域负责人与专家 | 留空【示例】 | |

### 0.1 与 042 联调的夹具要求（主协调会话转 042 plan `cf84d2c`，2026-12-16）

042 联调需要下列数据。它们同时作为 044 spec 的测试数据要求。testdata 中没有的组合只为夹具而建，标【示例·夹具】，不代表真实组织。

| # | 要求 | 示例取值 | 依据 |
| --- | --- | --- | --- |
| F1 | 一个用户经两个**不同的岗位组**分别继承两个 Persona；用于测“离开其中一个组后，另一个 Persona 仍持有” | 测试用户同时属于岗位组“质量工程师”（→ Persona 质量工程师）和“供应商质量工程师”（→ Persona 供应商质量工程师）【示例·夹具】 | testdata 中没有人同时担任这两个岗位（`ENG` 3 名质量工程师、1 名 SQE 是不同的人） |
| F2 | 一个用户只持有一个 Persona | `ENG` 中的一名质量工程师，只属于岗位组“质量工程师” | 【testdata】 |
| F3 | 一个用户没有 Persona | 一名检验员或班组长，不属于任何岗位组 | 【testdata】；示例 Persona 只有两个（§0） |
| F4 | 一个带子域的领域，子域下至少 1 张表；用于验证选中“质量”时包含子域资产 | “质量”下设子域【示例】“来料检验”；表：QMS `inspection_record`（描述“检验单（来料、过程、终检）”） | 【testdata】`testdata/mockfactory/schema/qms.py`；子域本身是补造的 |
| F5 | 名称前缀相同的兄弟领域，至少 1 张表，且与 F4 的表能被同一关键词搜到；用于证明选中“质量”时它被排除 | 与“质量”并列的顶层领域【示例】“质量体系”；表：QMS `inspection_item`（描述“检验项（含公差）”）。关键词：“检验”（表名都含 `inspection`） | 【testdata】`qms.py`；领域是补造的 |
| F6 | 至少 1 张无领域的表，也能被同一关键词搜到 | 006 服务 `devtest-dw` 的 `dwd_inspection_value`（描述“检验实测值明细（带检验类型、批次、工序冗余字段）”），现状无领域 | 【现状】Q8 只读核对：`devtest-dw` 8 张表都无领域；描述来自 `testdata/mockfactory/schema/dw.py` |

- 关键词“检验”在 F4、F5、F6 三张表的描述里都有，表名都含 `inspection`。选中“质量”时，期望 F4 在、F5 与 F6 不在。
- F4、F5 的表在 Q7a 真实采集的 QMS 服务中设置：QMS 服务整体归“质量”（§0），`inspection_record` 在表级改为“质量.来料检验”，`inspection_item` 在表级改为“质量体系”。表级覆盖服务继承的领域在 OM 2.1.1 允许（E6 实测，research R10）。
- F6 在用户选定领域后不出现在列表接口中（OM 服务端按所选领域缩小列表），但仍能经 `/search` 搜到（research R9）；042 的断言要区分这两条路径。
- F6 依赖 006 的 `devtest-dw` 保持无领域；它由 `mockfactory om-import` 维护，该工具以后若给它加领域，F6 要改用真实数仓中单列的一张表。
- 领域名“来料检验”“质量体系”都是【示例】取值，部署方可替换；夹具只要求结构。
- F1–F3 的用户计入 §0 的约 10 名测试用户；F1 是唯一跨两个岗位组的用户。
- 系统默认 Persona：示例配置不设（取舍见 research R5.11）。

**已移出 044**：术语库是否归入领域（交 042 / 033）；多 Persona 的初始 Persona（042 D10）。

**依据与标注**：每一项都注明来源。
【testdata】= `testdata/数据说明.md`（由 `testdata/mockfactory/generate/master.py` 生成）；
【案例】= `testdata/cases/Agent测试案例.md`；【现状】= 织境已有配置；
【推断】= 由上述来源推出，无直接依据；【待定】= 没有依据，只列选项，由负责人决定。
未标【testdata】【现状】的名称、层级与归属都不是既定事实。

## 1. 输入：testdata 里有什么

| 事实 | 内容 | 来源 |
| --- | --- | --- |
| 工厂 | 一家汽车零部件厂，**未命名** | 【testdata】§1 |
| 产线 | `L1` 1 号线（输出轴总成）、`L2` 2 号线（法兰盘） | 【testdata】§1；`master.py` `LINES` |
| 班组 | `L1-A` 1 号线甲班、`L1-B` 1 号线乙班、`L2-A` 2 号线甲班、`L2-B` 2 号线乙班（各 15 人）；`QC-A` 质检甲班（5）、`QC-B` 质检乙班（4）；`MT` 设备维修组（5）；`ENG` 工艺质量组（6） | 【testdata】§6；`master.py` `TEAMS` |
| 班组归属 | 产线班组有 `line_code`；`QC-*`、`MT`、`ENG` 为职能班组，`line_code` 为空 | 【testdata】MES `team` 表 |
| 岗位 | 班组长（4）、操作工（56）、检验员（9）、设备维修工（5）、工艺工程师（2）、质量工程师（3）、供应商质量工程师（1） | 【testdata】§6 |
| 一个班组多个岗位 | 产线班组 = 1 名班组长 + 14 名操作工；`ENG` = 2 工艺 + 3 质量 + 1 SQE | 【testdata】§6 |
| 案例中的提问角色 | C1 质量工程师；C2 质量工程师或 SQE；C3 生产经理、业务人员或数据分析师（名单中无此三类岗位） | 【案例】 |
| 织境平台角色 | Keycloak realm 角色 `admin`、`ai-engineer`、`business-user`；测试用户 `admin1`、`engineer1`、`user1` | 【现状】`deploy/components/keycloak/config/` |
| 部门 | testdata **没有**部门（生产部、质量部等）这一层 | — |

## 2. 组织层级（Keycloak 组 → OM 团队）

OM 约束：只有 `Group` 能放用户且不能有子团队；上层用 `Department` 等（research R2）。

### 方案甲（推荐，只用 testdata 已有的层级）

```text
OM Organization（OM 内置根）
└─ /工厂（名称待定）                        Keycloak 组 → OM BusinessUnit【待定：名称、是否需要这一层】
   ├─ /1 号线                              → Department【testdata：line_code】
   │  ├─ /L1-A 1 号线甲班                  → Group【testdata】
   │  └─ /L1-B 1 号线乙班                  → Group【testdata】
   ├─ /2 号线                              → Department【testdata】
   │  ├─ /L2-A 2 号线甲班                  → Group【testdata】
   │  └─ /L2-B 2 号线乙班                  → Group【testdata】
   ├─ /质检                                → Department【推断：仅由“质检甲班/乙班”同名推出】
   │  ├─ /QC-A 质检甲班                    → Group【testdata】
   │  └─ /QC-B 质检乙班                    → Group【testdata】
   ├─ /MT 设备维修组                       → Group【testdata】
   └─ /ENG 工艺质量组                      → Group【testdata】
```

- OM 团队名用班组编码（`L1-A` 等），显示名用中文名【推断：与 MES `team_code` 对齐，便于跨系统关联】。
- Keycloak 组用完整路径；BFF 从令牌 `groups` 声明读取（E1 核实声明形状）。

### 方案乙（加部门层，testdata 无依据）

在 `/工厂` 下加 `生产部`（含 1、2 号线）、`质量部`（含质检、ENG）、`设备部`（含 MT）。部门名与归属**全部是补造的**，
只有负责人提供实际组织结构时才采用。

### 织境平台角色放哪里【待定】

`admin1`、`engineer1`、`user1` 不是工厂员工。可选：① 不进组织树，只保留现有角色团队；② 另建 `/织境平台` 组。

## 3. 角色（Keycloak 为准；负责人决定 2026-12-16 采纳机制 A）

| Keycloak realm 角色 | OM 中的落地（机制 A） | 来源 |
| --- | --- | --- |
| `admin` | 团队 `admin`（默认角色 `ContextureSourceManager`）；OM 管理员仍靠 `initialAdmins` | 【现状】 |
| `ai-engineer` | 团队 `ai-engineer`（默认角色 `ContextureSourceManager`） | 【现状】 |
| `business-user` | 当前无团队，只有 OM 默认策略（所有用户可查看全部资源） | 【现状】；是否增加团队与角色【待定】 |

- 组织组是否绑定 realm 角色（例如质量岗位的组自动带 `business-user`）【待定】。Keycloak 支持组上绑角色，成员令牌会带上（E1 核实）。
- 机制 A：Keycloak 令牌决定团队成员，团队的默认角色决定 OM 角色；OM 管理员仍由 `initialAdmins` 授予（research R4）。

## 4. Persona（按岗位，绑定到 Group，成员继承）

E2 已证实：加入设有默认 Persona 的 Group 后立即继承该 Persona，多个 Group 取并集，可经请求头切换（research R3）。

**冲突需先决定**：OM 每个 Group 只能有一个默认 Persona，但 testdata 的班组里有多个岗位（班组长与操作工同组；`ENG` 有 3 个岗位）。
只按班组绑定时，同组不同岗位的人会得到同一个 Persona。可选：

- **做法 1（推荐）**：另建“岗位组”，与组织组并列，例如 Keycloak `/岗位/质量工程师` → OM Group `position-quality-engineer`（默认 Persona = 质量工程师）。
  人同时属于组织组与岗位组；多岗位的人属于多个岗位组，即可在界面切换 Persona。岗位组只承载 Persona，不绑定角色。
- 做法 2：按班组绑定，班组的主岗位作 Persona（产线班组 = 操作工，`ENG` = 质量工程师），其余岗位由管理员直接给个人分配（非“成员自动继承”）。
- 做法 3：拆分 `ENG` 为工艺组、质量组、SQE 组，班组长单独成组。改变了 testdata 的班组结构。

**Persona 候选清单**（名称取自岗位原文；是否纳入首版由负责人勾选）：

| Persona | 依据 | 首版建议 |
| --- | --- | --- |
| 质量工程师 | 【testdata】3 人；【案例】C1、C2 | 纳入 |
| 供应商质量工程师 | 【testdata】1 人；【案例】C2 | 纳入 |
| 工艺工程师 | 【testdata】2 人 | 【待定】 |
| 检验员 | 【testdata】9 人 | 【待定】 |
| 设备维修工 | 【testdata】5 人；C1 涉及设备事件，但提问者不是维修工 | 【待定】 |
| 班组长 | 【testdata】4 人 | 【待定】 |
| 操作工 | 【testdata】56 人 | 【待定】 |
| 生产经理 / 数据分析师 / 业务人员 | 只在【案例】C3 出现，名单中无此岗位 | 【待定】：纳入需同时在 testdata 增加人员或只建 Keycloak 测试用户 |

- 系统默认 Persona：示例配置不设（见 §0）；离开岗位组后本人 `defaultPersona` 残留：负责人决定 2026-12-16 采用 P2（不清理，织境视为未选择；OM 中残留值仍可经请求头切换并读取对应 Persona 上下文，作为已知限制），见 research R5.11。
- Persona 只决定界面呈现与 AI 上下文，不承载权限（OM 源码约束，research R2）。

## 5. 领域与资产归属

OM 约束：一个资产默认只属于一个领域；表继承服务 / 库 / Schema 的领域（research R2）。
测试数据中的系统：MES（MySQL `mes`）、QMS（PostgreSQL `qms`）、数仓（Doris `mock_dw`）【testdata】。
OM 中的真实服务名由 005 采集时填写，云端环境中的实际名称**需上集群核对**；006 的开发态服务 `devtest-mes` 等及其测试域不在本次归属范围【现状】。

### 云端 OM 现状（只读核对：云端 OM GET，2026-12-16T08:01:53Z，身份 BFF 服务账号；脚本 `experiments/q8_om_services_readonly.py`）

| 服务 | 类型 | 来源 | 库.Schema | 表 | 领域 |
| --- | --- | --- | --- | --- | --- |
| `ctx031-mes` | Mysql | 真实采集（有连接；名称表明为 031 升级验收时建的服务【推断】） | `default.mes` | 13 张，与 testdata MES 表一致 | 无 |
| `devtest-mes` | Mysql | 006 开发态测试元数据，未配置连接 | `default.mes`；`default.mes_archive`（同名表样例 `work_order`） | 13 + 1 | 表级 `DevTestProduction` |
| `devtest-qms` | Postgres | 同上 | `qms.public` | 7 张 | 表级 `DevTestQuality` |
| `devtest-dw` | Doris | 同上 | `default.mock_dw` | 8 张 | 无 |

- 现有领域只有 006 的 `DevTestProduction`、`DevTestQuality`（类型均为 Aggregate），挂在 devtest 服务的表上，服务与 Schema 级没有领域。
- **云端没有经 005 真实采集的 QMS 与数仓服务**：QMS、mock_dw 只有无连接的开发态测试元数据；MES 有一个真实服务 `ctx031-mes`。
- 因此 Q7、Q8 还需决定：① 资产归属针对哪些服务——只针对真实采集的服务（需先按 005 采集 QMS、mock_dw，属共享环境写操作，由主协调会话排期），
  还是也给 devtest 服务归属（006 的测试域已占用，且其 fixture 由 `mockfactory om-import` 维护）；② 真实服务的命名
  （`ctx031-mes` 是升级验收时的名称，是否沿用或重新采集为如 `mes`、`qms`、`mock_dw`）。

### 方案甲（按系统，两个领域；与 006 测试域的划分方式一致）——已采用，数仓归质量，云端已设置（research R11）

| 领域 | 类型 | 归入资产 | 来源 |
| --- | --- | --- | --- |
| 生产 | Source-aligned | MES 服务整体 | 【现状】006 fixture 以 mes→生产域 |
| 质量 | Source-aligned | QMS 服务整体 | 【现状】006 fixture 以 qms→质量域 |
| 数仓 | 【待定】 | 归入“质量”（汇总表都是质量口径），或单独设 Aggregate 领域，或不归入 | 【推断】 |

### 方案乙（按业务主题，逐表归入）

| 领域 | 归入的表 | 说明 |
| --- | --- | --- |
| 生产 | MES `production_line`、`operation`、`team`、`employee`、`work_order`、`production_batch`、`operation_report`、`material_consumption`；数仓 `dim_line`、`dim_product`、`dwd_operation_report` | 【推断】 |
| 设备 | MES `equipment`、`equipment_event`；数仓 `dim_equipment` | 【推断】C1 设备故障追溯的主题 |
| 物料与供应商 | MES `material`、`supplier`、`material_lot` | 【推断】C2 来料追溯的主题 |
| 质量 | QMS 全部 7 张表；数仓 `dwd_inspection_value`、`dwd_ncr`、`dws_line_daily_quality`、`dws_line_monthly_quality` | 【推断】 |

方案乙的领域名都是补造的，只有负责人认可这种切分时采用。

**领域负责人与专家**【待定】：例如“质量”领域负责人 = `ENG` 团队、专家 = 质量工程师，属产品决定。

**术语库**（本体、`ContextureDevGlossary`）是否归入领域【待定】：归入后，选了当前领域的用户只看到该领域的术语。

## 6. 原问题清单（已作废）

原 Q1–Q8、Q7a 已按负责人澄清（2026-12-16）转为第 0 节的示例取值，不再作为待负责人决定的问题；平台能力的待决事项见 research.md R5。
