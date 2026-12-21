"""预约真实会话。专用身份、失权切换与审计轨迹由隔离窗口提供。"""

import pytest
from contract_helpers import check
from custom_properties_gate import ROOT, Window, measure_reads

pytestmark = pytest.mark.cluster


@pytest.mark.parametrize("target", ["glossary", "glossaryTerm"])
@pytest.mark.parametrize(
    "case,status",
    [
        ("basic", 200),
        ("empty", 200),
        ("form_only", 403),
        ("unknown", 503),
        ("anonymous", 401),
        ("revoked", 403),
    ],
)
async def test_creation(cp049: Window, target: str, case: str, status: int) -> None:
    path = ROOT + "creation/" + target
    async with cp049.open(case, target) as env:
        if case == "revoked":
            with measure_reads(env.primary.om) as calls:
                before = await env.browser.get(path)
                calls.assert_creation(target)
            assert before.status_code == 200
            assert any(i["name"] == target + ".key" for i in before.json()["items"])
            await env.transition("revoke")
        with measure_reads(env.primary.om) as calls:
            res = await env.browser.get(path)
            if case == "anonymous":
                assert not calls.reads
            else:
                calls.assert_creation(target)
        assert res.status_code == status and "no-store" in res.headers["cache-control"]
        body = res.json()
        if status == 200:
            assert set(body) == {"target", "items"} and body["target"] == target
            assert [i["name"] for i in body["items"]] == (
                [] if case == "empty" else [target + ".key"]
            )
            for row in body["items"]:
                check(row, "PropertyDefinition")
                assert row["supported"] is True
        else:
            assert "items" not in body and target + ".key" not in res.text
        evidence = await env.evidence()
        assert evidence.writes == 0 and evidence.audited
        if case in ("basic", "empty"):
            assert evidence.rights == {"type.ViewBasic"}
            assert evidence.creation_reads == 1
        if case == "form_only":
            assert evidence.rights == {"intakeForm.ViewBasic"}
