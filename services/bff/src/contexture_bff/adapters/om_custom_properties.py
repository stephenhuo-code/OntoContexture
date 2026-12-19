"""049 仅经 OmClient 用本人委托读取固定资源。"""

from contextvars import ContextVar
from dataclasses import dataclass
from time import perf_counter
from typing import Any, Literal, NoReturn
from uuid import UUID

from contexture_bff.adapters.om_client import EntityTag, OmClient, WriteOutcome
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError


@dataclass
class ReadStats:
    target: str | None = None
    calls: int = 0
    pages: int = 0
    upstream_ms: float = 0
    readback_ms: float | None = None
    outcome: str | None = None
    basis: str | None = None
    confirmed: dict[str, Any] | None = None


stats: ContextVar[ReadStats | None] = ContextVar("property_stats", default=None)


def record_read(start: float, *, page: bool = False) -> None:
    if current := stats.get():
        current.calls += 1
        current.pages += int(page)
        current.upstream_ms += (perf_counter() - start) * 1000


def identify(target: str) -> None:
    if current := stats.get():
        current.target = target


def invalid_directory() -> NoReturn:
    raise ContextureError("properties.invalid_response", "无法核实属性类型", status_code=502)


def field_identity(row: Any) -> tuple[UUID, str]:
    if (
        not isinstance(row, dict)
        or row.get("category") != "field"
        or row.get("deleted", False) is not False
    ):
        invalid_directory()
    name = row.get("name")
    if not isinstance(name, str) or not name.strip() or not isinstance(row.get("id"), str):
        invalid_directory()
    try:
        uid = UUID(row["id"])
    except ValueError:
        invalid_directory()
    return uid, name


Operation = Literal["edit", "append", "value"]
# T028 / T042 独立取证前，任何 HTTP 输入、配置或角色都不能放行。
_VERIFIED_OPERATIONS: frozenset[Operation] = frozenset()
_RESOURCES = {"user": ("/users", "extension"), "type": ("/metadata/types", "customProperties")}


class PropertyReader:
    def __init__(self, om: OmClient, ctx: RequestContext) -> None:
        self.om = om
        self.ctx = ctx

    async def _read(
        self, path: str, fields: str | None = None, *, params: dict[str, Any] | None = None
    ) -> Any:
        start = perf_counter()
        try:
            return await self.om.request(
                self.ctx, "GET", path, params={"fields": fields} if fields else params
            )
        except ContextureError as exc:
            if exc.status_code == 403:
                raise ContextureError(
                    "auth.om_forbidden", "无权读取自定义属性", status_code=403
                ) from None
            # OM 创建定义读取也可能在查询异常时返回 404，不能当作空数组。
            raise ContextureError(
                "upstream.unavailable", "自定义属性读取失败", status_code=503
            ) from None
        finally:
            record_read(start, page=path == "/metadata/types")

    async def versioned(
        self, resource: Literal["user", "type"], uid: UUID
    ) -> tuple[dict[str, Any], EntityTag | None]:
        """仅按已核实的单体 UUID 读版本，不能用类别查询代替。"""
        path, fields = _RESOURCES[resource]
        start = perf_counter()
        try:
            body, tag = await self.om.request_versioned(
                self.ctx, f"{path}/{uid}", params={"fields": fields}
            )
            if (
                not isinstance(body, dict)
                or body.get("deleted")
                or body.get("id") != str(uid)
                or not isinstance(body.get(fields), dict if resource == "user" else list)
            ):
                raise ContextureError(
                    "properties.invalid_response", "无法核实编辑基线", status_code=502
                )
            return body, tag
        finally:
            record_read(start)

    @staticmethod
    def require_verified(operation: Operation) -> None:
        if operation not in _VERIFIED_OPERATIONS:
            raise ContextureError(
                "om.conditional_write_unavailable", "尚未确认安全写入能力", status_code=503
            )

    async def conditional(
        self, operation: Operation, uid: UUID, tag: EntityTag | None, patch: list[dict[str, Any]]
    ) -> tuple[Any, WriteOutcome]:
        """仅传输本区构建的操作。会话、实体、版本和条件头统一由 045 复核。"""
        self.require_verified(operation)
        path, _ = _RESOURCES["user" if operation == "value" else "type"]
        return await self.om.request_write_if_match(
            self.ctx, "PATCH", f"{path}/{uid}", etag=tag, patch=patch
        )

    async def definitions(self, category: str) -> Any:
        return await self._read(f"/metadata/types/name/{category}", "customProperties")

    async def creation(self, target: str) -> Any:
        return await self._read(f"/metadata/types/name/{target}/customProperties")

    async def permissions(self, resource: str, entity_id: UUID) -> Any:
        return await self._read(f"/permissions/{resource}/{entity_id}")

    async def user(self, user_id: UUID) -> Any:
        return await self._read(f"/users/{user_id}", "extension")

    async def field_types(self) -> dict[str, dict[str, str]]:
        """完整核对 field 目录，未开放新增时不预取。"""
        ids: dict[UUID, str] = {}
        refs: dict[str, dict[str, str]] = {}
        seen: set[str] = set()
        params: dict[str, Any] = {"category": "field", "limit": 100}
        while True:
            page = await self._read("/metadata/types", params=params)
            if (
                not isinstance(page, dict)
                or not isinstance(page.get("data"), list)
                or not isinstance(page.get("paging"), dict)
            ):
                invalid_directory()
            for row in page["data"]:
                uid, name = field_identity(row)
                if ids.setdefault(uid, name) != name:
                    invalid_directory()
                if name in ("string", "integer"):
                    ref = {"id": str(uid), "type": "type"}
                    if refs.setdefault(name, ref) != ref:
                        invalid_directory()
            after = page["paging"].get("after")
            if after is None:
                break
            if not isinstance(after, str) or not after.strip() or after in seen:
                invalid_directory()
            seen.add(after)
            params = {**params, "after": after}
        if len(refs) != 2:
            invalid_directory()
        return refs
