from typing import Any

from contract_helpers import check
from om_fake import FakeOM
from shell_helpers import make_shell


class MemberOM(FakeOM):
    def _logged_in_user(self, fields: str) -> dict[str, Any]:
        return {**self.me, "isAdmin": True, "roles": [], "inheritedRoles": []}


def test_membership_survives_summary_failure() -> None:
    om = MemberOM()
    client, _ = make_shell(om)
    r = client.get("/bff/v1/settings/permissions")
    assert r.status_code == 200
    check(r.json(), "SettingsPermissions")
    assert r.json()["membership"]["status"] == "ready"
    assert r.json()["digest"] == {"status": "failed"}
