"""对照两个同主体不同浏览域的独立会话以及事先核验的 OM 引用。"""

import pytest

from .test_members_access import actor, collect, ids, read

pytestmark = pytest.mark.cluster


def test_user_set_and_relationships() -> None:
    for role in ("BOTH", "OTHER_DOMAIN"):
        with actor(role) as client:
            values = collect(client, "users")
            actual = [row["user"]["id"] for row in values]
            assert len(actual) == len(set(actual)) and set(actual) == set(ids("DIRECTORY"))
            (subject,) = ids("SUBJECT_ID")
            assert subject in actual
            detail = read(client, "users/" + subject)
            assert detail["user"]["id"] == subject
            assert not {"email", "isAdmin", "authenticationMechanism"} & detail["user"].keys()
            for key, label in (("roles", "ROLE"), ("personas", "PERSONA")):
                assert detail[key]["state"] == "ready"
                value = detail[key]["value"]
                assert {r["id"] for r in value["direct"]} == set(ids(label + "_DIRECT"))
                inherited = value["inherited"]
                assert {r.get("persona", r)["id"] for r in inherited} == set(
                    ids(label + "_INHERITED")
                )
            assert {r["user"]["id"] for r in collect(client, "users")} == set(actual)
