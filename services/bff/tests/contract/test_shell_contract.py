"""042 外壳接口契约测试（contracts/openapi/bff.yaml 0.5.0，/bff/v1/shell/*）。"""

import uuid
from typing import Any

import jsonschema
import pytest
from contract_helpers import ERROR, SPEC, check
from fastapi.testclient import TestClient
from om_fake import FakeOM
from shell_helpers import make_shell


def two_personas() -> tuple[FakeOM, dict[str, Any], dict[str, Any]]:
    om = FakeOM()
    qe = om.add_persona("QualityEngineer", display="质量工程师")
    sqe = om.add_persona("SupplierQualityEngineer", display="供应商质量工程师")
    om.assign(qe, inherited=(sqe,))
    om.add_domain("质量")
    om.add_domain("质量.来料检验")
    return om, qe, sqe


def error(resp: Any, status: int, code: str) -> dict[str, Any]:
    assert resp.status_code == status, resp.text
    body = resp.json()
    jsonschema.validate(body, ERROR)
    assert body["code"] == code
    return body


def test_session_shape_needs_choice() -> None:
    om, qe, sqe = two_personas()
    client, _ = make_shell(om)
    resp = client.get("/bff/v1/shell/session")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    check(body, "ShellSession")
    assert body["currentPersona"] == {"state": "unselected", "needsChoice": True}
    assert [p["id"] for p in body["personas"]] == [qe["id"], sqe["id"]]
    assert body["currentDomain"] is None
    assert body["permissions"] == {}
    assert body["isAdmin"] is False
    check(body["navigation"], "ShellNavigation")


def test_session_admin_flag() -> None:
    om, *_ = two_personas()
    client, _ = make_shell(om, roles=("admin",))
    assert client.get("/bff/v1/shell/session").json()["isAdmin"] is True


def test_persona_select_result() -> None:
    om, qe, _ = two_personas()
    client, _ = make_shell(om)
    resp = client.put("/bff/v1/shell/persona", json={"action": "select", "personaId": qe["id"]})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    check(body, "PersonaChoiceResult")
    assert body["currentPersona"]["state"] == "selected"
    assert body["currentPersona"]["persona"]["id"] == qe["id"]
    assert body["savedAsDefault"] is True


def test_persona_defer_result() -> None:
    om, *_ = two_personas()
    client, _ = make_shell(om)
    resp = client.put("/bff/v1/shell/persona", json={"action": "defer"})
    assert resp.status_code == 200, resp.text
    check(resp.json(), "PersonaChoiceResult")
    assert resp.json()["currentPersona"] == {"state": "unselected", "needsChoice": False}


def test_persona_not_held_is_409_with_latest_list() -> None:
    om, qe, sqe = two_personas()
    other = om.add_persona("Other")
    client, _ = make_shell(om)
    resp = client.put("/bff/v1/shell/persona", json={"action": "select", "personaId": other["id"]})
    body = error(resp, 409, "shell.persona_not_held")
    check(body, "PersonaNotHeld")
    assert [p["id"] for p in body["details"]["personas"]] == [qe["id"], sqe["id"]]


@pytest.mark.parametrize(
    "payload",
    [{"action": "select"}, {"action": "maybe"}, {"action": "select", "personaId": "not-a-uuid"}],
)
def test_persona_choice_validation(payload: dict[str, Any]) -> None:
    om, *_ = two_personas()
    client, _ = make_shell(om)
    assert client.put("/bff/v1/shell/persona", json=payload).status_code == 422


def test_domains_shape() -> None:
    om, *_ = two_personas()
    client, _ = make_shell(om)
    resp = client.get("/bff/v1/shell/domains")
    assert resp.status_code == 200, resp.text
    domains = resp.json()["domains"]
    for d in domains:
        check(d, "DomainNode")
    assert domains[0]["fqn"] == "质量"
    assert domains[0]["children"][0]["fqn"] == "质量.来料检验"


