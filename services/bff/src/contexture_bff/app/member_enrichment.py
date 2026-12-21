"""047 FR-017、021、022。组织根与已分页的团队行共享请求内的可见成员索引。"""

import asyncio
import re
from collections.abc import AsyncIterator, Generator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from typing import cast

from contexture_bff.adapters.om_client import current_om_scope
from contexture_bff.adapters.om_members import Directory, Row, entity_id, invalid, rows
from contexture_bff.adapters.om_users import EMAIL_DOMAIN
from contexture_bff.app.member_access import Visibility
from contexture_bff.app.member_assets import Incomplete, candidates
from contexture_bff.app.member_tree import Tree
from contexture_core.errors import ContextureError

type Access = Mapping[str, Visibility]
# OM type/profile.json messagingProvider。只输出固定名称，不转发配置中的任何值。
_CHANNELS = {
    "slack": "Slack",
    "msTeams": "Microsoft Teams",
    "gChat": "Google Chat",
    "generic": "Webhook",
}


@contextmanager
def _optional() -> Generator[None]:
    try:
        yield
    except ContextureError as exc:
        if exc.status_code == 401:
            raise
    except (TimeoutError, Incomplete, KeyError):
        pass


request_deadline: ContextVar[float | None] = ContextVar("member_request_deadline", default=None)


def _end() -> float:
    now = asyncio.get_running_loop().time()
    deadline = request_deadline.get()
    # 给主请求留出余量。所有行共享同一截止点，不逐行续期。
    return now + (min(1.0, max(0.0, (deadline - now) / 2)) if deadline is not None else 1.0)


async def _visible_users(directory: Directory, *, teams: bool) -> AsyncIterator[tuple[str, Row]]:
    async def checked(batch: dict[str, Row]) -> AsyncIterator[tuple[str, Row]]:
        results = await asyncio.gather(
            *(directory.visible("user", key) for key in batch), return_exceptions=True
        )
        for result in results:
            if isinstance(result, ContextureError) and result.status_code == 401:
                raise result
        for (key, user), visible in zip(batch.items(), results, strict=True):
            if isinstance(visible, BaseException):
                raise visible
            if visible:
                yield key, user

    pending: dict[str, Row] = {}
    params = {"fields": "teams"} if teams else {}
    async for user in directory.scan("/users", isBot="false", **params):
        if user.get("isBot") is True:
            continue
        if user.get("isBot") is not False:
            raise invalid()
        pending[entity_id(user)] = user
        if len(pending) == 8:
            async for item in checked(pending):
                yield item
            pending.clear()
    if pending:
        async for item in checked(pending):
            yield item


async def _members(tree: Tree, groups: set[str]) -> int:
    if not groups:
        return 0
    if not tree.memberships_read:
        tree.memberships_read = True
        index: dict[str, set[str]] = {}
        async for key, user in _visible_users(tree.directory, teams=True):
            for team in rows(user.get("teams")):
                if team.get("type") != "team":
                    raise invalid()
                if not team.get("deleted"):
                    index.setdefault(entity_id(team), set()).add(key)
        tree.memberships = index
    if tree.memberships is None:
        raise invalid()
    return len({user for group in groups for user in tree.memberships.get(group, ())})


async def _counts(tree: Tree, path: tuple[str, ...], access: Access) -> Row:
    key = path[-1]
    if key in tree.counts:
        return tree.counts[key]
    result: Row = {}
    tree.counts[key] = result
    # 可选统计共享短时限，避免每行各自占用一次完整的请求预算。
    if tree.enrichment_end is None:
        tree.enrichment_end = _end()
    if asyncio.get_running_loop().time() >= tree.enrichment_end:
        return result
    with _optional():
        async with asyncio.timeout_at(tree.enrichment_end):
            if access.get("memberUsers") == "visible":
                with _optional():
                    groups = {
                        p[-1]
                        async for p in tree.walk(path)
                        if tree.nodes[p[-1]]["teamType"] == "Group"
                    }
                    result["userCount"] = await _members(tree, groups)
            scope = current_om_scope.get()
            if key and tree.nodes[key]["teamType"] == "Group" and scope is not None:
                # 完整消费现有组资产流，保留本人授权、领域、分片与游标核验。
                result["assetCount"] = len(
                    {
                        asset["id"]
                        async for asset in candidates(tree.directory, key, scope.domain_fqn)
                    }
                )
    return result


