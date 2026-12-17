"""主动登录的重新认证要求来自真实适配器，不能只测试 FakeOidc。"""

from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient

from contexture_bff.adapters.keycloak import KeycloakOidc
from contexture_bff.main import Services, create_app
from contexture_bff.settings import BffSettings


def test_authorization_requires_login_and_preserves_pkce(settings: BffSettings) -> None:
    url = KeycloakOidc(settings).authorization_url(
        state="fresh-state", code_challenge="fresh-challenge", nonce="fresh-nonce"
    )
    query = parse_qs(urlparse(url).query)
    assert query["prompt"] == ["login"]
    assert query["state"] == ["fresh-state"]
    assert query["nonce"] == ["fresh-nonce"]
    assert query["code_challenge"] == ["fresh-challenge"]
    assert query["code_challenge_method"] == ["S256"]
    assert query["response_type"] == ["code"]
    assert query["redirect_uri"] == [settings.redirect_uri]


@pytest.mark.parametrize("caller_prompt", [None, "none", "select_account"])
def test_login_endpoint_always_requires_reauthentication(
    settings: BffSettings, services: Services, caller_prompt: str | None
) -> None:
    services.oidc = KeycloakOidc(settings)
    with TestClient(create_app(settings, services=services), follow_redirects=False) as client:
        params = {"return_to": "/assets?q=reauth"}
        if caller_prompt is not None:
            params["prompt"] = caller_prompt
        response = client.get("/bff/v1/auth/login", params=params)
        assert response.status_code == 302
        query = parse_qs(urlparse(response.headers["location"]).query)
        assert query["prompt"] == ["login"]
        assert query["state"] and query["nonce"] and query["code_challenge"]


def test_authorization_requests_only_deployment_organization(settings: BffSettings) -> None:
    """044 FR-008：只请求 organization:<别名>，不请求单独的 organization（research E4 第 3 项）。"""
    url = KeycloakOidc(settings).authorization_url(state="s", code_challenge="c", nonce="n")
    scopes = parse_qs(urlparse(url).query)["scope"][0].split()
    assert scopes == [
        "openid",
        "profile",
        "email",
        f"organization:{settings.keycloak_organization}",
    ]
    assert "organization" not in scopes


def test_token_requests_use_the_same_scope(settings: BffSettings) -> None:
    """刷新与换码使用同一客户端配置，组织作用域随之保留（刷新后令牌仍带组织声明，☁ T030 实测）。"""
    client = KeycloakOidc(settings)._client()  # pyright: ignore[reportPrivateUsage]
    assert client.scope == f"openid profile email organization:{settings.keycloak_organization}"
