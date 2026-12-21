"""047 成员只读扩展与既有投影兼容性。"""

from typing import cast

import jsonschema
import pytest
from contract_helpers import SPEC, check, make
from fastapi import FastAPI
from om_fake import FakeOM

PREFIX = "/bff/v1/members"
ID = "00000000-0000-4000-8000-000000000001"
USER = {"type": "user", "id": ID, "name": "甲"}
ISSUE = {"state": "unavailable"}
DOMAINS = [{"fqn": "a.b", "name": "b"}]
INFO = {
    "description": "研发",
    "email": "team@example.org",
    "subscription": "news",
    "domains": DOMAINS,
    "owners": [USER],
    "userCount": 0,
}
NODE = {
    "team": dict(USER, type="team"),
    "teamType": "Group",
    "path": [ID],
    "hasVisibleChildren": False,
}


def test_organization_and_filter_routes() -> None:
    runtime = cast(FastAPI, make(FakeOM()).app).openapi()["paths"]
    for paths in (SPEC["paths"], runtime):
        route = paths[PREFIX + "/organization"]
        assert set(route) == {"get"}
        assert route["get"]["operationId"] == "getMemberOrganization"
        params = paths[PREFIX + "/users"]["get"]["parameters"]
        flag = next(p for p in params if p.get("name") == "adminsOnly")
        assert flag["in"] == "query" and not flag.get("required", False)
        check_flag = jsonschema.Draft202012Validator(flag["schema"])
        assert check_flag.is_valid(True) and not check_flag.is_valid("true")


def test_user_projections() -> None:
    row = {"user": USER, "contactEmail": "a@example.org", "isAdmin": False}
    roles = {"state": "ready", "value": {"direct": [], "inherited": []}}
    check({"user": USER}, "MemberRow")
    for block in (roles, ISSUE):
        check(dict(row, roles=block), "MemberRow")
        check(
            dict(
                row,
                roles=block,
                teams=ISSUE,
                personas=ISSUE,
                domains={"state": "ready", "value": DOMAINS},
                defaultPersona={"state": "ready", "value": None},
            ),
            "MemberDetail",
        )
    with pytest.raises(jsonschema.ValidationError):
        check(dict(row, roles=[]), "MemberRow")


def test_team_and_organization_projections() -> None:
    check({}, "MemberOrganization")
    check(dict(INFO, name="组织"), "MemberOrganization")
    check(dict(INFO, node=NODE, defaultRoles=ISSUE, defaultPersona=ISSUE), "TeamDetail")
    check(dict(NODE, description="组", childCount=0, assetCount=0, userCount=0), "TeamNode")
    for field in ("childCount", "assetCount", "userCount"):
        with pytest.raises(jsonschema.ValidationError):
            check({**NODE, field: -1}, "TeamNode")
    with pytest.raises(jsonschema.ValidationError):
        check(dict(NODE, teamType="Department", assetCount=0), "TeamNode")
    with pytest.raises(jsonschema.ValidationError):
        check({"secret": "hidden"}, "MemberOrganization")