def test_domain_apply_and_clear() -> None:
    om, *_ = two_personas()
    client, _ = make_shell(om)
    resp = client.put("/bff/v1/shell/domain", json={"domainFqn": "质量.来料检验"})
    assert resp.status_code == 200, resp.text
    check(resp.json()["currentDomain"], "DomainRef")
    assert resp.json()["currentDomain"]["fqn"] == "质量.来料检验"
    resp = client.put("/bff/v1/shell/domain", json={"domainFqn": None})
    assert resp.status_code == 200, resp.text
    assert resp.json() == {"currentDomain": None}


def test_domain_not_found_is_404() -> None:
    om, *_ = two_personas()
    client, _ = make_shell(om)
    resp = client.put("/bff/v1/shell/domain", json={"domainFqn": "不存在"})
    error(resp, 404, "shell.domain_not_found")


def test_domain_fqn_max_length() -> None:
    om, *_ = two_personas()
    client, _ = make_shell(om)
    assert client.put("/bff/v1/shell/domain", json={"domainFqn": "x" * 513}).status_code == 422


def test_domain_fqn_empty_string_is_422() -> None:
    """PR #7 评审：domainFqn 为空串不合契约（minLength 1）；清除领域用 null。"""
    om, *_ = two_personas()
    client, _ = make_shell(om)
    resp = client.put("/bff/v1/shell/domain", json={"domainFqn": ""})
    assert resp.status_code == 422
    assert not [r for r in om.requests if r.method == "PATCH"]


@pytest.mark.parametrize("method", ["get", "put"])
def test_navigation_persona_id_must_be_uuid(method: str) -> None:
    """PR #7 评审：路径参数 personaId 按契约 format: uuid 校验，不把任意字符串带到 OM。"""
    om, *_ = two_personas()
    client, _ = make_shell(om, roles=("admin",))
    path = "/bff/v1/shell/navigation/not-a-uuid"
    resp = client.get(path) if method == "get" else client.put(path, json={"items": nav()})
    assert resp.status_code == 422
    assert not [r for r in om.requests if "not-a-uuid" in str(r.url)]


def test_navigation_read_shape() -> None:
    om, qe, _ = two_personas()
    client, _ = make_shell(om, roles=("admin",))
    resp = client.get(f"/bff/v1/shell/navigation/{qe['id']}")
    assert resp.status_code == 200, resp.text
    check(resp.json(), "ShellNavigation")
    assert resp.json()["source"] == "default"


def nav(**hidden: bool) -> list[dict[str, Any]]:
    ids = ["home", "explore", "connections", "govern", "context-center"]
    return [
        {"id": i, "pageId": i, "title": i, "isHidden": hidden.get(i.replace("-", "_"), False)}
        for i in ids
    ]


def test_navigation_save_shape() -> None:
    om, qe, _ = two_personas()
    client, _ = make_shell(om, roles=("admin",))
    resp = client.put(f"/bff/v1/shell/navigation/{qe['id']}", json={"items": nav(connections=True)})
    assert resp.status_code == 200, resp.text
    check(resp.json()["outcome"], "WriteOutcome")
    check(resp.json()["navigation"], "ShellNavigation")
    assert resp.json()["outcome"]["status"] == "completed"


def test_navigation_all_hidden_is_422() -> None:
    om, qe, _ = two_personas()
    client, _ = make_shell(om, roles=("admin",))
    all_hidden = nav(home=True, explore=True, connections=True, govern=True, context_center=True)
    resp = client.put(f"/bff/v1/shell/navigation/{qe['id']}", json={"items": all_hidden})
    error(resp, 422, "shell.navigation_all_hidden")


def test_navigation_save_limits() -> None:
    om, qe, _ = two_personas()
    client, _ = make_shell(om, roles=("admin",))
    path = f"/bff/v1/shell/navigation/{qe['id']}"
    too_many = [{"id": f"x{i}", "isHidden": False} for i in range(51)]
    assert client.put(path, json={"items": too_many}).status_code == 422
    long_id = [{"id": "x" * 101, "isHidden": False}, *nav()]
    assert client.put(path, json={"items": long_id}).status_code == 422


def test_navigation_save_requires_admin() -> None:
    om, qe, _ = two_personas()
    client, _ = make_shell(om)
    resp = client.put(f"/bff/v1/shell/navigation/{qe['id']}", json={"items": nav()})
    assert resp.status_code == 403


