# 049 自定义属性 · OM 2.1.1 源码对照与原型评审

## 产品确认记录

**2026-12-19 管理写范围确认（T001）**　负责人确认 [ADR-0003 第 5 节及当日补充](../../docs/adr/0003-前端架构与管理端策略.md#5-管理端策略)（提交 `2c3a274`，第 115–123、307–313 行）。工作空间设置可维护用户、表、术语的文本和整数定义。新增按类别核验 Create，编辑按类别核验 EditAll，只能改显示名和描述。禁止改属性名、换类型或删除。本人值按本人字段权限单独核验，不产生定义管理权。独立管理端、运维、租户和权限体系重建均在范围外，超界须先另行决策。

浏览器只经 BFF，以本人委托调用 OM 公开接口，逐操作核权和审计，不借管理账号，不改底座服务、接口或存储。此次仅确认 [G1](plan.md) 的架构边界。下文历史记录中的管理范围待决项以本条为准。真实委托、条件写、并发、回滚和读回仍须逐路径验证，所有写入口保持关闭。仅 Create 禁止以可覆盖已有定义的操作实现新增。

**产品负责人于 2026-12-18 确认整体原型及首批联合细化取舍，授权编写规格。** 整体原型提交 `641f5d0`。主工作区 `specs/phase2-prototypes/batch-1/review.html` 整改前为未提交联合评审稿，实核 SHA-256 为 `293cc61ee75e48f4006a8d7b20d17e4af5053673536cb7a7ad8390f3017aca2b`。同目录 review.md「已确认的五项范围」「主协调复核结论」及本次主协调通知为确认依据。

049 维护用户、表、术语的文本与整数定义，可新增，已有文本与整数定义只改显示名与描述，暂缓删除。本人在 045 按实体权限维护个人扩展值，不新增表或术语值编辑页面。按公共基线 `741ff97` 的《Phase2-数据治理实施建议》第 7、29 行，050 配置管理暂缓，033 自行消费 OM 已有表单与 049 提供的定义。入口、定义写入与实体值权限分开判断。公共事件修正沿用主协调版本。下文保留原型交付时的源码对照和当时待决项，产品范围以本记录及 [规格](spec.md) 为准，集成与功能验收尚未进行。

**2026-12-18 规格审核整改** 产品负责人同意 R01–R05。历史版本见 [规格审核整改](../phase2-prototypes/batch-1/review.md#2026-12-18-规格审核整改)。统一澄清前的整改稿 HTML SHA-256 为 `f73e788dcfe89bd5209cfa046b6ebb0f8e6b4a67eb28c04ffa4b625a0bd80bc4`。四种身份沿用公共 can、switchUser、nav、openHash。042 导航和 046 管理入口独立，049 仍须先过 045 外层资格，再分开核对 Type 与实体授权。047/048 负责领域、表列计数及关注，049 不增加列定义或关注操作。默认 Persona 沿用公共回归规则。以上决定不替代权限实测。

**2026-12-18 统一澄清 Q7（049）** 本工作树采用 [联合稿](../phase2-prototypes/batch-1/review.html#properties) 与 [评审记录](../phase2-prototypes/batch-1/review.md#2026-12-18-统一澄清) 的统一澄清版。HTML SHA-256 为 `e7298ff621ff66e9264128308f99f754fca566cf9e76e9bbff43a0e60677e609`，配套 review.md 的 SHA-256 为 `ecfc1ad4219eed5afef5dfb5ce1ef2432b345ee13dd64b97fe1f2b91eb51a43d`。 产品负责人统一选择 A。本人文本属性保存时去除首尾空白，保留中间空格的数量，纯空白与留空均只清空当前项。见 [规格澄清](spec.md#session-2026-12-18)、故事 2 场景 2、3、6、FR-008–009 与 SC-003–004。联合稿与分项稿的 editVal 均在保存文本时去除首尾空白。简介冲突按 045 的 Q1 联合复验。

## 原型交付基线

工作树 `/root/src/OntoContexture-worktrees/049-custom-properties`，分支 `049-custom-properties`，起始 HEAD `219153a8b42bf65c5d83cf119ff91176bb07620f`，接手时干净。只读源码与离线示例，未验证运行环境或委托权限。

## 评审入口与范围

[打开原型](prototype/index.html#properties)。原版派生自 `641f5d0:specs/phase2-prototypes/batch-1/index.html`，blob `a52a6b4343b635105b54f7d193c7041c18e3f40f`，见 [批次登记](../phase2-prototypes/batch-1/README.md)。本次以同步后的联合稿为底稿，复用公共样式、评审栏、导航、弹窗和返回，只调整 fields、profile 内属性区、editVal、properties、editField 相关演示及默认定位。无哈希首次打开进入 #properties。示例只在本页内存中变更，不能复用到生产。

| 审阅路径 | 049 细化及预期 |
| --- | --- |
| 管理员 → 用户 → 新增属性 | 尝试 employeeCODE、a/b、a~b、空白描述。修正后以 floor、整数、空显示名和有效描述保存。行标题回退到 floor。表和术语仍只演示定义，跨类型允许同名 |
| 个人资料底部 → floor → 编辑 | 小数不通过，保存 0 显示 0。再改显示名后值仍在，留空保存只清当前用户该值，员工编号和定义仍在 |
| 部分失败 → 编辑定义或值 → 保存两次 | 每次打开编辑框第一次有效提交模拟失败，保留输入且不改原值，重试成功。此触发方式仅供评审。空、加载失败、无权限、待配置沿用公共状态 |
| 切换普通工程师 → 个人资料 → #properties | 保留资料值编辑示例，管理入口隐藏，直达被拦截。四种身份组合不能覆盖下表全部权限组合 |

## 证据坐标

OM 根为 `/root/src/OntoContexture/third_party/openmetadata/src`，HEAD `69b4f4211cb35ae92d48a50c3f1d3da073520db7`。下文路径前缀可直接展开。接口均为 OM 公开路径，省略 /v1，浏览器仍只经织境 BFF。

- U = `openmetadata-ui/src/main/resources/ui/src`，P = `U/components/discovery/personal-space/Profile`，C = `P/tabs/custom-properties`，H = `U/hooks/discovery/personal-space`
- J = `openmetadata-service/src/main/java/org/openmetadata/service`，T = `J/resources/types/TypeResource.java`，R = `J/jdbi3/TypeRepository.java`，E = `J/jdbi3/EntityRepository.java`
- S = `openmetadata-spec/src/main/resources/json/schema`，M = `U/rest/metadataTypeAPI.ts`。织境路径相对本工作树。

## 规格审核整改与复验入口

### R01 其他类型只读（FR-013、SC-006）

OM 卡片类型清单见下文「字段、类型与写入」，P/customProperties/UserCustomPropertiesSection.tsx:47–72,108–120 按查看权及属性名展示用户值。仅开放文本与整数编辑来自本次产品决定。用有权身份搜索示例“班次”，点开查看枚举定义和描述，资料中可见枚举值与只读标记。修改相邻字段后再核对，无法准确表达的复杂值显示“无法准确显示”。不可查看时隐藏，绕过界面提交也须拒绝，后两项须另验实际权限。

### R02 并发（FR-014、SC-007）

M:143–174,190–208 的重新定位和名称测试防止错位，不能证明同名字段旧稿可安全覆盖。H/useUserProfile.ts:145–167 比较本人资料变化。T:477–501、J/resources/teams/UserResource.java:1344 调用公共补丁处理。J/resources/filters/ETagRequestFilter.java:40–46、J/resources/EntityResource.java:1341–1356、E:5170–5200 表明传入非空 If-Match 才走该处版本校验。真实请求是否具有可用的版本保护仍待验证。

离线选择“部分失败”，在已有定义或本人值编辑框修改内容，点“原型 · 模拟另一窗口先保存”再保存。旧稿留在框内，禁止重复覆盖。选择“放弃草稿并重新读取”可见模拟先写入的内容。一般失败重试与冲突分开处理。真实验收须用两窗口各自读相同起点，甲先保存，乙不刷新提交，最后第三次读取核对 SC-007 七组结果。并发新增同名含大小写变体，若底座仅区分大小写需记录差异。

### R03 整数无损范围（FR-015、SC-008）

S/type/basic.json:7–11 只声明 integer，无最小或最大值。U/components/common/CustomPropertyTable/CustomPropertyCard/CustomPropertyRenderers.ts:30 将整数交给同目录 renderers/TextPropertyValue.tsx:31–52,115–128，先去首尾空白，再校验可选负号与十进制数字及 Number.isSafeInteger。其安全区间为 [−9007199254740991, 9007199254740991]。U/utils/CustomProperty.utils.ts:215–223 展示数值转换。此限制来自编辑器，存储层极限未知。

新增用户整数属性后按故事 2 场景 9 输入。分项稿 validInteger 保留输入串进行格式校验，阻止指数、小数及越界输入在转换后被误接受。displayFieldValue 与 editableValue 分别演示历史超范围值可精确展示或精度未知两种只读情形。真实读回与相邻值保护需集成验证。

### R04 现行与旧清单（FR-012、故事 3 场景 4）

U/utils/IntakeFormUtils.ts:50–61 的 getIntakeFormFields 与 J/util/IntakeFormUtil.java:29–34,58–69 的 getEffectiveFormFields、toFormFields 一致。下表假设启用表单读取成功，字段为同一项。

| formFields | requiredFields | 有效结果 |
| --- | --- | --- |
| 缺失 | 非空 | 旧项均必填 |
| 空数组 | 非空 | 旧项均必填 |
| 非空且选填 | 同项必填 | 仅采用现行选填 |
| 空数组 | 空数组 | 空清单 |
| 缺失 | 缺失 | 空清单 |

### R05 独立交付（FR-011–012、SC-005）

049 只交付定义读取结果，按术语与术语库分别准备含点名称、空定义、无权、失败四组输入，检查 8 组结果。不依赖 033 页面、启用表单或 050。033 独立负责既有表单读取、旧字段兼容、组合、展示、校验和创建。下文表单流程记录 OM 的跨特性证据，联合回归另记，不扩入 049 的交付范围。

**Q7 源码与复验** U/components/common/CustomPropertyTable/CustomPropertyCard/renderers/TextPropertyValue.tsx:115–128 的 handleSubmit 对输入执行 trim，U/utils/CustomProperty.utils.ts:235–257 说明空串清除语义。049 只处理目标项，仍须保护其他字段。分项原型 editVal 提交时处理首尾空白，displayFieldValue 保留连续空格。以两端有空白且内部含两个空格的文本复验，检查资料和重新打开的编辑框。再提交纯空白，核对“未填写”。部分失败时首次提交保留原始草稿和已存值，重试成功后才显示处理结果。

## 分开判断入口、定义和实体值

| 操作 | 源码行为 | 依据 |
| --- | --- | --- |
| 设置入口 | Type 的 ViewBasic 或 ViewAll。进入具体类型再取 Type 实例权限。入口可见不保证能读定义或写入 | P/profileNavConfig.tsx:288–296，U/utils/PermissionsUtils.ts:160–165，C/CustomPropertiesPanel.tsx:99–149 |
| 设置详情及 045 定义 | GET /metadata/types/name/{name}?fields=customProperties。对支持 extension 的类型，按目标实体类型上下文检查 ViewCustomFields。其他路径走通常 Type 授权。与具体用户实例的读权分开 | M:52–60，T:342–391，U/hooks/useEntityTypeCustomProperties.ts:23–36，U/rest/queries/typeQuery.ts:14–28 |
| 033 定义 | GET /metadata/types/name/{entityType}/customProperties 检查 Type.ViewBasic。成功无定义返回 200 空数组，查询异常也可能被映射为 404，不能当成无表单 | M:69–75，T:689–739 |
| 新增定义 | PUT /metadata/types/{typeId}，Type.Create，传单个 CustomProperty。服务端按 id 取字段类型，拒绝扩展 Field、同名重复。UI 新增和编辑分别设门禁 | C/CustomPropertiesDetailPage.tsx:65–69,108–149，M:103–113，T:610–634，R:184–214 |
| 编辑和删除定义 | UI 均取 Type.EditAll，走 PATCH /metadata/types/{typeId}。删除属性使用数组 remove，无需把删除整个 Type 的操作放入界面。服务端按实际补丁路径推导，标准补丁含未单独映射的 name 测试，归入 EditAll，不能推断任意手写补丁都相同 | C/CustomPropertiesDetailPage.tsx:65–90,138–141，M:115–208，T:477–501，J/resources/EntityResource.java:1365–1378，J/security/policyevaluator/OperationContext.java:29–41，J/util/JsonPatchUtils.java:63–89,107–120,336–356，J/ResourceRegistry.java:48–62 |
| 045 读写本人值 | 针对 User 实例，ViewCustomFields 与 EditCustomFields 分开判定。字段键存在时显式 false 优先，缺键才分别回退 ViewAll、EditAll。已删除实体禁止编辑。本人或能配置 Type 均不自动授予值写权 | H/useUserCustomPropertyAccess.ts:17–28，U/utils/PermissionDerivation.ts:65–86,108，U/utils/PermissionsUtils.ts:186–213，J/ResourceRegistry.java:52–53，P/customProperties/UserCustomPropertiesSection.tsx:38–72,108–120 |

## 字段、类型与写入

- 定义按实体类型和 name 标识。name、description、propertyType 必填，displayName 可选。新增传 propertyType 的 id 和 type=type。名称 1–256 字符，首位 ASCII 字母或数字，其余按白名单，禁止 /、~ 等。UI 同类型去首尾空白后忽略大小写查重，后端新增比较区分大小写。显示名唯一见 Schema 描述，未据此增加强制查重。原型按 UI 规则校验并去掉名称尾空格，描述拒绝纯空白，保留简版文本框。见 S/type/customProperty.json:20–70、S/type/basic.json:129–135、U/constants/regex.constants.ts:41–42、C/CustomPropertyFormFields.tsx:71–81,145–204、C/CustomPropertiesPanel.utils.ts:96–123、R:201–209,426–431。
- 类型选项来自 GET /metadata/types?category=field&limit=20 对应的 Category.Field 查询，实际清单及分页待核。UI 展示映射包括 string、integer、number、email、date-cp、dateTime-cp、time-cp、timestamp、duration、enum、hyperlink-cp、entityReference、entityReferenceList、timeInterval、table-cp、sqlQuery、markdown。映射不代表实际可选全集。本轮依整体版仅开放文本与整数。见 C/CustomPropertiesAddPage.tsx:52–79、M:40–49、U/components/common/CustomPropertyTable/CustomPropertyCard/CustomPropertyCard.constants.ts:46–150。
- 配置依类型提供枚举值与多选、时间格式、引用目标类型、表列。枚举拒绝空列表及重复值，表列检查唯一性、最少列数和 Schema，时间格式需有效。扩展值逐键查 Schema，未知键或类型不符报错，再处理日期、枚举、表、链接与实体引用。引用目标编辑保留已存类型。见 C/CustomPropertiesPanel.utils.ts:45–92、R:247–278,295–338、E:7349–7374,7395–7455、U/components/Settings/CustomProperty/CustomPropertyEditForm/CustomPropertyEditForm.utils.ts:95–124。
- 编辑不改键或类型。按名重新读最新数组，先 test /customProperties/{i}/name 再仅对变更字段生成差异。HTTP 400 重新定位，合计最多三次，属性已不存在则编辑报错。分项原型另有同页冲突模拟，见 R02。见 M:126–209、C/CustomPropertiesEditPage.tsx:45–75、C/CustomPropertiesAddPage.tsx:90–108。
- **删除影响**。R:392–438,466–496 按名称和类型匹配差异，删除定义会移除关系、该属性跨实体的已存值、引用记录、注册缓存，并在 IntakeForm 仓库存在时清理表单字段。J/jdbi3/IntakeFormRepository.java:96–115 通过更新器递增版本并写变更事件。不得把改键或换类型视作安全改名。沿用首版暂缓删除建议，无删除定义按钮，未做破坏性验证。见 [实施建议第 19 行](../Phase2-个人中心与工作空间设置实施建议.md#L19)。

## 交接与待协调

**045 资料**。由 045 提供容器、深链、本人完整资料和更新结果，049 对接定义、字段权限及值编辑。种子用户缺 extension，完整资料未到不能保存。按原键合并后比较差异，PATCH /users/{id}，失败保留输入。OM 工具会清理整个扩展中的空串、空对象、空数组及 null，最后一项清空返回 undefined，0 保留。织境需验证只改目标键，尤其其他空值、并发和最后一项清空。UserRepository 常量虽未列 extension，基类对支持扩展的实体补入 PATCH/PUT 字段。见 P/ProfileDetailsPanel.tsx:207–214、H/useCustomPropertyEditor.ts:43–72、U/utils/CustomProperty.utils.ts:215–257、H/useUserProfile.ts:64–69,145–208、U/rest/userAPI.ts:68–75、J/resources/teams/UserResource.java:223、J/jdbi3/UserRepository.java:147–150、E:794–798。

**033 创建与 OM 既有表单**。glossary 与 glossaryTerm 分别并行读定义和 GET /governance/intakeForms/entityType/{entityType}。后者无启用表单为 404，存在时检查 IntakeForm.ViewBasic。仅表单缺失可解释为无配置。OM UI 对查询错误提示后仍可能给空数据，isLoaded 只表示结束等待。033 与 049 依据故事 3 场景 4–5 联合验证，不得静默跳过必填。

- 优先 formFields，缺失或空时兼容 requiredFields。按 fieldKind 或 extension. 前缀识别，去前缀后按完整原键匹配，含点名称不能再切分。仅按表单纳入字段，区分选填与必填，原生字段单列。创建体写 extension，服务端缺失提示优先 errorMessage、fieldLabel、fieldPath。术语 UI 编辑模式不取创建表单，但术语仓库校验调用在新增判断外，工作流变化另有豁免，编辑影响待验证。
- 依据为 U/components/Glossary/hooks/useGlossaryTermIntakeForm.ts:36–111、U/rest/intakeFormsAPI.ts:60–78、J/resources/governance/IntakeFormResource.java:179–207、U/utils/IntakeFormUtils.ts:50–66,113–144,175–192、U/components/Glossary/AddGlossaryTermForm/AddGlossaryTermForm.component.tsx:360–365、U/components/Glossary/AddGlossary/AddGlossary.component.tsx:205–211、S/api/data/createGlossary.json:55–58、S/api/data/createGlossaryTerm.json:92–95、J/jdbi3/GlossaryRepository.java:191–205、J/jdbi3/GlossaryTermRepository.java:955–960、J/util/IntakeFormValidator.java:53–111,123–148。

**现状及公共差异**。织境 apps/web/src/shell/UserMenu.tsx:1–10 仍是旧设置入口，services/bff/src/contexture_bff/adapters/om_shell.py:16,190–198 的本人字段、同目录 om_assets.py:50,187–190 的术语详情字段均未取 extension。om_client.py:66 的身份路径分类也未列 metadata/types。现有读取不能直接承诺上述能力。[ADR-0003 §5](../../docs/adr/0003-前端架构与管理端策略.md#5-管理端策略) 区分租户管理和平台运维。定义维护已获产品范围确认，实施前仍须核对管理边界，超出时先处理架构决定，不能以代理身份绕过授权。

## 离线检查与停止点

Q7 回填后断网 Chromium 复验通过。首尾半角与全角空格均去除，连续两个中间空格在资料与重开编辑框时保留。首次失败仍保留未经裁剪的输入和原值，重试生效。纯空白和空串清空，带空格的文本“0”读回为文本“0”，其他定义、属性值与另一身份的值保持不变。已回归整数边界、只读、冲突与四种身份示例。

本次两份公共副本逐字节核对一致。断网 Chromium 打开分项 HTML，核对默认入口、四种演示身份直达、枚举定义和值只读、整数上下界与零、超限和非法格式、单项清空、历史值精度、模拟同定义和同值冲突、重新读取、失败重试及 390×844 编辑时文档宽度。无页面脚本错误或非 file 请求。首次冲突检查发现公共重绘会关闭弹窗，改为仅更新属性内容后复测通过。离线提取锁定版 getIntakeFormFields 执行上表五组输入，均符合预期。

当前为原规格整改，未进入计划或实现。真实委托授权、并发原子性、精度读回、跨特性表单联动和负责人验收均未执行。
