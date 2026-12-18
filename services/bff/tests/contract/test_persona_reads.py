import pytest
from contract_helpers import check
from persona_fixtures import PersonaOM, provide_test_audit
from shell_helpers import make_shell

BASE = "/bff/v1/personas"


@pytest.mark.parametrize("size", [0, 100, 101, 200, 201])
def test_directory(size: int) -> None:
    om = PersonaOM(size)
    client, _ = make_shell(om)
    ids = []
    params = {"limit": "100"}
    while True:
        resp = client.get(BASE, params=params)
        assert resp.status_code == 200, resp.text
        data = resp.json()
        check(data, "ManagedPersonaPage")
        assert not data["canCreate"] and not data["canCreateWithMembers"]
        ids.extend(r["id"] for r in data["items"])
        if "next" not in data:
            break
        params["after"] = data["next"]
    assert ids == list(om.personas)


def test_filter_cursor_and_count() -> None:
    om = PersonaOM(201)
    client, _ = make_shell(om)
    page = client.get(BASE).json()
    assert len(page["items"]) == 20
    for q in ("  alPHA  ", "p200", "组199"):
        hits = client.get(BASE, params={"q": q}).json()["items"]
        assert len(hits) == 1
        assert hits[0]["nameCollision"] == (q != "组199")
        assert hits[0]["directCount"] == 0
    assert client.get(BASE, params={"q": "other", "after": page["next"]}).status_code == 409
    om.add_persona("added")
    assert client.get(BASE, params={"after": page["next"]}).status_code == 409
    for bad in ({"limit": "0"}, {"limit": "101"}, {"after": ""}):
        assert client.get(BASE, params=bad).status_code == 422


def test_detail_only_complete_explicit_users_count() -> None:
    om = PersonaOM(2)
    client, _ = make_shell(om)
    p = next(iter(om.personas.values()))
    url = BASE + "/" + p["id"]
    member = {"type": "user", "name": "bob", "id": om.me["id"], "email": "private"}
    p["users"] = [member, member]
    body = client.get(url).json()
    check(body, "ManagedPersonaDetail")
    assert body["directCount"] == 1 and "email" not in body["directMembers"][0]
    assert not body["canEdit"] and not body["canManageMembers"]
    for bad in (None, [{"id": "invalid"}], [{"type": "team", "id": om.me["id"]}]):
        p["users"] = bad
        data = client.get(url).json()
        assert data["directCount"] is None and data["directMembers"] is None
    assert client.get(url + "x").status_code == 422
    assert client.get(BASE + "/" + om.me["id"]).status_code == 404


def test_failed_page_and_retry() -> None:
    om = PersonaOM(101)
    om.failure = "missing"
    client, _ = make_shell(om)
    assert client.get(BASE).status_code == 502
    om.failure = ""
    assert client.get(BASE).status_code == 200


@pytest.fixture(autouse=True)
def audit_sink(monkeypatch: pytest.MonkeyPatch) -> None:
    provide_test_audit(monkeypatch)
