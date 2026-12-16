"""042 AI 视图外壳：会话初始化、当前 Persona 与当前领域（research R3–R5）。

全部以用户委托令牌调用 OpenMetadata，数据只来自 OM；身份读取先于 Persona 确定，显式不带 Persona 头、
不按领域过滤（om-client-rules 第 2 节、第 3 节第 1、5 行）。
"""

from dataclasses import dataclass
from typing import Any

from contexture_bff.adapters.om_client import OmClient
from contexture_core.auth import RequestContext

USER_FIELDS = "personas,defaultPersona,defaultDomain,teams,inheritedPersonas"
# 默认导航：OM AI 模式一级模块标识（research R1），无“更多”节点
DEFAULT_MODULES = ("home", "explore", "connections", "govern", "context-center")


def persona_ref(p: dict[str, Any]) -> dict[str, Any]:
    """OM EntityReference → 契约 PersonaRef。"""
    return {
        "id": p["id"],
        "fqn": p.get("fullyQualifiedName") or p["name"],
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


class ShellService:
    def __init__(self, om: OmClient) -> None:
        self.om = om

    async def load_user(self, ctx: RequestContext) -> dict[str, Any]:
        user = await self.om.request(
            ctx,
            "GET",
            "/users/loggedInUser",
            params={"fields": USER_FIELDS},
            persona=False,
            domain_rule="none",
        )
        return user if isinstance(user, dict) else {}

    async def is_system_default(self, ctx: RequestContext, persona_id: str) -> bool:
        persona = await self.om.request(
            ctx, "GET", f"/personas/{persona_id}", persona=False, domain_rule="none"
        )
        return bool(isinstance(persona, dict) and persona.get("default"))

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
