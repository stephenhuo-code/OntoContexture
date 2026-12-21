"""从组织标题沿获准的直接边遍历。路径身份与团队实体身份分离。"""

from collections.abc import AsyncIterator

from contexture_bff.adapters.om_members import Directory, Row, entity_id, invalid, ref
from contexture_core.errors import ContextureError


def missing() -> ContextureError:
    return ContextureError("upstream.not_found", "对象或路径不可用", status_code=404)


class Tree:
    def __init__(self, directory: Directory):
        self.directory = directory
        self.cache: dict[str, dict[str, Row]] = {}
        self.nodes: dict[str, Row] = {}
        # 只在本次读取内复用可选投影，不参与路径或分页身份。
        self.descriptions: dict[str, str] = {}
        self.memberships_read = False
        self.memberships: dict[str, set[str]] | None = None
        self.counts: dict[str, Row] = {}
        self.enrichment_end: float | None = None

    async def children(self, path: tuple[str, ...]) -> dict[str, Row]:
        key = path[-1] if path else ""
        if key not in self.cache:
            parent = self.nodes[key] if key else None
            if parent and parent["teamType"] == "Group":
                return {}
            values: dict[str, Row] = {}
            async for item in self.directory.scan(
                "/teams", parentTeam=parent["name"] if parent else "Organization"
            ):
                ident = entity_id(item)
                if ident in values or not await self.directory.visible("team", ident):
                    continue
                if item.get("teamType") not in {"Group", "Department", "Division", "BusinessUnit"}:
                    raise invalid()
                team = {**ref(item, "team"), "teamType": item["teamType"]}
                if self.nodes.setdefault(ident, team) != team:
                    raise invalid()
                description = item.get("description")
                if isinstance(description, str) and description.strip():
                    self.descriptions[ident] = description
                values[ident] = team
            self.cache[key] = values
        if any(key in path for key in self.cache[key]):
            raise invalid()
        return self.cache[key]

    async def locate(self, target: str, requested: tuple[str, ...]) -> tuple[str, ...]:
        if requested:
            path: tuple[str, ...] = ()
            for key in requested:
                if key not in await self.children(path):
                    raise missing()
                path = (*path, key)
            if requested[-1] != target:
                raise missing()
            return path
        async for path in self.walk(()):
            if path[-1] == target:
                return path
        raise missing()

    async def walk(self, start: tuple[str, ...]) -> AsyncIterator[tuple[str, ...]]:
        stack = [start]
        seen: set[str] = set()
        while stack:
            path = stack.pop()
            if path:
                if path[-1] in seen:
                    continue
                seen.add(path[-1])
                yield path
            stack.extend((*path, k) for k in reversed(await self.children(path)))

    async def node(self, path: tuple[str, ...]) -> Row:
        team = self.nodes[path[-1]]
        return {
            "team": ref(team, "team"),
            "teamType": team["teamType"],
            "path": list(path),
            "hasVisibleChildren": bool(await self.children(path)),
        }

    async def level(self, path: tuple[str, ...]) -> AsyncIterator[Row]:
        for key in await self.children(path):
            yield await self.node((*path, key))
