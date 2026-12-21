"""本人目录读取。仅接受由组合层绑定公共作用域策略的 GET。"""

from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any
from uuid import UUID

from contexture_bff.app.member_access import permission
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError

type Row = dict[str, Any]
type DirectoryGet = Callable[[RequestContext, str, Row], Awaitable[Any]]


def invalid() -> ContextureError:
    return ContextureError("upstream.unavailable", "无法核实成员记录", status_code=502)


def entity_id(row: Row) -> str:
    try:
        return str(UUID(str(row.get("id"))))
    except ValueError as exc:
        raise invalid() from exc


def ref(row: Row, kind: str) -> Row:
    if row.get("type", kind) != kind or not isinstance(row.get("name"), str) or not row["name"]:
        raise invalid()
    return {
        "id": entity_id(row),
        "name": row["name"],
        "type": kind,
        **{key: row[key] for key in ("displayName", "fullyQualifiedName") if row.get(key)},
    }


def rows(value: Any) -> list[Row]:
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise invalid()
    return value


class Directory:
    """请求内复用实体判定，绝不跨会话复用。"""

    def __init__(self, ctx: RequestContext, get: DirectoryGet):
        self.ctx = ctx
        self.get = get
        self.permissions: dict[str, Any] = {}

    async def visible(self, kind: str, key: str, *, full: bool = False) -> bool:
        path = f"/permissions/{kind}/{key}"
        if path not in self.permissions:
            try:
                self.permissions[path] = await self.get(self.ctx, path, {})
            except ContextureError as exc:
                if exc.status_code in (403, 404):
                    return False
                raise
        decision = permission(self.permissions[path], kind, full=full)
        if decision == "unknown":
            raise ContextureError("members.access_unknown", "无法核实权限", status_code=503)
        return decision == "visible"

    async def entity(self, kind: str, key: str, fields: str = "") -> Row:
        if not await self.visible(kind, key):
            raise ContextureError("auth.om_forbidden", "访问受限", status_code=403)
        result = await self.get(self.ctx, f"/{kind}s/{key}", {"fields": fields} if fields else {})
        if not isinstance(result, dict) or entity_id(result) != key:
            raise invalid()
        if result.get("deleted") or (kind == "user" and result.get("isBot") is not False):
            raise ContextureError("upstream.not_found", "对象不可用", status_code=404)
        return result

    async def scan(self, path: str, **params: Any) -> AsyncIterator[Row]:
        seen: set[str] = set()
        identities: set[str] = set()
        total: int | None = None
        while True:
            body = await self.get(self.ctx, path, {"limit": 100, **params})
            if not isinstance(body, dict) or not isinstance(body.get("paging"), dict):
                raise invalid()
            paging = body["paging"]
            if "total" in paging:
                reported = paging["total"]
                if type(reported) is not int or reported < 0 or total not in (None, reported):
                    raise invalid()
                total = reported
            batch = rows(body.get("data"))
            identities.update(entity_id(item) for item in batch)
            after = paging.get("after")
            if total is not None and (
                len(identities) > total or (after is None and len(identities) != total)
            ):
                raise invalid()
            for item in batch:
                if not item.get("deleted"):
                    yield item
            if after is None:
                return
            if not isinstance(after, str) or not after or after in seen:
                raise invalid()
            seen.add(after)
            params["after"] = after

    async def refs(self, value: Any, kind: str) -> list[Row]:
        result: dict[str, Row] = {}
        for item in rows(value):
            if item.get("deleted"):
                continue
            key = entity_id(item)
            if key in result or not await self.visible(kind, key):
                continue
            if kind == "user":
                # 摘要的负责人引用可能滞后。仅使用当前身份可读的有效非机器人账号。
                try:
                    item = await self.entity(kind, key)
                except ContextureError as exc:
                    if exc.status_code in (403, 404):
                        continue
                    raise
            result[key] = ref(item, kind)
        return list(result.values())
