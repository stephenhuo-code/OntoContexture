"""Authorized in-memory projections. No stored copies or permission grants."""

import hashlib
import json
from typing import Any
from uuid import UUID

from contexture_bff.adapters.om_client import OmClient
from contexture_bff.adapters.om_members import Directory, DirectoryGet
from contexture_bff.adapters.om_personas import checked_entity, collisions, directory, incomplete
from contexture_bff.adapters.om_shell import Resolution, ShellService
from contexture_bff.app.member_access import Visibility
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
        projected = {
            k: ref[k]
            for k in ("id", "type", "name", "displayName", "fullyQualifiedName")
            if ref.get(k) is not None
        }
        if unique.setdefault(ref["id"], projected) != projected:
            return None
    return list(unique.values())


def reference(row: dict[str, Any], duplicates: set[str]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "type": "persona",
        "name": row["name"],
        "displayName": row.get("displayName"),
        "nameCollision": row["id"] in duplicates,
    }


def project(
    row: dict[str, Any], duplicates: set[str], users: list[dict[str, Any]] | None
) -> dict[str, Any]:
    result = reference(row, duplicates)
    result.update(
        description=row.get("description"),
        systemDefault=row["default"],
        directCount=len(users) if users is not None else None,
    )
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
    matching = sorted(
        (
            row
            for row in rows
            if any(
                term in (row.get(k) or "").lower() for k in ("name", "displayName", "description")
            )
        ),
        key=lambda row: (row["name"], row["id"]),
    )
    hits = []
    snapshots = []
    for row in matching:
        users = direct_users(row)
        item = project(row, duplicates, users)
        hits.append(item)
        snapshots.append(
            [item, sorted(user["id"] for user in users) if users is not None else None]
        )
    # A replacement may change the direct roster without changing the count.
    scope = digest(ctx, "directory", term, limit, snapshots).encode()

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


def digest(ctx: RequestContext, scope: str, *values: object) -> str:
    """Comparison only. Never an authorization credential or an OM condition."""
    state = json.dumps(
        [ctx.tenant_id, ctx.user_id, scope, *values], sort_keys=True, ensure_ascii=False
    )
    return hashlib.sha256(state.encode()).hexdigest()


async def checked_single(
    om: OmClient, ctx: RequestContext, original: dict[str, Any], *, members: bool
) -> tuple[dict[str, Any], float | None]:
    raw, tag = await om.request_versioned(
        ctx,
        f"/personas/{original['id']}",
        params={"fields": "users"} if members else None,
        persona=False,
        domain_rule="none",
    )
    row = checked_entity(raw)
    default_row([row])
    if any(
        row.get(k) != original.get(k) for k in ("id", "name", "displayName", "default", "version")
    ):
        raise incomplete()
    return row, tag.version if tag else None


async def system_state(om: OmClient, ctx: RequestContext) -> dict[str, Any]:
    rows = await directory(om, ctx)
    original = default_row(rows)
    state: dict[str, Any] = {"current": None, "canChange": False}
    if original is None:
        # A missing version is not evidence of a stable empty selection.
        if rows and all(
            type(row.get("version")) in (int, float) and 0 <= row["version"] < 1e7 for row in rows
        ):
            versions = sorted((row["id"], row["version"]) for row in rows)
            state["baseline"] = digest(ctx, "system-default", None, versions)
    else:
        row, version = await checked_single(om, ctx, original, members=False)
        state["current"] = reference(row, collisions(rows))
        if version is not None:
            state["baseline"] = digest(ctx, "system-default", state["current"], version)
    return state


async def detail(om: OmClient, ctx: RequestContext, key: str) -> dict[str, Any]:
    rows = await directory(om, ctx)
    default_row(rows)
    original = next((row for row in rows if row["id"] == key), None)
    if original is None:
        raise ContextureError("persona.not_found", "找不到该 Persona", status_code=404)
    row, version = await checked_single(om, ctx, original, members=True)
    users = direct_users(row)
    result = project(row, collisions(rows), users)
    result.update(directMembers=users, canEdit=False, canManageMembers=False)
    if version is not None and users is not None:
        result["baseline"] = digest(
            ctx,
            "detail",
            key,
            version,
            row["name"],
            row.get("displayName"),
            row.get("description"),
            row["default"],
            sorted(user["id"] for user in users),
        )
    return result


async def member_target(
    ctx: RequestContext,
    get: DirectoryGet,
    before: list[UUID] | None,
    add: list[UUID],
    remove: list[UUID],
    *,
    member_users: Visibility,
) -> list[UUID]:
    """Validate a full direct snapshot and delta. This grants no write authority."""
    if member_users == "denied":
        raise ContextureError("authz.denied", "无权查看成员", status_code=403)
    if member_users != "visible" or before is None or len(before) != len(set(before)):
        raise ContextureError("persona.members_unknown", "无法核实成员名单", status_code=503)
    additions, removals = set(add), set(remove)
    if (not add and not remove) or len(additions | removals) != len(add) + len(remove):
        raise ContextureError("persona.invalid_members", "成员变更重复或为空", status_code=422)
    current = set(before)
    if additions & current or not removals <= current:
        raise ContextureError("persona.members_changed", "名单已变化，请重新核对", status_code=409)
    directory = Directory(ctx, get)
    for key in [*add, *remove]:
        await directory.entity("user", str(key))
    return [key for key in before if key not in removals] + add


async def load_current_persona(
    svc: ShellService,
    ctx: RequestContext,
    *,
    persona_id: str | None,
    persona_state: str | None,
) -> tuple[dict[str, Any], Resolution]:
    """042 本人入口与管理后刷新复用同一次已核身份的单体读取。"""
    user = await svc.load_user(ctx)
    resolution = await svc.resolve(ctx, user, persona_id=persona_id, persona_state=persona_state)
    return user, resolution
