"""All seven 046 routes must emit exactly one decision, including early failure."""

import json
import logging

import pytest
from persona_fixtures import PersonaOM
from shell_helpers import make_shell

from contexture_bff.audit import AUDIT_LOGGER


@pytest.mark.parametrize("scenario", ["anonymous", "nonadmin", "unverified", "admin"])
def test_persona_decisions(caplog: pytest.LogCaptureFixture, scenario: str) -> None:
    om = PersonaOM(1, admin=scenario == "admin")
    om.view_all = True if scenario == "nonadmin" else None
    client, _ = make_shell(om, cookie=scenario != "anonymous")
    pid = next(iter(om.personas))
    root = "/bff/v1/personas"
    item = f"{root}/{pid}"
    default = f"{root}/system-default"
    version = {"baseline": "private-baseline"}
    for method, path, body in [
        ("GET", root, None),
        ("GET", item, None),
        ("GET", default, None),
        ("POST", root, {"name": "private-name"}),
        ("PATCH", item, {**version, "description": "private-description"}),
        (
            "PATCH",
            item + "/direct-members",
            {**version, "add": [{"type": "user", "id": om.me["id"]}], "remove": []},
        ),
        ("PUT", default, {**version, "expectedId": None, "targetId": pid}),
    ]:
        caplog.clear()
        with caplog.at_level(logging.INFO, logger=AUDIT_LOGGER):
            response = client.request(method, path, json=body)
        expected = {
            "anonymous": 401,
            "nonadmin": 403,
            "unverified": 503,
            "admin": 200 if method == "GET" else 503,
        }[scenario]
        assert response.status_code == expected
        if scenario == "admin" and method != "GET":
            assert response.json()["code"] == "om.conditional_write_unavailable"
        events = [
            json.loads(record.message) for record in caplog.records if record.name == AUDIT_LOGGER
        ]
        (route,) = [e for e in events if e["resource"]["ref"] != "user.self"]
        summary = route["result_summary"]
        assert summary["operation"] == ("read" if method == "GET" else "write")
        assert summary["outcome"] == (
            "denied" if expected in (401, 403) else "failed" if expected == 503 else "success"
        )
        assert summary["token_source"] == ("unknown" if scenario == "anonymous" else "session")
        assert route["trace_id"] and summary["caller"] and route["policy_refs"]
        if scenario != "anonymous":
            assert route["user_id"] == "user-1-id"
            assert route["resource"]["ref"] == path
        for value in ("access-token", "private-", om.me["id"]):
            assert value not in str(events)
    assert all(method == "GET" for method, _ in om.calls)
