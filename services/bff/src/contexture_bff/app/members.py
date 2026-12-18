"""047 目录和成员关系的可见投影。"""

import json
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

from contexture_bff.adapters.om_client import current_om_scope
from contexture_bff.adapters.om_members import (
    Directory,
    DirectoryGet,
    Row,
    entity_id,
    invalid,
    ref,
    rows,
)
from contexture_bff.app.member_access import Visibility
from contexture_bff.app.member_paging import page
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError

type Labels = Callable[[RequestContext], Awaitable[dict[str, Row]]]
type Access = dict[str, Visibility]


def ready(value: Any) -> Row:
    return {"state": "ready", "value": value}


def issue(exc: ContextureError) -> Row:
    if exc.status_code == 401:
        raise exc
    return {"state": "denied" if exc.status_code == 403 else "unavailable"}


async def user_rows(
    directory: Directory, access: Access, q: str, group: Row | None = None
) -> AsyncIterator[Row]:
    params: Row = {"isBot": "false"}
    if access.get("memberTeams") == "visible":
        params["fields"] = "teams"
    if group:
        params["team"] = group["name"]
    async for user in directory.scan("/users", **params):
        if user.get("isBot") is not False:
            continue
        item = ref(user, "user")
        if q and not any(q in str(item.get(k, "")).casefold() for k in ("name", "displayName")):
            continue
        if not await directory.visible("user", item["id"]):
            continue
        result: Row = {"user": item}
        if "fields" in params:
            try:
                teams = await directory.refs(user.get("teams"), "team")
            except ContextureError as exc:
                if group or exc.status_code == 401:
                    raise
            else:
                if group and not any(t["id"] == group["id"] for t in teams):
                    continue
                result["teams"] = teams
        yield result


def select(items: list[Row], visible: dict[str, Row]) -> list[Row]:
    selected: dict[str, Row] = {}
    for record in items:
        pid = entity_id(record)
        if record.get("deleted") or pid not in visible:
            continue
        label = visible[pid]
        if entity_id(label) != pid or not isinstance(label.get("nameCollision"), bool):
            raise invalid()
        selected[pid] = {**ref(label, "persona"), "disambiguate": label["nameCollision"]}
    return list(selected.values())


async def personas(directory: Directory, key: str, teams: list[Row], labels: Labels | None) -> Row:
    if not await directory.visible("user", key, full=True):
        return {"state": "denied"}
    user = await directory.entity("user", key, "personas")
    direct = rows(user.get("personas"))
    inherited = rows(user.get("inheritedPersonas"))
    if not direct and not inherited:
        return ready({"direct": [], "inherited": []})
    if labels is None:
        return {"state": "unavailable"}
    visible = await labels(directory.ctx)

    sources: dict[str, list[Row]] = {}
    for team in teams if inherited else []:
        try:
            group = await directory.entity("team", team["id"], "defaultPersona")
            default = group.get("defaultPersona")
            if group.get("teamType") == "Group" and isinstance(default, dict):
                sources.setdefault(entity_id(default), []).append(team)
        except ContextureError as exc:
            if exc.status_code == 401:
                raise
    return ready(
        {
            "direct": select(direct, visible),
            "inherited": [
                {"persona": p, "sources": sources.get(p["id"], [])}
                for p in select(inherited, visible)
            ],
        }
    )


async def detail(directory: Directory, key: str, access: Access, labels: Labels | None) -> Row:
    user = await directory.entity("user", key)
    result: Row = {"user": ref(user, "user")}
    if isinstance(user.get("description"), str):
        result["description"] = user["description"]
    teams: list[Row] = []
    if access.get("memberTeams") == "visible":
        try:
            team_data = await directory.entity("user", key, "teams")
            teams = await directory.refs(team_data.get("teams"), "team")
            result["teams"] = ready(teams)
        except ContextureError as exc:
            result["teams"] = issue(exc)
    else:
        result["teams"] = {
            "state": "denied" if access.get("memberTeams") == "denied" else "unavailable"
        }
    try:
        roles = await directory.entity("user", key, "roles")
        result["roles"] = ready(
            {
                "direct": await directory.refs(roles.get("roles"), "role"),
                "inherited": await directory.refs(roles.get("inheritedRoles"), "role"),
            }
        )
    except ContextureError as exc:
        result["roles"] = issue(exc)
    try:
        result["personas"] = await personas(directory, key, teams, labels)
    except ContextureError as exc:
        result["personas"] = issue(exc)
    return result


class MemberReader:
    def __init__(self, get: DirectoryGet, *, labels: Labels | None = None):
        self.get = get
        self.labels = labels

    async def __call__(
        self, ctx: RequestContext, operation: str, params: Row, access: Access
    ) -> Row:
        directory = Directory(ctx, self.get)
        if operation == "getMemberUser":
            return await detail(directory, str(params["userId"]), access, self.labels)
        if operation != "listMemberUsers":
            raise ContextureError("members.not_configured", "未配置团队读取", status_code=503)
        q = (params.get("q") or "").strip().casefold()
        current = current_om_scope.get()
        scope = json.dumps(
            [
                ctx.tenant_id,
                ctx.user_id,
                current.persona_id if current else None,
                access,
                operation,
                q,
            ],
            sort_keys=True,
        )
        items, cursor = await page(
            user_rows(directory, access, q),
            lambda r: r["user"]["id"],
            scope,
            params.get("limit", 20),
            params.get("after"),
        )
        return {"items": items, **({"next": cursor} if cursor else {})}
