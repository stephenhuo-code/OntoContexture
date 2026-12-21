import json
import logging

import pytest
from contract_helpers import check
from om_fake import FakeOM
from shell_helpers import SESSION_ID, make_shell

from contexture_bff.audit import AUDIT_LOGGER


def test_unknown_access_keeps_042_navigation() -> None:
    om = FakeOM()
    om.fail_user_read = True
    client, _ = make_shell(om, roles=("admin",))
    resp = client.get("/bff/v1/settings/access")
    assert resp.status_code == 200
    check(resp.json(), "SettingsAccess")
    assert resp.json()["personal"] == "unknown" and resp.json()["navigation"] == "visible"
    assert "no-store" in resp.headers["cache-control"]


def test_session_rejection_audited(caplog: pytest.LogCaptureFixture) -> None:
    client, store = make_shell(FakeOM())
    store.sessions[SESSION_ID].user_id = "another-user"
    with caplog.at_level(logging.INFO, logger=AUDIT_LOGGER):
        resp = client.get("/bff/v1/settings/access")
    assert resp.status_code in (401, 403)
    assert any(
        json.loads(r.message)["action"] == "authz_deny"
        for r in caplog.records
        if r.name == AUDIT_LOGGER
    )
