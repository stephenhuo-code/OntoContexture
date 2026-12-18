from typing import Any
from uuid import uuid4

import pytest
from contract_helpers import check

from contexture_bff.adapters.om_settings import permission_digest


def test_opposite_grants() -> None:
    user_id = str(uuid4())
    policy = {"id": str(uuid4()), "type": "policy", "name": "Policy", "secret": "omitted"}
    role = {"id": str(uuid4()), "type": "role", "name": "Role"}
    team = {"id": str(uuid4()), "type": "team", "name": "Team"}
    allow = {
        "policy": policy,
        "rules": [{"effect": "allow", "operations": ["ViewAll"], "condition": "private"}],
    }
    deny = {"policy": policy, "rules": [{"effect": "deny", "operations": ["ViewAll"]}]}
    info: dict[str, Any] = {
        "user": {"id": user_id},
        "summary": {
            "totalRoles": 1,
            "totalPolicies": 1,
            "totalRules": 2,
            "teamCount": 1,
            "effectiveOperations": ["ViewAll"],
            "deniedOperations": ["ViewAll"],
        },
        "directRoles": [{"role": role, "policies": [allow]}],
        "teamPermissions": [
            {"team": team, "teamHierarchy": [team], "rolePermissions": [], "directPolicies": [deny]}
        ],
    }
    result = permission_digest(info, user_id)
    check(result, "PermissionDigest")
    assert result["grants"][0]["policies"][0]["allowedOperations"] == ["ViewAll"]
    assert result["grants"][1]["policies"][0]["deniedOperations"] == ["ViewAll"]
    assert result["grants"][1]["role"] is None
    assert result["totalRules"] == 2
    assert result["totalRoles"] == result["totalPolicies"] == result["teamCount"] == 1
    for missing in info["summary"]:
        incomplete = {key: value for key, value in info["summary"].items() if key != missing}
        with pytest.raises(ValueError):
            permission_digest({**info, "summary": incomplete}, user_id)
    assert "private" not in str(result) and "secret" not in str(result)
    with pytest.raises(ValueError):
        permission_digest(info, str(uuid4()))
    del deny["rules"]
    with pytest.raises(ValueError):
        permission_digest(info, user_id)
