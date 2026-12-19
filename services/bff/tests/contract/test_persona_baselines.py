"""Read evidence is never permission to mutate."""

import json
import logging
from typing import Any
from uuid import UUID

import httpx
import pytest
from persona_fixtures import PersonaOM
from shell_helpers import make_shell

from contexture_bff.audit import AUDIT_LOGGER

ROOT = "/bff/v1/personas"


def test_scoped_snapshot_detects_same_size_replacement_without_granting_write(
    caplog: pytest.LogCaptureFixture,
) -> None:
    om = PersonaOM(2)
    client, _ = make_shell(om)
    first, second = om.personas.values()

    def member(n: int) -> dict[str, str]:
        return {"id": str(UUID(int=n)), "type": "user", "name": "same"}

    first.update(version=1.2, users=[member(1), member(2)])
    second.update(version=1.2, users=first["users"])
    path = ROOT + "/" + first["id"]

    def read() -> str:
        data = client.get(path).json()
        assert not data["canEdit"] and not data["canManageMembers"]
        return str(data["baseline"])

    old = read()
    assert old and old != client.get(ROOT + "/" + second["id"]).json()["baseline"]
    after = client.get(ROOT, params={"limit": 1}).json()["next"]
    first["users"].reverse()
    assert read() == old
    assert client.get(ROOT, params={"limit": 1, "after": after}).status_code == 200
    first["users"] = [member(1), member(3)]
    changed = read()
    assert changed != old
    with caplog.at_level(logging.INFO, logger=AUDIT_LOGGER):
        response = client.get(ROOT, params={"limit": 1, "after": after})
    assert response.status_code == 409
    events = [json.loads(r.message) for r in caplog.records if r.name == AUDIT_LOGGER]
    (route,) = [e for e in events if e["resource"]["ref"] == ROOT]
    assert route["result_summary"]["outcome"] == "conflict"
    for value in [old, changed, after, member(3)["id"]]:
        assert value not in str(events)
    first["description"] = "new"
    new = read()
    assert new != changed
    first["version"] = 1.3
    assert new != read()
    first["users"] = None
    assert "baseline" not in client.get(path).json()
    assert all(method == "GET" for method, _ in om.calls)


class Drift(PersonaOM):
    def _shell(
        self, req: httpx.Request, path: str, q: dict[str, str], body: Any
    ) -> httpx.Response | None:
        if path.startswith("/personas/"):
            return self._ok({**next(iter(self.personas.values())), "default": False})
        return super()._shell(req, path, q, body)


def test_default_rejects_changed_single_record() -> None:
    om = Drift(1)
    next(iter(om.personas.values()))["default"] = True
    client, _ = make_shell(om)
    response = client.get(ROOT + "/system-default")
    assert response.status_code == 502
    assert "current" not in response.json()


def test_default_snapshot_tracks_empty_target_and_version_but_put_stays_closed() -> None:
    om = PersonaOM(2)
    client, _ = make_shell(om)
    first, second = om.personas.values()
    path = ROOT + "/system-default"

    def read() -> str:
        state = client.get(path).json()
        assert state["canChange"] is False
        return str(state["baseline"])

    assert "baseline" not in client.get(path).json()
    first.update(version=0.9)
    second.update(version=0.9)
    empty = read()
    first.update(default=True, version=1.0)
    a = read()
    assert a != client.get(ROOT + "/" + first["id"]).json()["baseline"]
    first["version"] = 1.1
    b = read()
    first["default"] = False
    second.update(default=True, version=1.1)
    assert len({empty, a, b, read()}) == 4
    start = len(om.calls)
    res = client.put(path, json={"baseline": a, "expectedId": first["id"], "targetId": None})
    assert res.status_code == 503
    assert not any(path.startswith("/personas") for _, path in om.calls[start:])
    assert all(method == "GET" for method, _ in om.calls)


@pytest.mark.parametrize("operation", ["edit", "members", "default"])
def test_blank_baseline_validation_is_audited_once(
    operation: str, caplog: pytest.LogCaptureFixture
) -> None:
    om = PersonaOM(1)
    client, _ = make_shell(om)
    key = next(iter(om.personas))
    path = ROOT + "/" + key
    method = "PATCH"
    body: dict[str, Any] = {"baseline": "   "}
    if operation == "edit":
        body["description"] = "private-content"
    elif operation == "members":
        path += "/direct-members"
        body.update(add=[{"type": "user", "id": om.me["id"]}], remove=[])
    else:
        path = ROOT + "/system-default"
        method = "PUT"
        body.update(expectedId=None, targetId=key)
    with caplog.at_level(logging.INFO, logger=AUDIT_LOGGER):
        response = client.request(method, path, json=body)
    assert response.status_code == 422
    events = [json.loads(r.message) for r in caplog.records if r.name == AUDIT_LOGGER]
    (route,) = [e for e in events if e["resource"]["ref"] == path]
    assert route["result_summary"]["outcome"] == "failed"
    assert "private-content" not in str(events) and om.me["id"] not in str(events)
    assert all(method == "GET" for method, _ in om.calls)
