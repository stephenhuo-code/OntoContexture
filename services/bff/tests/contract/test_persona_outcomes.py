"""All seven 046 routes must emit exactly one decision, including early failure."""

import json
import logging
from collections.abc import Callable
from dataclasses import dataclass, replace
from uuid import uuid4

import httpx
import pytest
from persona_fixtures import PersonaOM
from persona_probe import (
    DEFAULT,
    ROOT,
    Body,
    Lab,
    Send,
    change,
    default_change,
    read,
    snapshot,
    user,
)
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


@dataclass(frozen=True, repr=False)
class Observation:
    # Fresh per-request capture in an isolated test window, not stored verdicts.
    begin: Callable[[str], None]
    finish: Callable[[], tuple[list[Body], list[tuple[str, str]]]]


@pytest.mark.cluster
@pytest.mark.parametrize("operation", ["create", "edit", "members", "default"])
@pytest.mark.parametrize(
    "case",
    ["completed", "denied", "failure", "timeout", "pending_approval", "in_progress", "unverified"],
)
def test_live_mutation_outcome(
    persona_lab: Lab, persona_observation: Observation, operation: str, case: str
) -> None:
    lab = persona_lab
    before = lab.before()
    actor = read(lab.first, "/bff/v1/shell/session")["user"]
    a, b, _ = lab.targets
    assert before[a].default and lab.add not in before[a].members
    marker = "t046-" + uuid4().hex
    target = ROOT + "/" + a
    send: Send
    if operation == "create":
        target = ROOT

        def create() -> httpx.Response:
            return lab.first.post(ROOT, json={"name": marker}, follow_redirects=False)

        send = create
    elif operation == "edit":
        send = change(lab.first, a, description=marker)
    elif operation == "members":
        target += "/direct-members"
        send = change(lab.first, a, add=[user(lab.add)], remove=[])
    else:
        target = DEFAULT
        send = default_change(lab.first, a, b)
    persona_observation.begin(case)
    try:
        response = send()
    finally:
        events, writes = persona_observation.finish()
    (event,) = [e for e in events if e["resource"]["ref"] == target]
    assert event["user_id"] == actor["user_id"] and event["tenant_id"] == actor["tenant_id"]
    assert event["trace_id"] and event["policy_refs"]
    result = event["result_summary"]
    assert (
        result["caller"] and result["operation"] == "write" and result["token_source"] == "session"
    )
    body = response.json()
    command = json.loads(response.request.content)
    for value in (marker, lab.add, command.get("baseline"), "Authorization", "Bearer "):
        if value:
            assert value not in str(events)
    if case == "denied":
        assert not writes
    else:
        (write,) = writes
        # G3 has no approved transport. Do not assume a single-entity PATCH is safe.
        if operation == "default":
            assert all(write)
        else:
            assert write == (
                ("POST", "/personas") if operation == "create" else ("PATCH", "/personas/" + a)
            )
    errors = {"denied": 403, "failure": 502, "timeout": 504}
    if case in errors:
        assert response.status_code == errors[case] and body["trace_id"] == event["trace_id"]
        assert body["code"] != "om.conditional_write_unavailable" and "outcome" not in body
        assert result["outcome"] == ("denied" if case == "denied" else "failed")
    else:
        assert response.status_code == 200
        outcome = body["outcome"]
        assert outcome["status"] == ("completed" if case == "unverified" else case)
        assert body["verification"] == {"completed": "verified", "unverified": "unverified"}.get(
            case, "deferred"
        )
        if case == "unverified":
            assert result["outcome"] not in ("completed", "success")
        else:
            assert result["outcome"] == case
        if case in ("pending_approval", "in_progress"):
            assert outcome["changeRequestId" if case == "pending_approval" else "jobId"]
    if case not in ("completed", "unverified"):
        lab.verify(before, {})
    elif operation == "create":
        after = snapshot(lab.observer)
        (key,) = after.keys() - before.keys()
        created = after.pop(key)
        assert created.name == marker and not created.default and not created.members
        assert before == after
    elif operation == "edit":
        lab.verify(before, {a: replace(before[a], description=marker)})
    elif operation == "members":
        lab.verify(before, {a: replace(before[a], members=before[a].members | {lab.add})})
    else:
        lab.verify(
            before, {a: replace(before[a], default=False), b: replace(before[b], default=True)}
        )
