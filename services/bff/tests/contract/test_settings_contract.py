import json
import logging
from typing import Any

import pytest
from contract_helpers import SPEC
from om_fake import FakeOM
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from shell_helpers import make_shell

from contexture_bff.audit import AUDIT_LOGGER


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


@pytest.mark.parametrize(
    ("method", "suffix", "caller", "target"),
    [
        ("GET", "access", "get_access", "/bff/v1/settings/access"),
        ("GET", "profile", "profile", "user.self.profile"),
        ("GET", "permissions", "permissions", "user.self.permissions"),
        ("PATCH", "profile/bio", "update_bio", "user.self.description"),
    ],
)
@pytest.mark.parametrize("rejected", [False, True])
def test_settings_route_audit(
    method: str,
    suffix: str,
    caller: str,
    target: str,
    rejected: bool,
    caplog: pytest.LogCaptureFixture,
    spans: InMemorySpanExporter,
) -> None:
    class Personal(FakeOM):
        def _logged_in_user(self, fields: str) -> dict[str, Any]:
            return {
                **self.me,
                "isAdmin": True,
                "domains": [],
                "description": "private-before",
                "email": "hidden@invalid.example",
                "isEmailVerified": True,
            }

    om = Personal()
    client, _ = make_shell(om)
    path = "/bff/v1/settings/" + suffix
    headers = {"If-Match": 'W/"998.7"'}
    if rejected:
        headers["Authorization"] = "Bearer private-browser"
    with caplog.at_level(logging.INFO):
        response = client.request(
            method,
            path,
            headers=headers,
            json={"originalDescription": "private-before", "description": "private-after"},
        )
    assert response.status_code == (403 if rejected else 503 if method == "PATCH" else 200)
    events = [json.loads(r.message) for r in caplog.records if r.name == AUDIT_LOGGER]
    [event] = [e for e in events if e["result_summary"]["caller"] == caller]
    summary = event["result_summary"]
    assert event["resource"]["ref"] == (path if rejected else target)
    assert event["user_id"] and event["trace_id"] and event["policy_refs"]
    assert summary["token_source"] == "session"
    assert summary["operation"] == ("read" if method == "GET" else "write")
    if rejected:
        assert (
            not om.requests and event["action"] == "authz_deny" and summary["outcome"] == "denied"
        )
    elif method == "PATCH":
        assert event["policy_refs"] == ["user.EditDescription"]
        assert summary["outcome"] == "failed"
        assert all(r.method == "GET" for r in om.requests)
    else:
        assert response.headers["cache-control"] == "no-store"
        assert summary["outcome"] in ("completed", "partial")
    text = caplog.text + "".join(span.to_json() for span in spans.get_finished_spans())
    for private in (
        "private-browser",
        "private-before",
        "private-after",
        "hidden@invalid.example",
        "998.7",
    ):
        assert private not in text
