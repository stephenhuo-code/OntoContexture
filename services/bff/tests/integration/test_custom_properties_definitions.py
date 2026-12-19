"""定义管理的隔离权限矩阵与独立条件写门禁。"""

import pytest
from custom_properties_gate import ROOT, Window, exercise

pytestmark = pytest.mark.cluster


@pytest.mark.parametrize(
    "case,status",
    [
        ("hidden", 403),
        ("restricted", 403),
        ("read", 200),
        ("create_only", 200),
        ("edit_only", 200),
        ("both", 200),
    ],
)
async def test_definitions(cp049: Window, case: str, status: int) -> None:
    async with cp049.open(case, "table") as env:
        path = ROOT + "definitions/table"
        res = await env.browser.get(path)
        assert res.status_code == status
        if status == 200:
            assert res.json()["items"] and "revision" not in res.json()
            assert not res.json()["canCreate"] and not res.json()["canEdit"]
        else:
            assert "items" not in res.json()
        if case == "create_only":
            for name, expected in (("t049.key", 409), ("T049.KEY", 409), ("t049.new", 503)):
                refusal = await env.browser.post(
                    path,
                    json={
                        "revision": "blocked",
                        "name": name,
                        "description": "t049",
                        "fieldType": "string",
                    },
                )
                assert refusal.status_code == expected
        evidence = await env.evidence()
        assert evidence.audited and evidence.writes == 0
        if status == 200:
            assert (
                evidence.rights.intersection({"type.Create", "type.EditAll"})
                == {
                    "read": set(),
                    "create_only": {"type.Create"},
                    "edit_only": {"type.EditAll"},
                    "both": {"type.EditAll", "type.Create"},
                }[case]
            )


@pytest.mark.parametrize("action", ["edit", "append"])
@pytest.mark.parametrize("case", ["race", "rollback", "revoked"])
async def test_upstream_gate_type(cp049: Window, action: str, case: str) -> None:
    async with cp049.open(action + "_" + case, "table") as env:
        await exercise(env, action, case)