def test_task_count_shape() -> None:
    om, *_ = two_personas()
    om.open_tasks = 3
    client, _ = make_shell(om)
    resp = client.get("/bff/v1/shell/task-count")
    assert resp.status_code == 200, resp.text
    assert resp.json() == {"open": 3}


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/bff/v1/shell/session"),
        ("GET", "/bff/v1/shell/domains"),
        ("GET", "/bff/v1/shell/task-count"),
    ],
)
def test_om_unavailable_is_502(method: str, path: str) -> None:
    om, *_ = two_personas()
    om.down = True
    client, _ = make_shell(om)
    error(client.request(method, path), 502, "upstream.unavailable")


@pytest.mark.parametrize(
    "path",
    [
        "/bff/v1/shell/session",
        "/bff/v1/shell/domains",
        "/bff/v1/shell/task-count",
        f"/bff/v1/shell/navigation/{uuid.uuid4()}",
    ],
)
def test_without_web_role_is_403(path: str) -> None:
    om, *_ = two_personas()
    client, _ = make_shell(om, roles=("business-user",))
    error(client.get(path), 403, "auth.web_access_denied")


@pytest.mark.parametrize(
    "path", ["/bff/v1/shell/session", "/bff/v1/shell/domains", "/bff/v1/shell/task-count"]
)
def test_anonymous_is_401(signed_client: TestClient, path: str) -> None:
    resp = signed_client.get(path)
    assert resp.status_code == 401
    jsonschema.validate(resp.json(), ERROR)


@pytest.mark.parametrize(
    ("body", "valid"),
    [
        ({"status": "completed"}, True),
        ({"status": "pending_approval", "changeRequestId": str(uuid.uuid4())}, True),
        ({"status": "in_progress", "jobId": "j1", "pendingChangeCount": 2}, True),
        ({"status": "saved"}, False),
        ({"status": "in_progress", "pendingChangeCount": -1}, False),
        ({}, False),
    ],
)
def test_write_outcome_schema(body: dict[str, Any], valid: bool) -> None:
    if valid:
        check(body, "WriteOutcome")
    else:
        with pytest.raises(jsonschema.ValidationError):
            check(body, "WriteOutcome")


def test_personas_shape_and_admin_only() -> None:
    om, *_ = two_personas()
    om.add_persona("Unheld")
    admin, _ = make_shell(om, roles=("admin",))
    resp = admin.get("/bff/v1/shell/personas")
    assert resp.status_code == 200, resp.text
    for p in resp.json()["personas"]:
        check(p, "PersonaRef")
    assert len(resp.json()["personas"]) == 3
    user, _ = make_shell(om)
    error(user.get("/bff/v1/shell/personas"), 403, "shell.admin_required")


def test_write_outcome_cites_om_client_rules() -> None:
    """T053：WriteOutcome 描述引用 OM 写响应信号的识别规则，供各特性复用时查阅。"""
    description = SPEC["components"]["schemas"]["WriteOutcome"]["description"]
    assert "specs/042-ai-shell/contracts/om-client-rules.md 第 4 节" in description


def test_bff_contract_version_is_0_5_0_after_044() -> None:
    """044 先合入占用 0.4.0，042 顺延到 0.5.0，并在说明里登记（主协调会话 2026-12-17）。"""
    assert SPEC["info"]["version"] == "0.5.0"
    assert "042（0.5.0）" in SPEC["info"]["description"]


def test_persona_ref_legacy_and_disambiguated() -> None:
    legacy = {"id": str(uuid.uuid4()), "fqn": "QE", "name": "质量"}
    check(legacy, "PersonaRef")
    check({**legacy, "fixedName": "QE", "disambiguate": True}, "PersonaRef")
    with pytest.raises(jsonschema.ValidationError):
        check({**legacy, "disambiguate": "yes"}, "PersonaRef")


def test_navigation_success_must_verify_document() -> None:
    om, qe, _ = two_personas()
    client, _ = make_shell(om, roles=("admin",))
    resp = client.put(f"/bff/v1/shell/navigation/{qe['id']}", json={"items": nav()})
    assert resp.status_code == 200
    operations = [req.method for req in om.requests if "/docStore" in req.url.path]
    assert operations == ["GET", "POST", "GET"]
