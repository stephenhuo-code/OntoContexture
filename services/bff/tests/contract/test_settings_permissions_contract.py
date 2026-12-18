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


def test_permission_parts_and_rule_sets() -> None:
    from uuid import uuid4

    import jsonschema
    import pytest

    body = {
        "membership": {"status": "ready", "teams": [], "directRoles": [], "inheritedRoles": []},
        "digest": {"status": "failed"},
    }
    check(body, "SettingsPermissions")
    for key in body:
        with pytest.raises(jsonschema.ValidationError):
            check({key: body[key]}, "SettingsPermissions")
    for status in ("denied", "failed", "unconfigured"):
        check({**body, "digest": {"status": status}}, "SettingsPermissions")
        with pytest.raises(jsonschema.ValidationError):
            check({**body, "digest": {"status": status, "totalRoles": 0}}, "SettingsPermissions")
    policy = {
        "policy": {"id": str(uuid4()), "type": "policy"},
        "ruleCount": 2,
        "allowedOperations": ["ViewAll"],
        "deniedOperations": ["ViewAll"],
    }
    check(policy, "PolicySummary")
    for key in ("allowedOperations", "deniedOperations"):
        check({**policy, key: []}, "PolicySummary")
        with pytest.raises(jsonschema.ValidationError):
            check({**policy, key: ["ViewAll", "ViewAll"]}, "PolicySummary")
        with pytest.raises(jsonschema.ValidationError):
            check({k: v for k, v in policy.items() if k != key}, "PolicySummary")
