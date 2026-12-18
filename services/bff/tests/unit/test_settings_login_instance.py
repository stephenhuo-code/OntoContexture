import logging
import re

import pytest
from om_fake import FakeOM
from shell_helpers import SESSION_ID, make_shell


def test_login_binding() -> None:
    om = FakeOM()
    client, store = make_shell(om)
    url = "/bff/v1/shell/session"
    instance = client.get(url).json()["loginInstance"]
    assert re.fullmatch("[0-9a-f]{64}", instance)
    assert client.get(url).json()["loginInstance"] == instance
    store.sessions["second"] = store.sessions[SESSION_ID]
    client.cookies.set("ctx_session", "second")
    assert client.get(url).json()["loginInstance"] != instance
    resp = client.put(
        "/bff/v1/shell/domain", json={"domainFqn": None, "expectedLoginInstance": instance}
    )
    assert resp.status_code == 409
    assert not any(r.method == "PATCH" for r in om.requests)
    client.cookies.clear()
    assert "loginInstance" not in client.get(url).json()


def test_instance_and_cookie_values_are_not_logged(caplog: pytest.LogCaptureFixture) -> None:
    client, _ = make_shell(FakeOM())
    with caplog.at_level(logging.INFO, logger="contexture_bff.shell"):
        instance = client.get("/bff/v1/shell/session").json()["loginInstance"]
        response = client.put("/bff/v1/shell/domain", json={"domainFqn": None})
    assert response.status_code == 200
    assert "shell.session" in caplog.text
    assert SESSION_ID not in caplog.text and instance not in caplog.text
    assert "access-token" not in caplog.text
