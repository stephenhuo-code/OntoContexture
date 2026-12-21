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
from contexture_bff.app.member_assets import Summary, read_assets
from contexture_bff.app.member_enrichment import enrich_team, organization
from contexture_bff.app.member_paging import page
from contexture_bff.app.member_tree import Tree
from contexture_bff.app.member_user_fields import attributes, default_persona, domains, role_set
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError

type Labels = Callable[[RequestContext], Awaitable[dict[str, Row]]]
type Access = dict[str, Visibility]


def ready(value: Any) -> Row:
    return {"state": "ready", "value": value}


def issue(exc: ContextureError) -> Row:
    if exc.status_code in (401, 404):
        raise exc
    return {"state": "denied" if exc.status_code == 403 else "unavailable"}


async def user_rows(
    directory: Directory,
    access: Access,
    q: str,
    group: Row | None = None,
    *,
    admins_only: bool = False,
) -> AsyncIterator[Row]:
    params: Row = {"isBot": "false", "fields": "roles"}
    if admins_only:
        params["isAdmin"] = "true"
    if access.get("memberTeams") == "visible":
        params["fields"] = "teams,roles"
    if group:
        params["team"] = group["name"]
    async for user in directory.scan("/users", **params):
        if type(user.get("isBot")) is not bool:
            raise invalid()
        if user.get("isBot") is not False or (admins_only and user.get("isAdmin") is not True):
            continue
        item = ref(user, "user")
        if q and not any(q in str(item.get(k, "")).casefold() for k in ("name", "displayName")):
            continue
        if not await directory.visible("user", item["id"]):
            continue
        result: Row = {"user": item, **attributes(user)}
        if access.get("memberTeams") == "visible":
            try:
                teams = await directory.refs(user.get("teams"), "team")
            except ContextureError as exc:
                if group or exc.status_code == 401:
                    raise
            else:
                if group and not any(t["id"] == group["id"] for t in teams):
                    continue
                result["teams"] = teams
        # 仅在 page 完成去重和游标重放后核对本页角色引用。
        result["_roles"] = {k: user.get(k) for k in ("roles", "inheritedRoles")}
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
                sources.setdefault(entity_id(rows([default])[0]), []).append(team)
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
    result: Row = {"user": ref(user, "user"), **attributes(user)}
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
        result["roles"] = ready(await role_set(directory, roles))
    except ContextureError as exc:
        result["roles"] = issue(exc)
    try:
        result["personas"] = await personas(directory, key, teams, labels)
    except ContextureError as exc:
        result["personas"] = issue(exc)
    if not await directory.visible("user", key, full=True):
        result["domains"] = result["defaultPersona"] = {"state": "denied"}
        return result
    try:
        result["domains"] = ready(await domains(directory, key))
    except ContextureError as exc:
        result["domains"] = issue(exc)
    try:
        result["defaultPersona"] = await default_persona(directory, key, result["personas"])
    except ContextureError as exc:
        result["defaultPersona"] = issue(exc)
    return result


async def team_detail(
    tree: Tree, path: tuple[str, ...], labels: Labels | None, access: Access
) -> Row:
    node = await tree.node(path)
    result: Row = {
        "node": {**node, **await enrich_team(tree, node, access)},
        **await enrich_team(tree, node, access, detail=True),
    }
    directory = tree.directory
    key = path[-1]
    try:
        team = await directory.entity("team", key, "defaultRoles")
        result["defaultRoles"] = ready(await directory.refs(team.get("defaultRoles"), "role"))
    except ContextureError as exc:
        if exc.status_code == 404:
            raise
        result["defaultRoles"] = issue(exc)
    if node["teamType"] == "Group":
        try:
            group = await directory.entity("team", key, "defaultPersona")
            if "defaultPersona" not in group or group.get("teamType") != "Group":
                raise invalid()
            default = group["defaultPersona"]
            if default is None:
                result["defaultPersona"] = ready(None)
            elif labels is None:
                result["defaultPersona"] = {"state": "unavailable"}
            else:
                matched = select(rows([default]), await labels(directory.ctx))
                result["defaultPersona"] = ready(matched[0]) if matched else {"state": "denied"}
        except ContextureError as exc:
            if exc.status_code == 404:
                raise
            result["defaultPersona"] = issue(exc)
    return result


async def team_users(tree: Tree, path: tuple[str, ...], access: Access) -> AsyncIterator[Row]:
    async for group_path in tree.walk(path):
        group = tree.nodes[group_path[-1]]
        if group["teamType"] == "Group":
            async for user in user_rows(tree.directory, access, "", group):
                yield user


class MemberReader:
    def __init__(
        self, get: DirectoryGet, *, labels: Labels | None = None, summary: Summary | None = None
    ):
        self.get = get
        self.labels = labels
        self.summary = summary

    async def __call__(
        self, ctx: RequestContext, operation: str, params: Row, access: Access
    ) -> Row:
        directory = Directory(ctx, self.get)
        current = current_om_scope.get()
        if operation == "getMemberOrganization":
            return await organization(directory, access)
        if operation == "getMemberUser":
            return await detail(directory, str(params["userId"]), access, self.labels)
        q = (params.get("q") or "").strip().casefold()
        requested: list[Any] = params.get("path") or params.get("parentPath") or []
        path = tuple(str(k) for k in requested)
        tree = Tree(directory)
        admins_only = operation == "listMemberUsers" and params.get("adminsOnly") is True
        if operation == "listMemberUsers":
            source = user_rows(directory, access, q, admins_only=admins_only)
        elif operation == "listMemberTeams":
            if path:
                await tree.locate(path[-1], path)
            source = tree.level(path)
        else:
            path = await tree.locate(str(params["teamId"]), path)
            if operation == "getMemberTeam":
                return await team_detail(tree, path, self.labels, access)
            if operation == "listMemberTeamUsers":
                source = team_users(tree, path, access)
            else:
                if tree.nodes[path[-1]]["teamType"] != "Group":
                    raise ContextureError("members.invalid", "仅组提供团队资产", status_code=422)
                return await read_assets(
                    directory,
                    params,
                    path[-1],
                    access.get("memberUsers") == "visible",
                    self.summary,
                )
        scope = json.dumps(
            [
                ctx.tenant_id,
                ctx.user_id,
                current.persona_id if current else None,
                access,
                [operation, "adminsOnly"] if admins_only else operation,
                q,
                path,
            ],
            sort_keys=True,
        )
        field = "team" if operation == "listMemberTeams" else "user"
        items, cursor = await page(
            source, lambda r: r[field]["id"], scope, params.get("limit", 20), params.get("after")
        )
        if field == "team":
            for node in items:
                node.update(await enrich_team(tree, node, access))
        else:
            for item in items:
                try:
                    item["roles"] = ready(await role_set(directory, item.pop("_roles")))
                except ContextureError as exc:
                    item["roles"] = issue(exc)
        return {"items": items, **({"next": cursor} if cursor else {})}
