# Implementation Plan: 身份与组织对齐

**Branch**: `044-identity-alignment` | **Date**: 2026-12-17 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/044-identity-alignment/spec.md`

## Summary

织境登录（回调与会话刷新）时，BFF 先校验签名令牌中是否带本部署的 Keycloak 组织，不带就拒绝登录。通过后，BFF 按令牌中的 realm 组路径和织境角色，
同步用户在 OM 中的团队成员关系：
- 只加入、移出成员，不建团队，BFF 服务账号的 OM 权限不扩大。
- 组没有对应团队、或对应团队不能放成员时，跳过并记日志和审计。

做法是扩展 005 已有的 `OmUserSync` 和登录代码，不新增服务、不新增持久化实体。

配置方面：
- 在现有 `contexture.yaml` 中给 `contexture-bff` 加一个组路径映射器（负责人决定 2026-12-17）。
- BFF 新增必填配置“本部署组织别名”。
- 在测试模式下，由 `make seed` / `cloud-seed` 用已有的 `contexture-provisioner` 服务账号建立示例组织，并把测试账号加为成员（测试专用；负责人 2026-12-17 确认用已有管理身份）。

测试方面：临时 Keycloak 的 `submit_login` 要适配两页登录。

组织数据的预建（团队、默认值、Persona、领域）不在本特性内，由另行特性交付（spec Out of Scope）。

## Technical Context

**Language/Version**: Python 3.12（BFF、工具）；TypeScript 5（web 登录失败页一条文案、Playwright）

**Primary Dependencies**: FastAPI、httpx、authlib（BFF 现有）；Keycloak 26.8.0；OpenMetadata 2.1.1；keycloak-config-cli 6.5.1-26.5.5（现有，不升级）

**Storage**: 无新增。BFF 会话库不变，不需要迁移（research R6 预计成立）

**Testing**: pytest（单元测试，OM 和 Keycloak 用现有 fake）；契约测试（`bff.yaml` 的 `reason` 枚举、`audit-event.json`）；Keycloak 集成测试用 Testcontainers 的临时 Keycloak 26.8.0（需 Docker，在云端工具箱运行）；OM 侧集成测试按仓库现有方式在集群共享 OM 上运行（`-m cluster`，测试专用团队，用后清理；仓库没有临时 OM 容器）；e2e 用现有 `tests/support/cluster.py` 和 Playwright

**Target Platform**: kind 本地集群、DOKS 云端开发环境

**Project Type**: Web 服务（BFF）+ 部署配置 + 工具脚本

**Performance Goals**: 登录同步增加的 OM 调用与组数成正比：每个组一次按名读取，每个变更一次写入，外加一次读取用户当前团队。典型用户 1–3 个组。不设单独指标，沿用登录现有超时（OM 调用 15 s）

**Constraints**:
- 只在组织根团队之下的团队和职能团队范围内移出成员（FR-004）。
- 不扩大 BFF 服务账号的 OM 权限（FR-005）。
- 只请求 `organization:<alias>`，不请求裸 `organization`；多组织用户请求裸作用域会卡在选择页（research E4 第 3 项）。

**Scale/Scope**: 阶段一单租户，一个部署一个组织；示例约 10 名测试用户、十余个组

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| 原则 | 结论 | 说明 |
| --- | --- | --- |
| I 测试先行 | 通过 | 每项改动先写失败测试：同步规则写单元测试；组织校验写单元测试和临时 Keycloak 集成测试；`reason` 和审计改动写契约测试；成员同步写集群 OM 集成测试；两页登录用已开启组织的临时 Keycloak 复现。覆盖率不低于 80% |
| II 契约优先、不新增服务 | 通过 | 改动放在 BFF 现有边界内，不新增服务。契约变更向后兼容：`bff.yaml` 的 `/auth/error` `reason` 新增 `not_member`；`audit-event.json` 的 `resource.kind` 新增 `team`，并新增可选字段 `reason`。都先改契约、先写契约测试 |
| III 开源与许可 | 通过 | 不新增组件；Keycloak Organizations 是已锁定版本的内置能力 |
| IV 最小权限与审计 | 通过 | 组织取自签名令牌（租户规则）；不新增权限；被拒绝的登录、跳过的组、多组织情况都写审计；测试账号的组织成员关系只在测试模式建立 |
| V 可观测性 | 通过 | 日志用结构化 JSON 并带 trace_id（沿用现有 logger 和审计 logger） |
| VI 集成方式 | 通过 | Keycloak 走第一级（配置）：映射器写进 `contexture.yaml`，组织成员关系用管理接口。OM 只用公开接口。不打补丁 |
| VII 不新增实体 | 通过 | 复用 Keycloak 的组织、组、角色和 OM 的团队、成员关系，不新增持久化实体。团队名派生规则是纯函数（data-model），不是新模型 |
| 原型先行 | 不适用（说明） | 不新增页面。登录失败页只多一种原因和一段文案，沿用现有布局。Keycloak 两页登录由官方模板加织境主题渲染，主题已同时处理用户名和密码节点。e2e 会核对两页的外观，有问题在主题 CSS 和 JS 内修。已在 spec 概要中向负责人说明不需要原型 |
| 验收文档 | 计划中 | `tasks.md` 最后阶段写 `acceptance.md` |

Phase 1 设计后复核：仍全部通过，无需填写 Complexity Tracking。

## Project Structure

### Documentation (this feature)

```text
specs/044-identity-alignment/
├── plan.md              # 本文件
├── research.md          # 调研（R0–R12）+ R13 plan 阶段决定
├── data-model.md        # 派生规则、同步范围与审计事件（无新增持久化实体）
├── quickstart.md        # 验证指南
├── contracts/
│   ├── team-name-derivation.md   # 组路径 → OM 团队名（供另行初始化特性共用）
│   └── changes.md                # bff.yaml 与 audit-event.json 的改动说明
├── org-draft.md         # 示例配置与夹具（测试环境）
├── checklists/requirements.md
└── tasks.md             # $speckit-tasks 产出
```

### Source Code (repository root)

```text
services/bff/src/contexture_bff/
├── settings.py                 # 新增必填 keycloak_organization（CTX_KEYCLOAK_ORGANIZATION）
├── adapters/keycloak.py        # 授权请求的 scope 加 organization:<alias>
├── adapters/om_users.py        # sync 增加组织团队的成员同步（加入/移出/跳过）
├── identity.py                 # 新增：组织校验、组路径 → 团队名（纯函数）
├── audit.py                    # 新增登录类审计事件构造
└── api/auth.py, api/deps.py    # 回调与刷新：先校验组织，再同步；不通过时 reason=not_member

services/bff/tests/{unit,contract,integration}/   # 先写的测试
contracts/openapi/bff.yaml                        # reason 枚举 + not_member
contracts/schemas/audit-event.json                # resource.kind + team；可选 reason
apps/web/src/pages/LoginFailurePage.tsx, i18n/zh-CN.ts  # not_member 文案
deploy/components/keycloak/config/contexture.yaml       # contexture-bff 组路径映射器
deploy/charts/bff/values.yaml + 环境 values              # CTX_KEYCLOAK_ORGANIZATION
tools/keycloak_test_org.py（新增，测试专用）+ tools/seed.py 调用  # 示例组织与测试账号成员关系
tests/support/keycloak.py                          # submit_login 支持两页登录
tests/e2e/                                          # 两页登录与非成员拒绝的 e2e
```

**Structure Decision**: 沿用现有单仓库结构，改动集中在 BFF、契约、部署配置和测试支持；只新增一个测试专用工具脚本。不改 `tools/cloud`：`cloud-seed` 已经调用 `tools.seed`。

## Complexity Tracking

无违例，不填写。
