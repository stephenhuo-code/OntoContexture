"""V4. One ordinary subject, dedicated target. No mutation of OM defaults for setup/cleanup."""

from collections.abc import Callable
from dataclasses import dataclass

import httpx
import pytest
from persona_probe import read

pytestmark = pytest.mark.cluster


@dataclass(frozen=True)
class Subject:
    browser: httpx.Client  # BFF session
    delegated: httpx.Client  # same user, OM /v1, no active-persona header


@dataclass(frozen=True)
class AccessLab:
    initial: Subject
    user: str
    target: str
    team: str
    other_team: str
    leave: Callable[[], None]
    relogin: Callable[[], Subject]


def observe(
    lab: AccessLab, subject: Subject, teams: set[str], direct: bool, fallback: bool
) -> None:
    person = read(subject.browser, "/bff/v1/members/users/" + lab.user)
    assert person["user"]["id"] == lab.user
    assert person["personas"]["state"] == "ready"
    sources = person["personas"]["value"]
    assert (lab.target in {p["id"] for p in sources["direct"]}) == direct
    assert {
        team["id"]
        for row in sources["inherited"]
        if row["persona"]["id"] == lab.target
        for team in row["sources"]
    } == teams
    held = direct or bool(teams)
    session = read(subject.browser, "/bff/v1/shell/session")
    assert not session["isAdmin"]
    assert (lab.target in {p["id"] for p in session["personas"]}) == held
    if not held:
        assert (session["currentPersona"].get("persona") or {}).get("id") != lab.target
    # Collect both decisions even if an obsolete default still grants access.
    results = [
        subject.delegated.get(
            f"personas/{key}/context", params={"format": "json"}, follow_redirects=False
        )
        for key in (lab.target, "me")
    ]
    if not held:
        switch = subject.browser.put(
            "/bff/v1/shell/persona",
            json={"action": "select", "personaId": lab.target},
            follow_redirects=False,
        )
        assert switch.status_code == 409 and switch.json()["code"] == "shell.persona_not_held"
    for result, expected in zip(
        results, [200 if held else 403, (200 if held else 403) if fallback else 404], strict=True
    ):
        assert result.status_code == expected
        if expected == 200:
            assert result.json()["persona"]["id"] == lab.target


@pytest.mark.parametrize("source", ["sole", "direct", "other_team"])
@pytest.mark.parametrize("personal", [False, True])
@pytest.mark.parametrize("system", [False, True])
def test_access_after_departure(
    persona_access_lab: AccessLab, source: str, personal: bool, system: bool
) -> None:
    lab = persona_access_lab
    assert lab.team != lab.other_team
    rest = {lab.other_team} if source == "other_team" else set()
    direct = source == "direct"
    # OM returns the effective default. Fixture must establish personal before system.
    me = read(lab.initial.delegated, "users/loggedInUser", fields="defaultPersona")
    assert me["id"] == lab.user and not me.get("isAdmin") and not me.get("isBot")
    assert (me.get("defaultPersona") or {}).get("id") == (
        lab.target if personal or system else None
    )
    assert read(lab.initial.delegated, "personas/" + lab.target)["default"] is system
    observe(lab, lab.initial, rest | {lab.team}, direct, personal or system)
    lab.leave()
    observe(lab, lab.initial, rest, direct, personal or system)
    fresh = lab.relogin()
    assert fresh.browser is not lab.initial.browser
    assert read(fresh.delegated, "users/loggedInUser")["id"] == lab.user
    observe(lab, fresh, rest, direct, personal or system)
    if rest or direct:
        response = fresh.browser.put(
            "/bff/v1/shell/persona",
            json={"action": "select", "personaId": lab.target},
            follow_redirects=False,
        )
        assert response.status_code == 200
        assert response.json()["currentPersona"]["persona"]["id"] == lab.target
