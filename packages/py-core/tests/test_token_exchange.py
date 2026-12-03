"""同步令牌交换与缓存清除（007：Omnigent MCP 请求头提供器使用）。"""

import httpx
import pytest

from contexture_core.errors import InvalidToken, UpstreamUnavailable
from contexture_core.token_exchange import SyncTokenExchanger, TokenExchanger


def keycloak(
    status: int = 200, expires_in: int = 300
) -> tuple[httpx.MockTransport, list[dict[str, str]]]:
    seen: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        form = dict(httpx.QueryParams(request.content.decode()))
        seen.append(form)
        if status != 200:
            return httpx.Response(status, json={"error": "x"})
        return httpx.Response(
            200,
            json={"access_token": f"t-{len(seen)}-{form['audience']}", "expires_in": expires_in},
        )

    return httpx.MockTransport(handler), seen


def make(transport: httpx.MockTransport) -> SyncTokenExchanger:
    return SyncTokenExchanger(
        token_url="https://idp.example.com/token",
        client_id="agent",
        client_secret="s",
        http=httpx.Client(transport=transport),
    )


def test_sync_exchange_and_cache() -> None:
    transport, seen = keycloak()
    ex = make(transport)
    a = ex.exchange("subject", "contexture-ai-gateway")
    b = ex.exchange("subject", "contexture-ai-gateway")
    c = ex.exchange("subject", "other")
    assert a == b != c
    assert len(seen) == 2
    assert seen[0]["grant_type"] == "urn:ietf:params:oauth:grant-type:token-exchange"
    assert seen[0]["client_id"] == "agent"
    assert seen[0]["subject_token"] == "subject"


def test_forget_drops_cache() -> None:
    transport, seen = keycloak()
    ex = make(transport)
    ex.exchange("subject", "aud")
    ex.forget("subject")
    ex.exchange("subject", "aud")
    assert len(seen) == 2


def test_short_ttl_not_cached() -> None:
    transport, seen = keycloak(expires_in=10)  # 小于提前量
    ex = make(transport)
    ex.exchange("subject", "aud")
    ex.exchange("subject", "aud")
    assert len(seen) == 2


@pytest.mark.parametrize(("status", "error"), [(400, InvalidToken), (503, UpstreamUnavailable)])
def test_sync_errors(status: int, error: type[Exception]) -> None:
    transport, _ = keycloak(status=status)
    with pytest.raises(error):
        make(transport).exchange("subject", "aud")


def test_sync_network_error() -> None:
    def boom(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    with pytest.raises(UpstreamUnavailable):
        make(httpx.MockTransport(boom)).exchange("subject", "aud")


async def test_async_forget() -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append("x")
        return httpx.Response(200, json={"access_token": "t", "expires_in": 300})

    ex = TokenExchanger(
        token_url="https://idp.example.com/token",
        client_id="c",
        client_secret="s",
        http=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    await ex.exchange("subject", "aud")
    ex.forget("subject")
    await ex.exchange("subject", "aud")
    assert len(seen) == 2
