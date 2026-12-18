"""049 离线契约测试通过 ASGI 直接调用应用，不打开网络端口。"""

from typing import cast

from bff_fakes import user_context
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from om_fake import FakeOM
from shell_helpers import make_shell

from contexture_bff.api.deps import current_context
from contexture_core.auth import RequestContext


def property_client(*, cookie: bool = True) -> AsyncClient:
    client, _ = make_shell(FakeOM(), cookie=cookie)

    async def current() -> RequestContext:
        return user_context()

    cast(FastAPI, client.app).dependency_overrides[current_context] = current
    return AsyncClient(
        transport=ASGITransport(app=cast(FastAPI, client.app)),
        base_url="http://testserver",
        cookies=dict(client.cookies),
    )