async def _profile(directory: Directory, data: Row, access: Access) -> Row:
    result: Row = {}
    description = data.get("description")
    if isinstance(description, str) and description.strip():
        result["description"] = description
    email = data.get("email")
    if (
        isinstance(email, str)
        and re.fullmatch(r"[^@\s<>:/]+@[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+", email)
        and email.partition("@")[2].casefold() != EMAIL_DOMAIN
    ):
        result["email"] = email
    profile = data.get("profile")
    subscriptions = cast(Row, profile).get("subscription") if isinstance(profile, dict) else None
    if isinstance(subscriptions, dict):
        names: list[str] = []
        for key, name in _CHANNELS.items():
            config = cast(Row, subscriptions).get(key)
            if (
                isinstance(config, dict)
                and isinstance(cast(Row, config).get("endpoint"), str)
                and cast(Row, config)["endpoint"].strip()
            ):
                names.append(name)
        if names:
            result["subscription"] = ", ".join(names)
    with _optional():
        domains = await directory.refs(data.get("domains"), "domain")
        if all(isinstance(ref.get("fullyQualifiedName"), str) for ref in domains):
            result["domains"] = [
                {"fqn": ref["fullyQualifiedName"], "name": ref["name"]} for ref in domains
            ]
    with _optional():
        owners = rows(data.get("owners"))
        if any(owner.get("type") not in ("user", "team") for owner in owners):
            raise invalid()
        visible: list[Row] = []
        for kind in ("user", "team"):
            if kind == "user" and access.get("memberUsers") != "visible":
                continue
            visible.extend(await directory.refs([o for o in owners if o.get("type") == kind], kind))
        result["owners"] = visible
    return result


async def organization(directory: Directory, access: Access) -> Row:
    if access.get("memberTeams") != "visible":
        return {}
    result: Row = {}
    with _optional():
        raw = await directory.get(
            directory.ctx, "/teams/name/Organization", {"fields": "owners,domains,profile"}
        )
        if not isinstance(raw, dict):
            return {}
        root = cast(Row, raw)
        if (
            root.get("teamType") != "Organization"
            or root.get("name") != "Organization"
            or root.get("deleted", False) is not False
            or not await directory.visible("team", entity_id(root))
        ):
            return {}
        name = root.get("displayName")
        result["name"] = name if isinstance(name, str) and name.strip() else root["name"]
        result.update(await _profile(directory, root, access))
        # 组织可见用户含直挂及无组用户，不能按下级组反推。
        if access.get("memberUsers") == "visible":
            async with asyncio.timeout_at(_end()):
                result["userCount"] = len(
                    {key async for key, _ in _visible_users(directory, teams=False)}
                )
    return result


async def enrich_team(tree: Tree, node: Row, access: Access, *, detail: bool = False) -> Row:
    if access.get("memberTeams") != "visible":
        return {}
    path = tuple(node["path"])
    key = path[-1]
    counts = await _counts(tree, path, access)
    if not detail:
        result: Row = {**counts, "childCount": len(await tree.children(path))}
        if key in tree.descriptions:
            result["description"] = tree.descriptions[key]
        return result
    result = {k: v for k, v in counts.items() if k == "userCount"}
    with _optional():
        data = await tree.directory.entity("team", key, "owners,domains,profile")
        if data.get("teamType") == node["teamType"]:
            result.update(await _profile(tree.directory, data, access))
    return result
