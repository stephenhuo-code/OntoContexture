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
