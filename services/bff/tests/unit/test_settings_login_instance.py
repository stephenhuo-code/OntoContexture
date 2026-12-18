import re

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
