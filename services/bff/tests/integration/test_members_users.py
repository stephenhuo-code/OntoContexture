"""对照两个同主体不同浏览域的独立会话以及事先核验的 OM 引用。"""

import pytest

from .test_members_access import actor, collect, identity, ids, read

pytestmark = pytest.mark.cluster


def test_user_set_and_relationships() -> None:
    sessions: list[tuple[str, str, object]] = []
    for role in ("BOTH", "OTHER_DOMAIN"):
        with actor(role) as client:
            sessions.append(identity(client))
            access = client.get("settings/access")
            assert access.status_code == 200
            for field in ("memberUsers", "memberTeams"):
                assert access.json()[field] == "visible"
            values = collect(client, "users", size=2)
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
            assert len(actual) > 2
            assert int(input("本次 OM 目录调用与权限调用携带 domain 的请求总数：")) == 0
            assert int(input("本次 OM 目录原始分页数：")) > 1
            assert not set(ids("EXCLUDED_USERS")).intersection(actual)
            assert set(ids("NON_SYNC_USERS")) <= set(actual)
            for row in detail["personas"]["value"]["inherited"]:
                assert {t["id"] for t in row["sources"]} == set(
                    ids("SOURCES_" + row["persona"]["id"].replace("-", "_"))
                )
            assert detail["teams"]["state"] == "ready"
            assert {t["id"] for t in detail["teams"]["value"]} == set(ids("SUBJECT_TEAMS"))
    assert sessions[0][:2] == sessions[1][:2] and sessions[0][2] != sessions[1][2]
    with actor("USERS") as client:
        assert all("teams" not in r for r in collect(client, "users"))
        limited = read(client, "users/" + subject)
        assert "value" not in limited["teams"]
        assert not {"email", "isAdmin", "authenticationMechanism"} & limited["user"].keys()
        read(client, "users/" + ids("HIDDEN_ID")[0], 403)


def test_no_new_profiles_and_field_scope() -> None:
    # 仅由独立核验人查 OM 全目录计数。BFF 可见集合本身不能证明未建档。
    with actor("FIELD_LIMITED") as client:
        before = int(input("核验人请输入操作前 OM 全目录用户数（冻结其他变更）："))
        assert before >= len(ids("DIRECTORY"))
        (subject,) = ids("SUBJECT_ID")
        assert subject in {r["user"]["id"] for r in collect(client, "users")}
        detail = read(client, "users/" + subject)
        assert detail["user"]["id"] == subject
        assert detail["roles"] == {"state": "denied"}
        assert detail["teams"]["state"] == "ready"
    assert int(input("请重新读取操作后 OM 全目录用户数：")) == before
