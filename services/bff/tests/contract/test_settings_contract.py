import pytest
from contract_helpers import SPEC
from om_fake import FakeOM
from shell_helpers import make_shell


@pytest.mark.parametrize(
    ("method", "suffix"),
    [("get", "access"), ("get", "permissions"), ("get", "profile"), ("patch", "profile/bio")],
)
def test_requires_session(method: str, suffix: str) -> None:
    url = "/bff/v1/settings/" + suffix
    assert SPEC["paths"][url][method]["security"] == [{"session": []}]
    client, _ = make_shell(FakeOM(), cookie=False)
    resp = client.request(method, url, json={"originalDescription": None, "description": "test"})
    assert resp.status_code == 401


@pytest.mark.parametrize(
    ("method", "suffix"),
    [("get", "access"), ("get", "permissions"), ("get", "profile"), ("patch", "profile/bio")],
)
def test_session_only_routes_and_identity_mismatch(method: str, suffix: str) -> None:
    url = "/bff/v1/settings/" + suffix
    om = FakeOM()
    client, _ = make_shell(om)
    operation = SPEC["paths"][url][method]
    actual = client.get("/openapi.json").json()["paths"][url][method]
    assert operation["operationId"] == actual["operationId"]
    assert ("requestBody" in operation) == ("requestBody" in actual)
    resp = client.request(
        method,
        url,
        headers={"Authorization": "Bearer fixture"},
        json={"originalDescription": None, "description": "test"},
    )
    assert resp.status_code == 403
    assert "403" in operation["responses"] or "default" in operation["responses"]
    assert not om.requests


@pytest.mark.parametrize(
    "headers", [{"Origin": "https://invalid.example"}, {"Sec-Fetch-Site": "cross-site"}]
)
def test_cross_site_patch_never_reaches_om(headers: dict[str, str]) -> None:
    om = FakeOM()
    client, _ = make_shell(om)
    resp = client.patch(
        "/bff/v1/settings/profile/bio",
        headers=headers,
        json={"originalDescription": None, "description": "text"},
    )
    assert resp.status_code == 403
    assert not om.requests
