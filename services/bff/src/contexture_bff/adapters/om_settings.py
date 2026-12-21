"""个人空间只读授权依据，统一使用本人委托和固定资源路径。"""

from typing import Any, Protocol
from uuid import UUID

from contexture_bff.adapters.om_client import DomainRule
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError


class SettingsReader(Protocol):
    async def request(
        self,
        ctx: RequestContext,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        persona: bool = True,
        domain_rule: DomainRule = "auto",
    ) -> Any: ...


async def read_self(om: SettingsReader, ctx: RequestContext, fields: str = "") -> dict[str, Any]:
    body = await om.request(
        ctx,
        "GET",
        "/users/loggedInUser",
        params={"fields": fields} if fields else None,
        persona=False,
        domain_rule="none",
    )
    if not isinstance(body, dict) or not isinstance(body.get("id"), str):
        raise ContextureError("settings.identity_unknown", "无法核实本人资料", status_code=503)
    try:
        uuid = UUID(body["id"])
    except ValueError as exc:
        raise ContextureError(
            "settings.identity_unknown", "无法核实本人身份", status_code=503
        ) from exc
    verify_subject(ctx, body)
    return {**body, "id": str(uuid)}


def verify_subject(ctx: RequestContext, body: dict[str, Any]) -> None:
    if (
        not ctx.username
        or body.get("name") != ctx.username
        or body.get("deleted")
        or body.get("isBot")
        or body.get("identityProviderSubject") not in (None, ctx.user_id)
    ):
        raise ContextureError("authz.denied", "无法核实本人身份", status_code=403)


async def permitted(
    om: SettingsReader,
    ctx: RequestContext,
    resource: str,
    operations: set[str],
    entity_id: str | None = None,
) -> bool | None:
    path = f"/permissions/{resource}"
    if entity_id is not None:
        path += f"/{UUID(entity_id)}"
    try:
        result = await om.request(ctx, "GET", path, persona=False)
    except ContextureError as exc:
        return False if exc.status_code == 403 else None
    if not isinstance(result, dict) or result.get("resource") != resource:
        return None
    rows = result.get("permissions")
    if not isinstance(rows, list):
        return None
    values = []
    for op in operations:
        matches = [
            r.get("access") for r in rows if isinstance(r, dict) and r.get("operation") == op
        ]
        values.append(matches[0] if len(matches) == 1 else None)
    if "allow" in values:
        return True
    return False if all(v in ("deny", "notAllow") for v in values) else None


def _rows(data: dict[str, Any], key: str) -> list[dict[str, Any]]:
    rows = data.get(key)
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError(key)
    return rows


def _ref(data: Any, kind: str) -> dict[str, str]:
    if (
        not isinstance(data, dict)
        or data.get("type") != kind
        or not isinstance(data.get("id"), str)
    ):
        raise ValueError(kind)
    ref = {"type": kind, "id": str(UUID(data["id"]))}
    for key in ("name", "displayName", "fullyQualifiedName"):
        if isinstance(data.get(key), str):
            ref[key] = data[key]
    return ref


def refs(data: dict[str, Any], key: str, kind: str) -> list[dict[str, str]]:
    return [_ref(row, kind) for row in _rows(data, key)]


def _operations(data: dict[str, Any], key: str) -> list[str]:
    ops = data.get(key)
    if not isinstance(ops, list) or not all(isinstance(x, str) and x for x in ops):
        raise ValueError(key)
    return sorted(set(ops))


def _policies(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    policies: list[dict[str, Any]] = []
    for item in rows:
        rules = _rows(item, "rules")
        groups: dict[str, set[str]] = {"allow": set(), "deny": set()}
        for rule in rules:
            effect = rule.get("effect")
            if not isinstance(effect, str) or effect.lower() not in groups:
                raise ValueError("effect")
            groups[effect.lower()].update(_operations(rule, "operations"))
        policies.append(
            {
                "policy": _ref(item.get("policy"), "policy"),
                "ruleCount": len(rules),
                "allowedOperations": sorted(groups["allow"]),
                "deniedOperations": sorted(groups["deny"]),
            }
        )
    return policies


def permission_digest(info: Any, user_id: str) -> dict[str, Any]:
    if (
        not isinstance(info, dict)
        or not isinstance(info.get("user"), dict)
        or info["user"].get("id") != user_id
    ):
        raise ValueError("user")
    summary = info.get("summary")
    if not isinstance(summary, dict):
        raise ValueError("summary")
    grants: list[dict[str, Any]] = []

    def grant(
        source: str,
        path: list[dict[str, str]],
        role: dict[str, str] | None,
        policies: list[dict[str, Any]],
    ) -> None:
        grants.append(
            {"source": source, "teamPath": path, "role": role, "policies": _policies(policies)}
        )

    for row in _rows(info, "directRoles"):
        grant("direct", [], _ref(row.get("role"), "role"), _rows(row, "policies"))
    for team in _rows(info, "teamPermissions"):
        path = refs(team, "teamHierarchy", "team") or [_ref(team.get("team"), "team")]
        for role in _rows(team, "rolePermissions"):
            grant("teamRole", path, _ref(role.get("role"), "role"), _rows(role, "policies"))
        direct = _rows(team, "directPolicies")
        if direct:
            grant("teamPolicy", path, None, direct)
    result: dict[str, Any] = {"status": "ready", "grants": grants}
    for key in ("totalRoles", "totalPolicies", "totalRules", "teamCount"):
        value = summary.get(key)
        if type(value) is not int or value < 0:
            raise ValueError(key)
        result[key] = value
    policies = [p for g in grants for p in g["policies"]]
    if sum(p["ruleCount"] for p in policies) != result["totalRules"]:
        raise ValueError("totalRules")
    for key, field in (
        ("effectiveOperations", "allowedOperations"),
        ("deniedOperations", "deniedOperations"),
    ):
        result[key] = _operations(summary, key)
        if set(result[key]) != {op for p in policies for op in p[field]}:
            raise ValueError(key)
    return result
