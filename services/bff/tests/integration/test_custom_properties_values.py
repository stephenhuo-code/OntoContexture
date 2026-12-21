"""本人值读取、拒绝、交错和独立写入条件。"""

import pytest
from custom_properties_gate import ROOT, Window, exercise, measure_reads

pytestmark = pytest.mark.cluster


@pytest.mark.parametrize(
    "case,status",
    [
        ("missing_field", 200),
        ("field_deny", 403),
        ("deleted", 403),
        ("masked", 200),
        ("roles", 200),
    ],
)
async def test_personal(cp049: Window, case: str, status: int) -> None:
    async with cp049.open(case, "user") as env:
        path = ROOT + "me/values"
        with measure_reads(env.primary.om) as calls:
            res = await env.browser.get(path)
            extensions = [path for path, fields in calls.reads if fields == "extension"]
            assert extensions == ([f"/users/{env.primary.user_id}"] if status == 200 else [])
        assert res.status_code == status
        if status == 200:
            rows = {r["definition"]["name"]: r for r in res.json()["items"]}
            assert rows and not any(r["editable"] for r in rows.values())
            if case in ("roles", "masked"):
                name = "rolesCode" if case == "roles" else "password"
                if case == "masked":
                    assert (
                        rows[name]["state"] == "unrepresentable"
                        and "displayValue" not in rows[name]
                    )
                with measure_reads(env.primary.om):
                    refusal = await env.browser.patch(
                        path, json={"name": name, "revision": "blocked", "value": None}
                    )
                assert refusal.status_code == 403
        else:
            assert "items" not in res.json()
        evidence = await env.evidence()
        assert evidence.audited and evidence.writes == 0
        assert evidence.first_extension_reads == int(status == 200)


@pytest.mark.parametrize("action", ["zero", "clear", "text"])
@pytest.mark.parametrize("case", ["race", "rollback", "revoked", "bio", "last"])
async def test_upstream_gate_user(cp049: Window, action: str, case: str) -> None:
    async with cp049.open(action + "_" + case, "user") as env:
        await exercise(env, action, case)


@pytest.mark.parametrize("case", ["ordinary", "pending", "unknown"])
async def test_upstream_gate_user_clear_outcome(cp049: Window, case: str) -> None:
    async with cp049.open("clear_" + case, "user") as env:
        await exercise(env, "clear", case)
