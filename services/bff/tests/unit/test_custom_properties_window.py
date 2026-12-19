"""现场匿名窗口的离线自检。任何请求只交给内存传输。"""

import httpx
import pytest


@pytest.mark.parametrize(
    "origin",
    [
        "",
        "http://example.invalid",
        "https://user@example.invalid",
        "https://example.invalid/api",
        "https://example.invalid?key=a",
        "https://example.invalid#f",
        "https://example.invalid:bad",
    ],
)
def test_reject_origin(origin: str) -> None:
    from custom_properties_gate import anonymous_origin

    with pytest.raises(ValueError):
        anonymous_origin(origin)
    assert anonymous_origin("https://example.invalid") == "https://example.invalid"


@pytest.mark.parametrize(
    "mode", ["ok", "redirect", "leaked", "cache", "html", "wrong_code", "unauthorized_success"]
)
async def test_read_window(mode: str) -> None:
    from custom_properties_gate import ANONYMOUS_READS, verify_anonymous

    paths: list[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET" and not request.url.query
        assert "cookie" not in request.headers and "authorization" not in request.headers
        paths.append(request.url.path)
        if mode == "redirect":
            return httpx.Response(302, headers={"location": "https://other.invalid"})
        headers = {"cache-control": "public" if mode == "cache" else "private, no-store"}
        if mode == "html":
            return httpx.Response(401, text="login", headers=headers)
        return httpx.Response(
            200 if mode == "unauthorized_success" else 401,
            headers=headers,
            json={
                "code": "upstream.unavailable" if mode == "wrong_code" else "auth.invalid_token",
                "message": "请重新登录",
                "trace_id": "0" * 32,
                **({"items": ["private"]} if mode == "leaked" else {}),
            },
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(respond),
        base_url="https://example.invalid",
        follow_redirects=True,
    ) as client:
        if mode == "ok":
            for path in ANONYMOUS_READS:
                await verify_anonymous(client, path)
            assert len(paths) == len(set(paths)) == 6
        else:
            with pytest.raises(AssertionError) as error:
                await verify_anonymous(client, ANONYMOUS_READS[0])
            assert len(paths) == 1 and "private" not in str(error.value)


async def test_anonymous_routes_without_context_override() -> None:
    from typing import cast

    from custom_properties_gate import ANONYMOUS_READS, verify_anonymous
    from fastapi import FastAPI
    from om_fake import FakeOM
    from shell_helpers import make_shell

    from contexture_bff.api.deps import current_context

    shell, _ = make_shell(FakeOM(), cookie=False)
    app = cast(FastAPI, shell.app)
    app.dependency_overrides.pop(current_context)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="https://example.invalid"
    ) as client:
        for path in ANONYMOUS_READS:
            await verify_anonymous(client, path)
