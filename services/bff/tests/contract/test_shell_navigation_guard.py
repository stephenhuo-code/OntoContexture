"""042 导航单体定位、文档完整性及拒绝审计（046 T060）。"""

import json
import logging
from typing import Any
from uuid import uuid4

import httpx
import pytest
from persona_fixtures import PersonaOM
from shell_helpers import make_shell

from contexture_bff.audit import AUDIT_LOGGER

BODY = {"items": [{"id": "home", "title": "home", "pageId": "home", "isHidden": False}]}


class InvalidRead(PersonaOM):
    def __init__(self, case: str) -> None:
        super().__init__(2)
        self.case = case

    def _shell(
        self, req: httpx.Request, path: str, q: dict[str, str], body: Any
    ) -> httpx.Response | None:
        if req.method == "GET":
            if path.startswith("/docStore/name/"):
                if self.case == "empty":
                    return self._ok({})
                if self.case == "no-content":
                    return httpx.Response(204)
                doc = {"id": str(uuid4()), "fullyQualifiedName": "persona.P000", "data": {}}
                return self._ok(
                    {
                        **doc,
                        **{
                            "wrong-doc": {"fullyQualifiedName": "persona.P001"},
                            "bad-id": {"id": "not-a-uuid"},
                            "bad-data": {"data": "invalid"},
                            "bad-items": {"data": {"askCollateSidebar": [None]}},
                        }[self.case],
                    }
                )
            if path.startswith("/personas/") and self.case == "wrong-id":
                return self._ok(list(self.personas.values())[1])
        return super()._shell(req, path, q, body)


@pytest.mark.parametrize("method", ["PUT", "GET"])
@pytest.mark.parametrize(
    "case", ["empty", "no-content", "wrong-id", "wrong-doc", "bad-id", "bad-data", "bad-items"]
)
def test_navigation_invalid_read(case: str, method: str, caplog: pytest.LogCaptureFixture) -> None:
    om = InvalidRead(case)
    client, _ = make_shell(om, roles=("admin",))
    target = next(iter(om.personas))
    path = "/bff/v1/shell/navigation/" + target
    with caplog.at_level(logging.INFO, logger=AUDIT_LOGGER):
        result = client.get(path) if method == "GET" else client.put(path, json=BODY)
    assert not [(m, p) for m, p in om.calls if m != "GET"]
    assert not om.documents
    if case == "wrong-id":
        assert om.calls == [("GET", "/personas/" + target)]
    if method == "GET" and case != "wrong-id":
        assert result.json()["source"] == "fallback_error"
        assert result.json()["raw"] == []
    else:
        assert result.status_code == 502
    [event] = [json.loads(r.message) for r in caplog.records if r.name == AUDIT_LOGGER]
    assert event["result_summary"]["outcome"] == "failed"
    assert target in event["resource"]["ref"]


@pytest.mark.parametrize("method", ["GET", "PUT"])
@pytest.mark.parametrize("where", ["local", "om"])
def test_navigation_rejection_audit(
    method: str, where: str, caplog: pytest.LogCaptureFixture
) -> None:
    om = PersonaOM(1)
    if where == "om":
        om.fail_doc_read = 403
    client, _ = make_shell(om, roles=("admin",) if where == "om" else ("ai-engineer",))
    target = next(iter(om.personas))
    path = "/bff/v1/shell/navigation/" + target
    with caplog.at_level(logging.INFO, logger=AUDIT_LOGGER):
        result = client.get(path) if method == "GET" else client.put(path, json=BODY)
    if where == "om" and method == "GET":
        assert result.json()["source"] == "fallback_error"
    else:
        assert result.status_code == 403
    assert all(m == "GET" for m, _ in om.calls)
    [event] = [json.loads(r.message) for r in caplog.records if r.name == AUDIT_LOGGER]
    assert event["action"] == "authz_deny" and event["decision"] == "deny"
    assert event["result_summary"]["operation"] == ("read" if method == "GET" else "write")
    assert target in event["resource"]["ref"]
