"""042 AI 视图外壳：会话初始化、当前 Persona 与当前领域（research R3–R5）。

全部以用户委托令牌调用 OpenMetadata，数据只来自 OM；身份读取先于 Persona 确定，显式不带 Persona 头、
不按领域过滤（om-client-rules 第 2 节、第 3 节第 1、5 行）。
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote
from uuid import UUID

from contexture_bff.adapters.om_client import OmClient, WriteOutcome
from contexture_bff.adapters.om_personas import checked_entity
from contexture_bff.adapters.om_settings import verify_subject
from contexture_bff.audit import audit_write
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError

USER_FIELDS = "personas,defaultPersona,defaultDomain,teams,inheritedPersonas"
# 默认导航：OM AI 模式一级模块标识（research R1），无“更多”节点
DEFAULT_MODULES = ("home", "explore", "connections", "govern", "context-center")


def persona_ref(p: dict[str, Any]) -> dict[str, Any]:
    """OM EntityReference → 契约 PersonaRef。"""
    fqn = p.get("fullyQualifiedName")
    if not isinstance(fqn, str) or not fqn.strip():
        raise ContextureError("upstream.rejected", "Persona 缺少有效的完整限定名", status_code=502)
    return {
        **(
            {"fixedName": p["name"], "disambiguate": p["_held_duplicate"]}
            if "_held_duplicate" in p
            else {}
        ),
        "id": p["id"],
        "fqn": fqn,
        "name": p.get("displayName") or p["name"],
    }


def domain_ref(d: dict[str, Any]) -> dict[str, Any]:
    return {"fqn": d["fullyQualifiedName"], "name": d.get("displayName") or d["name"]}


def holdings(user: dict[str, Any]) -> list[dict[str, Any]]:
    """持有集合 = 直接分配 ∪ 团队继承（FR-030），按 id 去重，直接分配在前；不含本人默认值。"""
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for p in [*(user.get("personas") or []), *(user.get("inheritedPersonas") or [])]:
        if p["id"] not in seen:
            seen.add(p["id"])
            out.append(persona_ref(p))
    return out


@dataclass(frozen=True)
class Resolution:
    current: dict[str, Any]  # 契约 CurrentPersona
    persona_id: str | None  # 写入会话行
    persona_state: str | None


def resolve_persona(
    user: dict[str, Any],
    *,
    system_default: bool,
    persona_id: str | None = None,
    persona_state: str | None = None,
) -> Resolution:
    """当前 Persona 判定（data-model 3.1）；system_default：defaultPersona 是否为系统默认。"""
    held = holdings(user)
    by_id = {p["id"]: p for p in held}
    default = user.get("defaultPersona")
    valid_default = (
        by_id.get(default["id"])
        if default and default["id"] in by_id and not system_default
        else None
    )

    if persona_state == "selected" and persona_id in by_id:
        return Resolution(
            {"state": "selected", "persona": by_id[persona_id]}, persona_id, "selected"
        )
    if persona_state == "deferred" and len(held) >= 2 and valid_default is None:
        return Resolution({"state": "unselected", "needsChoice": False}, None, "deferred")
    # 新会话或会话内选择已失效：清空会话列后重算
    if valid_default is not None:
        return Resolution(
            {"state": "selected", "persona": valid_default}, valid_default["id"], None
        )
    if len(held) == 1:
        return Resolution({"state": "selected", "persona": held[0]}, held[0]["id"], None)
    if len(held) >= 2:
        return Resolution({"state": "unselected", "needsChoice": True}, None, None)
    return Resolution({"state": "none"}, None, None)


def default_navigation() -> dict[str, Any]:
    return {"source": "default", "items": [{"type": "module", "id": m} for m in DEFAULT_MODULES]}


# OM 侧栏定制中“更多”节点的标识（research R2）
MORE = "more"
# 分页读取 OM 列表（领域层级、Persona）时的每页条数
HIERARCHY_PAGE = 100


def _valid_sidebar(items: Any) -> bool:
    if not isinstance(items, list):
        return False
    for item in items:
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("id"), str)
            or not item["id"].strip()
        ):
            return False
        if item.get("children") is not None and not _valid_sidebar(item["children"]):
            return False
    return True


def apply_navigation(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """FR-042 / research R2：OM 文档 askCollateSidebar → 侧栏节点。

    按保存顺序；隐藏项、未知 id 丢弃；隐藏或无可见子项的“更多”不显示；
    从未在定制中出现（顶层或“更多”内、无论是否隐藏）的织境模块按默认顺序追加到末尾。
    """
    known = set(DEFAULT_MODULES)
    seen: set[str] = set()
    shown: set[str] = set()
    out: list[dict[str, Any]] = []
    for item in items:
        iid = str(item.get("id"))
        if iid == MORE:
            children = item.get("children") or []
            seen.update(str(c.get("id")) for c in children)
            if item.get("isHidden"):
                continue
            visible = [
                c["id"]
                for c in children
                if c.get("id") in known and not c.get("isHidden") and c["id"] not in shown
            ]
            shown.update(visible)
            if visible:
                out.append({"type": MORE, "children": visible})
            continue
        seen.add(iid)
        if iid in known and not item.get("isHidden") and iid not in shown:
            shown.add(iid)
            out.append({"type": "module", "id": iid})
    out.extend({"type": "module", "id": m} for m in DEFAULT_MODULES if m not in seen)
    return out


def _merge_unknown(
    stored: list[dict[str, Any]], edited: list[dict[str, Any]], known: set[str]
) -> list[dict[str, Any]]:
    """把原列表中的未知项插回其原位置：紧跟其前一个已知项；原在首位则置首（data-model 3.4）。"""
    anchored: dict[str | None, list[dict[str, Any]]] = {}
    anchor: str | None = None
    for item in stored:
        iid = str(item.get("id"))
        if iid in known:
            anchor = iid
        else:
            anchored.setdefault(anchor, []).append(item)
    out = list(anchored.pop(None, []))
    for item in edited:
        out.append(item)
        out.extend(anchored.pop(str(item.get("id")), []))
    for rest in anchored.values():  # 前一个已知项已不在编辑器输出中：放到末尾
        out.extend(rest)
    return out


def merge_navigation(
    stored: list[dict[str, Any]] | None, edited: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """编辑器输出（只含已知项与“更多”）与原文档合并，原样保留织境不认识的项及其位置。"""
    if not stored:
        return edited
    known = {*DEFAULT_MODULES, MORE}
    old_more = next((i for i in stored if i.get("id") == MORE), None)
    merged = _merge_unknown(stored, edited, known)
    if old_more is None:
        return merged
    out: list[dict[str, Any]] = []
    for item in merged:
        if item.get("id") == MORE:
            children = _merge_unknown(
                old_more.get("children") or [], item.get("children") or [], known
            )
            item = {**item, "children": children}
        out.append(item)
    return out


def domain_node(d: dict[str, Any]) -> dict[str, Any]:
    return {**domain_ref(d), "children": [domain_node(c) for c in d.get("children") or []]}


@dataclass(frozen=True)
class SwitchResult:
    resolution: Resolution
    saved: bool
    reason: str | None  # write_failed / not_persisted


class ShellService:
    def __init__(self, om: OmClient) -> None:
        self.om = om
        self.navigation_directory: (
            Callable[[OmClient, RequestContext], Awaitable[list[dict[str, Any]]]] | None
        ) = None
        self.collisions: Callable[[list[dict[str, Any]]], set[str]] | None = None

    async def load_user(self, ctx: RequestContext) -> dict[str, Any]:
        user = await self.om.request(
            ctx,
            "GET",
            "/users/loggedInUser",
            params={"fields": USER_FIELDS},
            persona=False,
            domain_rule="none",
        )
        if not isinstance(user, dict):
            raise ContextureError("upstream.rejected", "本人信息不完整", status_code=502)
        return self.checked_personas(ctx, user)

    def checked_personas(self, ctx: RequestContext, user: dict[str, Any]) -> dict[str, Any]:
        """个人资料与外壳使用相同的完整性、直接分配优先和判重规则。"""
        verify_subject(ctx, user)
        try:
            user = user.copy()
            user["id"] = str(UUID(str(user.get("id"))))
            default = user.get("defaultPersona")
            if default is not None:
                if not isinstance(default, dict) or default.get("type") != "persona":
                    raise ValueError("defaultPersona")
                user["defaultPersona"] = {**default, "id": str(UUID(str(default.get("id"))))}
            for key in ("personas", "inheritedPersonas"):
                refs = user.get(key)
                if not isinstance(refs, list) or any(
                    not isinstance(ref, dict) or ref.get("type") != "persona" or ref.get("deleted")
                    for ref in refs
                ):
                    raise ValueError(key)
                user[key] = [checked_entity(ref) for ref in refs]
        except ValueError as exc:
            raise ContextureError(
                "upstream.rejected", "无法核实本人及 Persona 持有关系", status_code=502
            ) from exc
        if self.collisions:
            # 仅完整持有集合判重。直接和继承重复引用以直接分配为准。
            held = {row["id"]: row for row in [*user["inheritedPersonas"], *user["personas"]]}
            duplicates = self.collisions(list(held.values()))
            user = {
                **user,
                **{
                    key: [{**row, "_held_duplicate": row["id"] in duplicates} for row in user[key]]
                    for key in ("personas", "inheritedPersonas")
                },
            }
        return user

    async def is_system_default(self, ctx: RequestContext, persona_id: str) -> bool:
        persona = await self.om.request(
            ctx, "GET", f"/personas/{persona_id}", persona=False, domain_rule="none"
        )
        if (
            not isinstance(persona, dict)
            or persona.get("id") != persona_id
            or not isinstance(persona.get("default"), bool)
        ):
            raise ContextureError("upstream.rejected", "无法核实系统默认 Persona", status_code=502)
        return persona["default"] is True

    async def resolve(
        self,
        ctx: RequestContext,
        user: dict[str, Any],
        *,
        persona_id: str | None,
        persona_state: str | None,
    ) -> Resolution:
        default = user.get("defaultPersona")
        held_ids = {p["id"] for p in holdings(user)}
        system_default = bool(
            default
            and default["id"] in held_ids
            and await self.is_system_default(ctx, default["id"])
        )
        return resolve_persona(
            user, system_default=system_default, persona_id=persona_id, persona_state=persona_state
        )

    async def _navigation_persona(self, ctx: RequestContext, persona_id: str) -> dict[str, Any]:
        entity = checked_entity(
            await self.om.request(
                ctx, "GET", f"/personas/{persona_id}", persona=False, domain_rule="none"
            )
        )
        if entity["id"] != persona_id.lower():
            raise ContextureError("upstream.rejected", "Persona 与请求目标不符", status_code=502)
        return entity

    async def persona(self, ctx: RequestContext, persona_id: str) -> dict[str, Any]:
        return persona_ref(await self._navigation_persona(ctx, persona_id))

    async def _navigation_document(self, ctx: RequestContext, fqn: str) -> dict[str, Any] | None:
        """仅明确的文档 404 可视为不存在，禁止以空响应推断创建。"""
        try:
            doc = await self.om.request(
                ctx, "GET", f"/docStore/name/persona.{quote(fqn, safe='.')}", domain_rule="none"
            )
        except ContextureError as exc:
            if exc.status_code == 404 and exc.code == "upstream.not_found":
                return None
            raise
        if (
            not isinstance(doc, dict)
            or doc.get("fullyQualifiedName") != f"persona.{fqn}"
            or doc.get("entityType", "page") != "page"
            or doc.get("deleted")
        ):
            raise ContextureError("upstream.rejected", "导航文档与请求目标不符", status_code=502)
        try:
            doc_id = str(UUID(str(doc.get("id"))))
        except ValueError as exc:
            raise ContextureError("upstream.rejected", "导航文档标识无效", status_code=502) from exc
        data = doc.get("data", {})
        if not isinstance(data, dict) or not _valid_sidebar(data.get("askCollateSidebar", [])):
            raise ContextureError("upstream.rejected", "导航文档结构无效", status_code=502)
        return {**doc, "id": doc_id}

    async def read_navigation(
        self, ctx: RequestContext, persona: dict[str, Any] | None
    ) -> dict[str, Any]:
        """读取 Persona 的侧栏定制（research R2）：404 → 默认导航；其他错误 → 默认导航并附错误。"""
        if persona is None:
            return default_navigation()
        try:
            doc = await self._navigation_document(ctx, persona["fqn"])
        except ContextureError as exc:
            return {
                **default_navigation(),
                "source": "fallback_error",
                "error": {"code": exc.code, "message": exc.message, "trace_id": ctx.trace_id},
            }
        raw = ((doc or {}).get("data") or {}).get("askCollateSidebar") if doc else None
        if not isinstance(raw, list):
            return default_navigation()
        return {"source": "persona", "items": apply_navigation(raw), "raw": raw}

    async def _patch_user(
        self, ctx: RequestContext, user: dict[str, Any], ops: list[dict[str, Any]]
    ) -> None:
        path = f"/users/{user['id']}"
        audit_write(ctx, method="PATCH", path=f"openmetadata:{path}")
        await self.om.request(ctx, "PATCH", path, patch=ops, persona=False, domain_rule="none")

    async def switch_persona(
        self, ctx: RequestContext, persona_id: str
    ) -> tuple[dict[str, Any], SwitchResult]:
        """data-model 3.2：核对最新持有 → 写默认 Persona → 读回。返回（最新用户, 结果）。

        持有核对失败抛 shell.persona_not_held（409，details.personas 为最新列表），不写 OM。
        写入失败或读回不一致时仍切换（savedAsDefault = false）。
        """
        user = await self.load_user(ctx)
        held = holdings(user)
        target = next((p for p in held if p["id"] == persona_id), None)
        if target is None:
            raise ContextureError(
                "shell.persona_not_held",
                "你已不再持有所选 Persona",
                status_code=409,
                details={"personas": held},
            )
        resolution = Resolution({"state": "selected", "persona": target}, persona_id, "selected")
        op = {
            "op": "add",
            "path": "/defaultPersona",
            "value": {"id": persona_id, "type": "persona"},
        }
        try:
            await self._patch_user(ctx, user, [op])
        except ContextureError:
            return user, SwitchResult(resolution, False, "write_failed")
        try:
            latest = await self.load_user(ctx)
        except ContextureError as exc:
            if exc.code == "authz.denied":
                raise
            return user, SwitchResult(resolution, False, "write_failed")
        if latest["id"] != user["id"]:
            raise ContextureError("authz.denied", "本人身份不一致", status_code=403)
        user = latest
        refreshed = holdings(user)
        if not any(p["id"] == persona_id for p in refreshed):
            raise ContextureError(
                "shell.persona_not_held",
                "你已不再持有所选 Persona",
                status_code=409,
                details={"personas": refreshed},
            )
        # OM 读取时把“无本人默认值”回落为系统默认，读回无法区分是否真正保存；
        # 且系统默认 Persona 按 FR-036 视为无默认值，因此所选为系统默认时一律视为未保存。
        saved = (user.get("defaultPersona") or {}).get("id") == persona_id
        if saved:
            try:
                saved = not await self.is_system_default(ctx, persona_id)
            except ContextureError:
                # PATCH 已被 OM 接受，只是无法确认是否为系统默认：切换照常生效，按未保存报告
                saved = False
        return user, SwitchResult(resolution, saved, None if saved else "not_persisted")

    async def list_domains(self, ctx: RequestContext) -> list[dict[str, Any]]:
        """领域层级（research R13）：本人身份、不按领域过滤，分页取完。"""
        out: list[dict[str, Any]] = []
        offset = 0
        while True:
            page = await self.om.request(
                ctx,
                "GET",
                "/domains/hierarchy",
                params={"limit": HIERARCHY_PAGE, "offset": offset},
                persona=False,
                domain_rule="none",
            )
            data = (page or {}).get("data") or []
            out.extend(domain_node(d) for d in data)
            total = ((page or {}).get("paging") or {}).get("total", 0)
            offset += len(data)
            if not data or offset >= total:
                return out

    async def apply_domain(
        self, ctx: RequestContext, domain_fqn: str | None
    ) -> dict[str, Any] | None:
        """写 defaultDomain（null 时移除）并读回确认（FR-038）；返回 DomainRef 或 None。"""
        user = await self.load_user(ctx)
        if domain_fqn is None:
            ops: list[dict[str, Any]] = [{"op": "remove", "path": "/defaultDomain"}]
        else:
            domain = await self.om.request(
                ctx,
                "GET",
                f"/domains/name/{quote(domain_fqn, safe='.')}",
                allow_404=True,
                persona=False,
                domain_rule="none",
            )
            if not domain:
                raise ContextureError(
                    "shell.domain_not_found", "所选领域不存在或不可见", status_code=404
                )
            ops = [
                {
                    "op": "add",
                    "path": "/defaultDomain",
                    "value": {"id": domain["id"], "type": "domain"},
                }
            ]
        await self._patch_user(ctx, user, ops)
        saved = (await self.load_user(ctx)).get("defaultDomain")
        if (saved or {}).get("fullyQualifiedName") != domain_fqn:
            raise ContextureError(
                "upstream.rejected", "OpenMetadata 未保存默认领域", status_code=502
            )
        return domain_ref(saved) if saved else None

    async def save_navigation(
        self, ctx: RequestContext, persona_id: str, edited: list[dict[str, Any]]
    ) -> tuple[WriteOutcome, dict[str, Any]]:
        """FR-044：读原文档 → 合并 → 校验 → PATCH 或 POST（以管理员本人身份）。"""
        entity = await self._navigation_persona(ctx, persona_id)
        persona = persona_ref(entity)
        fqn = persona["fqn"]
        doc = await self._navigation_document(ctx, fqn)
        data = (doc or {}).get("data")
        stored = (data or {}).get("askCollateSidebar") if isinstance(data, dict) else None
        merged = merge_navigation(stored if isinstance(stored, list) else None, edited)
        if not apply_navigation(merged):
            raise ContextureError(
                "shell.navigation_all_hidden", "至少保留一个可见的导航项", status_code=422
            )
        if doc is not None:
            path = f"/docStore/{doc['id']}"
            op = (
                {"op": "add", "path": "/data/askCollateSidebar", "value": merged}
                if isinstance(data, dict)
                else {"op": "add", "path": "/data", "value": {"askCollateSidebar": merged}}
            )
            audit_write(ctx, method="PATCH", path=f"openmetadata:{path}")
            _, outcome = await self.om.request_write(ctx, "PATCH", path, patch=[op])
        else:
            body = {
                "name": f"{entity['name']}-{fqn}",
                "fullyQualifiedName": f"persona.{fqn}",
                "entityType": "page",
                "data": {"askCollateSidebar": merged},
            }
            audit_write(ctx, method="POST", path="openmetadata:/docStore")
            _, outcome = await self.om.request_write(ctx, "POST", "/docStore", json_body=body)
        # 只返回本人读到的实际配置。等待审批和异步结果保留当时生效值。
        navigation = await self.read_navigation(ctx, persona)
        if outcome.status == "completed" and (
            navigation.get("source") != "persona" or navigation.get("raw") != merged
        ):
            raise ContextureError(
                "shell.navigation_unconfirmed", "未确认导航已保存，请重新读取配置", status_code=502
            )
        return outcome, navigation

    async def open_task_count(self, ctx: RequestContext) -> int:
        """FR-051：本人身份、当前领域内可见的未结任务总数（只取 1 行，读 paging.total）。"""
        page = await self.om.request(
            ctx, "GET", "/tasks/visible", params={"statusGroup": "open", "limit": 1}
        )
        total = ((page or {}).get("paging") or {}).get("total")
        if not isinstance(total, int):
            # 不伪造 0（宪法：出错如实报告）
            raise ContextureError(
                "upstream.rejected", "OpenMetadata 未返回未结任务总数", status_code=502
            )
        return total

    async def list_personas(self, ctx: RequestContext) -> list[dict[str, Any]]:
        """编辑器的 Persona 列表：OM 全部 Persona（同 OM 设置 → Personas），分页取完。"""
        if self.navigation_directory:
            return await self.navigation_directory(self.om, ctx)
        # 046 尚未装配时仅保留原 042 行为，不推断跨页重名。
        out: list[dict[str, Any]] = []
        offset = 0
        while True:
            page = await self.om.request(
                ctx,
                "GET",
                "/personas",
                params={"limit": HIERARCHY_PAGE, "offset": offset},
                persona=False,
                domain_rule="none",
            )
            data = (page or {}).get("data") or []
            out.extend(persona_ref(p) for p in data)
            offset += len(data)
            if not data or offset >= ((page or {}).get("paging") or {}).get("total", 0):
                return out
