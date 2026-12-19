"""Offline checks of probe assertions only. These do not exercise an OM deployment."""

import httpx
import pytest
from persona_probe import Body

from services.bff.tests.integration.test_persona_context_access import AccessLab, Subject, observe
from services.bff.tests.integration.test_persona_navigation import reordered


def test_probe_preserves_unknown_neighbors_and_does_not_submit_them() -> None:
    raw: list[Body] = [
        {"id": k, "isHidden": False}
        for k in ("t046-start", "home", "t046-x", "explore", "t046-y", "more")
    ]
    lead, home, x, explore, y, more = raw
    more["children"] = [{"id": "govern"}, {"id": "t046-nested"}]
    edited, expected = reordered(raw)
    assert expected == [lead, explore, y, home, x, more]
    assert [item["id"] for item in edited] == ["explore", "home", "more"]
    assert edited[-1]["children"] == [{"id": "govern"}] and len(more["children"]) == 2
    with pytest.raises(AssertionError):
        reordered(expected)


@pytest.mark.parametrize("leak", ["me", "p", "none"])
def test_departure_detects_default_or_explicit_context_leak(leak: str) -> None:
    seen: list[str] = []

    def handle(r: httpx.Request) -> httpx.Response:
        path = r.url.path
        seen.append(path)
        if path == "/bff/v1/members/users/u":
            return httpx.Response(
                200,
                json={
                    "user": {"id": "u"},
                    "personas": {"state": "ready", "value": {"direct": [], "inherited": []}},
                },
            )
        if path == "/bff/v1/shell/session":
            return httpx.Response(
                200, json={"isAdmin": False, "personas": [], "currentPersona": {}}
            )
        if path == "/bff/v1/shell/persona":
            assert r.method == "PUT"
            return httpx.Response(409, json={"code": "shell.persona_not_held"})
        assert (
            path in ("/personas/p/context", "/personas/me/context")
            and r.url.params["format"] == "json"
        )
        return httpx.Response(
            200 if path.split("/")[2] == leak else 403, json={"persona": {"id": "p"}}
        )

    with httpx.Client(
        transport=httpx.MockTransport(handle), base_url="https://offline.invalid/"
    ) as client:
        subject = Subject(client, client)
        lab = AccessLab(subject, "u", "p", "t", "s", lambda: None, lambda: subject)
        if leak == "none":
            observe(lab, subject, set(), False, True)
        else:
            with pytest.raises(AssertionError):
                observe(lab, subject, set(), False, True)
        assert seen[-3:] == ["/personas/p/context", "/personas/me/context", "/bff/v1/shell/persona"]
