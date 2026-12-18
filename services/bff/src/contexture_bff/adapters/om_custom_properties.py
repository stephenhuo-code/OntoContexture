"""049 仅经 OmClient 用本人委托读取固定资源。"""

from typing import Any
from uuid import UUID

from contexture_bff.adapters.om_client import OmClient
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError


class PropertyReader:
    def __init__(self, om: OmClient, ctx: RequestContext) -> None:
        self.om = om
        self.ctx = ctx

    async def _read(self, path: str, fields: str | None = None) -> Any:
        try:
            return await self.om.request(
                self.ctx, "GET", path, params={"fields": fields} if fields else None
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

    async def definitions(self, category: str) -> Any:
        return await self._read(f"/metadata/types/name/{category}", "customProperties")

    async def creation(self, target: str) -> Any:
        return await self._read(f"/metadata/types/name/{target}/customProperties")

    async def permissions(self, resource: str, entity_id: UUID) -> Any:
        return await self._read(f"/permissions/{resource}/{entity_id}")

    async def user(self, user_id: UUID) -> Any:
        return await self._read(f"/users/{user_id}", "extension")
