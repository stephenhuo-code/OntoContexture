from typing import Any

import pytest
from contract_helpers import check
from om_fake import FakeOM
from shell_helpers import make_shell


class PersonalOM(FakeOM):
    def _logged_in_user(self, fields: str) -> dict[str, Any]:
        return {**self.me, "isAdmin": True, "domains": []}


@pytest.mark.parametrize(
    ("email", "verified", "shown"),
    [
        ("a@company.org", True, True),
        ("a@company.org", False, False),
        ("a@company.org", None, False),
        ("a@CONTEXTURE.LOCAL", True, False),
        (None, True, False),
    ],
)
def test_profile_projection(email: str | None, verified: bool | None, shown: bool) -> None:
    om = PersonalOM()
    om.me.update(email=email, isEmailVerified=verified, description="第一行\n第二行")
    client, _ = make_shell(om)
    r = client.get("/bff/v1/settings/profile")
    assert r.status_code == 200
    body = r.json()
    check(body, "SettingsProfile")
    assert body["core"]["contactEmail"] == (email if shown else None)
    assert body["core"]["canEditDescription"] is False
    assert body["personalDefault"] == {"status": "ready", "persona": None}
    if email and not shown:
        assert email not in r.text


def test_bio_gate() -> None:
    om = PersonalOM()
    om.me.update(description="before")
    client, _ = make_shell(om)
    url = "/bff/v1/settings/profile/bio"
    data = {"description": "after", "originalDescription": "before"}
    assert client.patch(url, json={**data, "userId": "x"}).status_code == 422
    assert client.patch(url, json=data).status_code == 503
    assert not any(r.method == "PATCH" for r in om.requests)


@pytest.mark.parametrize("mode", ["same", "system", "unheld", "unknown", "incomplete"])
def test_personal_default_states(mode: str) -> None:
    om = PersonalOM()
    p = om.add_persona("one", display="同名", default=mode == "system")
    q = om.add_persona("two", display="同名")
    if mode != "unheld":
        om.assign(p, inherited=(q,))
    om.me["defaultPersona"] = om.ref(p, "persona")
    if mode == "unknown":
        om.fail_persona_read = 503
    if mode == "incomplete":
        del om.me["inheritedPersonas"]
    client, _ = make_shell(om)
    body = client.get("/bff/v1/settings/profile").json()
    check(body, "SettingsProfile")
    result = body["personalDefault"]
    if mode in ("unknown", "incomplete"):
        assert result == {"status": "failed"}
    elif mode == "same":
        assert result["persona"] == {
            "id": p["id"],
            "type": "persona",
            "name": "同名",
            "fixedName": "one",
            "disambiguate": True,
        }
    else:
        assert result == {"status": "ready", "persona": None}


@pytest.mark.parametrize(
    "body",
    [
        {"description": "new"},
        {"originalDescription": 1, "description": "new"},
        {"originalDescription": None, "description": False},
        {"originalDescription": "a", "description": "b", "patch": []},
        {"originalDescription": None, "description": None},
    ],
)
def test_bio_only_two_fields(body: dict[str, Any]) -> None:
    client, _ = make_shell(PersonalOM())
    assert client.patch("/bff/v1/settings/profile/bio", json=body).status_code == 422


@pytest.mark.parametrize("status", [200, 202, 403, 409, 502, 503])
def test_bio_response_mapping(monkeypatch: pytest.MonkeyPatch, status: int) -> None:
    from contexture_bff.api import settings
    from contexture_core.errors import ContextureError

    async def operation(*args: Any, **kwargs: Any) -> dict[str, Any]:
        assert args[3:] == (None, "new")
        if status == 200:
            return {"description": "new", "outcome": {"status": "completed"}}
        if status == 202:
            return {"outcome": {"status": "in_progress", "jobId": "job"}}
        raise ContextureError("settings.error", "保存失败", status_code=status)

    monkeypatch.setattr(settings, "save_bio", operation)
    client, _ = make_shell(PersonalOM())
    reply = client.patch(
        "/bff/v1/settings/profile/bio", json={"originalDescription": None, "description": "new"}
    )
    assert reply.status_code == status
    if status in (200, 202):
        check(reply.json(), "BioConfirmed" if status == 200 else "BioPending")


@pytest.mark.parametrize("fault", ["type", "deleted", "label", "duplicate"])
def test_profile_and_shell_use_same_verified_holdings(fault: str) -> None:
    om = PersonalOM()
    p = om.add_persona("direct", display="直接名称")
    om.assign(p, inherited=(p,))
    om.set_default(p)
    if fault == "type":
        om.me["defaultPersona"]["type"] = "team"
    elif fault == "deleted":
        om.me["personas"][0]["deleted"] = True
    elif fault == "label":
        om.me["personas"][0]["displayName"] = 123
    else:
        om.me["inheritedPersonas"][0]["displayName"] = "继承名称"
    client, _ = make_shell(om)
    body = client.get("/bff/v1/settings/profile").json()
    check(body, "SettingsProfile")
    result = body["personalDefault"]
    if fault == "duplicate":
        current = client.get("/bff/v1/shell/session").json()["personas"]
        assert result["persona"]["name"] == current[0]["name"] == "直接名称"
    else:
        assert result == {"status": "failed"}
        assert not any(path.startswith("/personas/") for _, path in om.calls)


@pytest.mark.parametrize("status", [403, 503])
def test_profile_reads_old_default_after_switch_write_failed(status: int) -> None:
    om = PersonalOM()
    old = om.add_persona("old", display="同名")
    target = om.add_persona("target", display="同名")
    om.assign(old, inherited=(target,))
    om.set_default(old)
    om.fail_user_patch = status
    client, _ = make_shell(om)
    result = client.put(
        "/bff/v1/shell/persona", json={"action": "select", "personaId": target["id"]}
    ).json()
    assert result["notSavedReason"] == "write_failed"
    assert result["currentPersona"]["persona"]["id"] == target["id"]
    profile = client.get("/bff/v1/settings/profile").json()
    check(profile, "SettingsProfile")
    default = profile["personalDefault"]["persona"]
    assert default["id"] == old["id"]
    assert default["fixedName"] == "old" and default["disambiguate"]
