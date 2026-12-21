"""046 routes through the actual 045 admission, session and audit components."""

import json
import logging
from typing import Any

import httpx
import pytest
from contract_helpers import check
from persona_fixtures import PersonaOM
from shell_helpers import make_shell

from contexture_bff.audit import AUDIT_LOGGER

ROOT = "/bff/v1/personas"
PRIVATE = "private-member-reference"


class Fault(PersonaOM):
    status = 0
    endpoint = ""
    bad_default = False

    def _shell(
        self, req: httpx.Request, path: str, q: dict[str, str], body: Any
    ) -> httpx.Response | None:
        if path == self.endpoint:
            if self.status:
                return httpx.Response(self.status, json={"message": PRIVATE})
            if self.bad_default:
                return self._ok({**next(iter(self.personas.values())), "default": 0})
        return super()._shell(req, path, q, body)


@pytest.mark.parametrize("operation", ["list", "item", "default"])
@pytest.mark.parametrize("status", [403, 404, 503])
def test_upstream_denial_or_failure_does_not_echo_data(
    caplog: pytest.LogCaptureFixture, operation: str, status: int
) -> None:
    om = Fault(1)
    key = next(iter(om.personas))
    om.endpoint = "/personas/" + key if operation == "item" else "/personas"
    om.status = status
    path = ROOT + {"list": "", "item": "/" + key, "default": "/system-default"}[operation]
    client, _ = make_shell(om)
    with caplog.at_level(logging.INFO, logger=AUDIT_LOGGER):
        response = client.get(path)
    decisions = [json.loads(r.message) for r in caplog.records if r.name == AUDIT_LOGGER]
    (route,) = [e for e in decisions if e["resource"]["ref"] == path]
    assert route["user_id"] == "user-1-id" and route["policy_refs"] == ["user.isAdmin"]
    summary = route["result_summary"]
    assert summary["operation"] == "read" and summary["token_source"] == "session"
    assert summary["outcome"] == ("denied" if status == 403 else "failed")
    assert "row_count" not in summary and PRIVATE not in str(decisions)
    assert response.status_code == (502 if status == 503 else status)
    assert response.json()["trace_id"] == route["trace_id"]
    assert PRIVATE not in response.text


def test_detail_requires_a_real_boolean_even_when_zero_equals_false() -> None:
    om = Fault(1)
    key = next(iter(om.personas))
    om.endpoint = "/personas/" + key
    om.bad_default = True
    client, _ = make_shell(om)
    response = client.get(ROOT + "/" + key)
    assert response.status_code == 502
    assert "directMembers" not in response.json()


def test_members_and_defaults_are_reauthorized_without_using_cached_pages() -> None:
    om = PersonaOM(101)
    client, _ = make_shell(om)
    key = next(iter(om.personas))
    first = client.get(ROOT)
    cursor = first.json()["next"]
    for admin, permission, status in [(False, True, 403), (False, None, 503), (True, None, 200)]:
        om.admin = admin
        om.view_all = permission
        start = len(om.calls)
        for url, params in [
            (ROOT, {"after": cursor}),
            (ROOT + "/" + key, {}),
            (ROOT + "/system-default", {}),
        ]:
            result = client.get(url, params=params)
            assert result.status_code == status
            if status == 200:
                assert result.headers["Cache-Control"] == "no-store"
            else:
                assert "同名" not in result.text
        if status != 200:
            assert not any(p.startswith("/personas") for _, p in om.calls[start:])
    for q in ("", "no-match"):
        page = client.get(ROOT, params={"q": q}).json()
        check(page, "ManagedPersonaPage")
        assert page["canCreate"] is False and page["canCreateWithMembers"] is False
    om.personas[key]["users"] = None
    detail = client.get(ROOT + "/" + key).json()
    assert detail["directMembers"] is None and detail["directCount"] is None
    assert not detail["canManageMembers"] and not detail["canEdit"] and "baseline" not in detail
