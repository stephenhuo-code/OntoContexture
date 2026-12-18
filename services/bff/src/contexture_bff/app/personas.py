"""Authorized in-memory projections. No stored copies or permission grants."""

import hashlib
import json
from typing import Any

from contexture_bff.adapters.om_client import OmClient
from contexture_bff.adapters.om_personas import checked_entity, collisions, directory, incomplete
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError


def direct_users(row: dict[str, Any]) -> list[dict[str, Any]] | None:
    users = row.get("users")
    if not isinstance(users, list):
        return None
    unique = {}
    for user in users:
        try:
            ref = checked_entity(user)
        except ContextureError:
            return None
        if ref.get("type") != "user" or ref.get("deleted"):
            return None
        unique[ref["id"]] = {
            k: ref[k]
            for k in ("id", "type", "name", "displayName", "fullyQualifiedName")
            if ref.get(k) is not None
        }
    return list(unique.values())


def reference(row: dict[str, Any], duplicates: set[str]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "type": "persona",
        "name": row["name"],
        "displayName": row.get("displayName"),
        "nameCollision": row["id"] in duplicates,
    }


def project(row: dict[str, Any], duplicates: set[str], *, detail: bool = False) -> dict[str, Any]:
    users = direct_users(row)
    result = reference(row, duplicates)
    result.update(
        description=row.get("description"),
        systemDefault=row["default"],
        directCount=len(users) if users is not None else None,
    )
    if detail:
        result.update(directMembers=users, canEdit=False, canManageMembers=False)
    return result


def default_row(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    if any(not isinstance(row.get("default"), bool) for row in rows):
        raise incomplete()
    marked = [r for r in rows if r["default"]]
    if len(marked) > 1:
        raise incomplete()
    return marked[0] if marked else None


def management_page(
    ctx: RequestContext, rows: list[dict[str, Any]], q: str, limit: int, after: str | None
) -> dict[str, Any]:
    default_row(rows)
    duplicates = collisions(rows)
    term = q.strip().lower()
    hits = [
        project(row, duplicates)
        for row in rows
        if any(term in (row.get(k) or "").lower() for k in ("name", "displayName", "description"))
    ]
    hits.sort(key=lambda r: (r["name"], r["id"]))
    # Recompute the boundary against this principal's complete projection on every request.
    state = json.dumps(
        [ctx.tenant_id, ctx.user_id, term, limit, hits], sort_keys=True, ensure_ascii=False
    )
    scope = hashlib.sha256(state.encode()).digest()

    def cursor(index: int) -> str:
        return hashlib.sha256(scope + str(index).encode()).hexdigest()

    start = 0
    if after is not None:
        start = next((i for i in range(limit, len(hits), limit) if cursor(i) == after), -1)
        if start < 0:
            raise ContextureError("persona.stale_page", "列表已变化，请从首页重试", status_code=409)
    end = start + limit
    result: dict[str, Any] = {
        "items": hits[start:end],
        "canCreate": False,
        "canCreateWithMembers": False,
    }
    if end < len(hits):
        result["next"] = cursor(end)
    return result


async def detail(om: OmClient, ctx: RequestContext, key: str) -> dict[str, Any]:
    rows = await directory(om, ctx)
    default_row(rows)
    original = next((row for row in rows if row["id"] == key), None)
    if original is None:
        raise ContextureError("persona.not_found", "找不到该 Persona", status_code=404)
    row = checked_entity(
        await om.request(
            ctx,
            "GET",
            f"/personas/{key}",
            params={"fields": "users"},
            persona=False,
            domain_rule="none",
        )
    )
    if any(row.get(k) != original.get(k) for k in ("id", "name", "displayName", "default")):
        raise incomplete()
    return project(row, collisions(rows), detail=True)
