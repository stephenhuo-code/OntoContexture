"""定义管理的隔离权限矩阵与独立条件写门禁。"""

import pytest
from custom_properties_gate import ROOT, Window, exercise, measure_reads, verify_filtering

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
        with measure_reads(env.primary.om) as traffic:
            res = await env.browser.get(path)
            assert res.status_code == status and "no-store" in res.headers["cache-control"]
            body = res.json()
            if status == 200:
                assert body["items"] and "revision" not in body
                assert not body["canCreate"] and not body["canEdit"] and not body["createTypes"]
                keys = [row["name"] for row in body["items"]]
                assert "t049.key" in keys and "t049.new" not in keys
                await verify_filtering(env, traffic, keys)
                for name in ("t049.key", "T049.KEY", "t049.new"):
                    refusal = await env.browser.post(
                        path,
                        json={
                            "revision": "blocked",
                            "name": name,
                            "description": "t049",
                            "fieldType": "string",
                        },
                    )
                    expected = (
                        403
                        if case not in ("create_only", "both")
                        else 503
                        if name == "t049.new"
                        else 409
                    )
                    assert refusal.status_code == expected
                    if expected == 409:
                        assert refusal.json()["code"] == "properties.name_conflict"
                edit = await env.browser.patch(
                    path,
                    json={"revision": "blocked", "name": "t049.key", "description": "t049 edit"},
                )
                assert edit.status_code == (503 if case in ("edit_only", "both") else 403)
            else:
                assert "items" not in body and "t049.key" not in res.text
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


@pytest.mark.parametrize("case", ["missing_root", "empty_array", "duplicate"])
async def test_upstream_gate_type_collection(cp049: Window, case: str) -> None:
    from custom_properties_gate import check_collection

    async with cp049.open("append_" + case, "table") as env:
        assert "append_" + case in env.authorized and env.primary.category == "table"
        await check_collection(env.primary, case)
        evidence = await env.evidence()
        assert evidence.audited and evidence.writes == evidence.commits == 0


@pytest.mark.parametrize("action,case", [("edit", "display"), ("append", "case_race")])
async def test_upstream_gate_type_variants(cp049: Window, action: str, case: str) -> None:
    async with cp049.open(action + "_" + case, "table") as env:
        await exercise(env, action, case)
