"""046 with the actual 045 assembly and the existing 042 browser routes."""

from typing import Any

import httpx
import pytest
from persona_fixtures import PersonaOM
from shell_helpers import make_shell

ROOT = "/bff/v1/shell"


@pytest.mark.parametrize("count", [100, 101, 200, 201])
def test_independent_navigation_cross_page(count: int) -> None:
    om = PersonaOM(count, admin=False)
    om.view_all = False
    client, _ = make_shell(om, roles=("admin",))
    result = client.get(ROOT + "/personas")
    assert result.status_code == 200
    rows = result.json()["personas"]
    assert [r["id"] for r in rows] == list(om.personas)
    assert [r["fixedName"] for r in rows if r["disambiguate"]] == ["P000", f"P{count - 1:03}"]
    assert rows[-1]["name"] == "同名"
    assert all(path == "/personas" for _, path in om.calls)
    assert all("offset" not in r.url.params and "domain" not in r.url.params for r in om.requests)
    assert len(om.calls) == (count + 99) // 100
    assert client.get("/bff/v1/personas").status_code == 403


@pytest.mark.parametrize("failure", ["duplicate", "cycle", "missing", "short", "down"])
def test_navigation_cannot_use_partial_catalog(failure: str) -> None:
    om = PersonaOM(201)
    client, _ = make_shell(om, roles=("admin",))
    om.failure = failure
    result = client.get(ROOT + "/personas")
    assert result.status_code >= 500 and "personas" not in result.json()
    om.failure = ""
    assert len(client.get(ROOT + "/personas").json()["personas"]) == 201


class LostDocument(PersonaOM):
    def _shell(
        self, req: httpx.Request, path: str, q: dict[str, str], body: Any
    ) -> httpx.Response | None:
        reply = super()._shell(req, path, q, body)
        if path == "/docStore" and req.method == "POST":
            self.documents.clear()
        return reply


@pytest.mark.parametrize("case", ["saved", "read_denied", "write_denied", "lost", "read_error"])
def test_navigation_document_confirmation(case: str) -> None:
    om = LostDocument(1) if case == "lost" else PersonaOM(1)
    client, _ = make_shell(om, roles=("admin",))
    path = ROOT + "/navigation/" + next(iter(om.personas))
    assert client.get(path).json()["source"] == "default"
    if case == "read_denied":
        om.fail_doc_read = 403
    if case == "read_error":
        om.fail_doc_read = 503
    if case == "write_denied":
        om.fail_doc_write = 403
    body = {"items": [{"id": "home", "title": "home", "pageId": "home", "isHidden": False}]}
    response = client.put(path, json=body)
    if case in ("read_denied", "read_error"):
        assert response.status_code >= 400
        assert all(method == "GET" for method, _ in om.calls)
    elif case == "write_denied":
        assert response.status_code == 403
    else:
        assert om.calls[-2:] == [("POST", "/docStore"), ("GET", "/docStore/name/persona.P000")]
        if case == "lost":
            assert response.status_code == 502
            assert response.json()["code"] == "shell.navigation_unconfirmed"
        else:
            assert response.status_code == 200
            assert response.json()["outcome"]["status"] == "completed"
            assert client.get(path).json() == {
                **response.json()["navigation"],
                "raw": body["items"],
            }


def test_held_default_relogin_and_management_agree() -> None:
    om = PersonaOM(2)
    a, b = om.personas.values()
    om.assign(a, inherited=(b,))
    b["default"] = True
    client, _ = make_shell(om)
    for item, saved in [(a, True), (b, False)]:
        reply = client.put(ROOT + "/persona", json={"action": "select", "personaId": item["id"]})
        assert reply.json()["savedAsDefault"] is saved
    fresh, _ = make_shell(om)
    assert fresh.get(ROOT + "/session").json()["currentPersona"]["needsChoice"]
    a["default"], b["default"] = True, False
    current = fresh.get("/bff/v1/personas/system-default").json()
    assert current["current"]["id"] == a["id"] and not current["canChange"]
    session = fresh.get(ROOT + "/session").json()
    assert session["currentPersona"]["persona"]["id"] == b["id"]
    assert all(p["disambiguate"] for p in session["personas"])


def test_navigation_rejects_total_drift_even_if_last_page_matches() -> None:
    class Drift(PersonaOM):
        def _shell(
            self, req: httpx.Request, path: str, q: dict[str, str], body: Any
        ) -> httpx.Response | None:
            response = super()._shell(req, path, q, body)
            if path == "/personas" and response and "after" not in q:
                data = response.json()
                data["paging"]["total"] += 1
                return self._ok(data)
            return response

    client, _ = make_shell(Drift(101), roles=("admin",))
    rejected = client.get(ROOT + "/personas")
    assert rejected.status_code == 502
    assert rejected.json()["code"] == "persona.incomplete"


@pytest.mark.parametrize("fqn", [None, "", "   "])
def test_missing_fqn_never_probes_or_creates_a_guessed_document(fqn: str | None) -> None:
    om = PersonaOM(1, admin=False)
    om.view_all = False
    p = next(iter(om.personas.values()))
    p["fullyQualifiedName"] = fqn
    client, _ = make_shell(om, roles=("admin",))
    path = ROOT + "/navigation/" + p["id"]
    assert client.get(path).status_code == 502
    body = {"items": [{"id": "home", "title": "home", "pageId": "home", "isHidden": False}]}
    assert client.put(path, json=body).status_code == 502
    assert not any("/docStore" in path for _, path in om.calls)
    assert not om.documents


def test_navigation_readback_next_member_entry_and_switch() -> None:
    admin = PersonaOM(2, admin=False)
    admin.view_all = False
    a, b = admin.personas.values()
    editor, _ = make_shell(admin, roles=("admin",))
    path = ROOT + "/navigation/" + b["id"]
    body = {
        "items": [{"id": "explore", "title": "explore", "pageId": "explore", "isHidden": False}]
    }
    saved = editor.put(path, json=body)
    assert saved.status_code == 200
    assert saved.json()["outcome"]["status"] == "completed"
    nav = saved.json()["navigation"]
    assert nav["source"] == "persona" and nav["items"][0]["id"] == "explore"
    other = PersonaOM(admin=False)
    other.me["id"] = "7f8400f0-78b5-451a-b0e5-185fbbe8fa46"
    assert other.me["id"] != admin.me["id"]
    other.personas = admin.personas.copy()
    other.documents = admin.documents.copy()
    other.assign(a, inherited=(b,))
    other.set_default(a)
    client, _ = make_shell(other)
    assert client.get(ROOT + "/session").json()["navigation"]["source"] == "default"
    result = client.put(ROOT + "/persona", json={"action": "select", "personaId": b["id"]})
    assert result.json()["navigation"] == nav
    fresh, _ = make_shell(other)
    assert fresh.get(ROOT + "/session").json()["navigation"] == nav
