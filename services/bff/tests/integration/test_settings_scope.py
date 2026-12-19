"""T067：授权窗口内直接经原 BFF 请求跨区，不复用预录响应。"""

import httpx
import pytest
from settings_lab import ROOT, VALUES, Window, authorize, read

pytestmark = pytest.mark.cluster

API = "/bff/v1"


async def denied(client: httpx.AsyncClient, path: str, status: int = 403) -> None:
    response = await client.get(path, follow_redirects=False)
    assert response.status_code == status
    assert response.json()["code"]
    assert (
        not {"items", "raw", "user", "directMembers", "digest", "core", "total"}
        & response.json().keys()
    )


@pytest.mark.parametrize("role", ["web", "om", "both", "member"])
async def test_cross_section_gates(settings045: Window, role: str) -> None:
    async with settings045.open("scope-" + role) as lab:
        await authorize(lab, same_user=False)
        actor, restricted = lab.first, lab.second
        before = await read(actor, ROOT + "/access")
        assert before["personal"] == "visible"
        assert before["personas"] == ("visible" if role in ("om", "both") else "denied")
        assert before["navigation"] == ("visible" if role in ("web", "both") else "denied")
        for capability, path in (("navigation", "/shell/personas"), ("personas", "/personas")):
            if before[capability] == "visible":
                data = await read(actor, API + path)
                assert data["personas" if capability == "navigation" else "items"]
            else:
                await denied(actor, API + path)
        profile = await read(actor, ROOT + "/profile")
        assert profile["core"]["status"] == "ready"
        assert (await read(actor, ROOT + "/permissions"))["membership"]["status"] == "ready"
        assert (await read(actor, VALUES))["items"]
        assert before["memberUsers"] == "visible"
        member = API + "/members/users/" + lab.other
        assert (await read(actor, member))["user"]["id"] == lab.other
        for tab in ("owned", "following"):
            result = await actor.post(
                API + "/my-data/search", json={"tab": tab, "page": 1}, follow_redirects=False
            )
            assert result.status_code == 200 and result.json()["items"]
        restricted_access = await read(restricted, ROOT + "/access")
        assert restricted_access["personal"] == "denied"
        assert restricted_access["navigation"] == "visible"
        assert (await read(restricted, API + "/shell/personas"))["personas"]
        for path in (
            ROOT + "/profile",
            ROOT + "/permissions",
            API + "/personas",
            member,
            VALUES,
            API + "/my-data/stats",
        ):
            await denied(restricted, path)
        assert (await read(actor, ROOT + "/profile"))["core"] == profile["core"]
        await lab.stage("expire-first-session-only")
        for path in (ROOT + "/access", ROOT + "/profile", VALUES, member):
            await denied(actor, path, 401)
        assert await read(restricted, ROOT + "/access") == restricted_access


async def test_restore_after_revocation(settings045: Window) -> None:
    async with settings045.open("scope-revoke") as lab:
        await authorize(lab)
        actor = lab.first
        paths = (ROOT + "/profile", ROOT + "/permissions", VALUES, API + "/my-data/stats")
        old = [await read(actor, path) for path in paths]
        assert old[1]["digest"]["status"] == "ready" and old[1]["digest"]["grants"]
        await lab.stage("revoke-self-view-and-wait-for-propagation")
        for client in (lab.first, lab.second):
            assert (await read(client, ROOT + "/access"))["personal"] == "denied"
            for path in paths:
                await denied(client, path)
        await lab.stage("restore-self-view-with-different-role-and-wait")
        assert (await read(actor, ROOT + "/access"))["personal"] == "visible"
        new = [await read(actor, path) for path in paths]
        assert new[1]["membership"]["status"] == "ready" and new[1]["digest"]["status"] == "ready"
        assert new[1]["membership"] != old[1]["membership"] and new[1]["digest"] != old[1]["digest"]
