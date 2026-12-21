"""T035：仅已核准的隔离 BFF，通过两个真实本人会话和独立 OM 观察者核对。"""

import asyncio
from uuid import uuid4

import pytest
from settings_lab import (
    ROOT,
    VALUES,
    Window,
    assert_change,
    assert_race,
    authorize,
    completed,
    conflict,
    edit,
    read,
    snapshot,
)

pytestmark = pytest.mark.cluster


@pytest.mark.parametrize(
    "case", ["add", "edit", "clear", "stale", "stale-clear", "race", "rollback", "extension"]
)
async def test_bio_transaction(settings045: Window, case: str) -> None:
    async with settings045.open("bio-" + case) as lab:
        await authorize(lab)
        before = await snapshot(lab)
        assert (before.bio is None) == (case == "add")
        for client in (lab.first, lab.second):
            core = (await read(client, ROOT + "/profile"))["core"]
            assert core["status"] == "ready" and core["canEditDescription"] is True
            assert core["description"] == before.bio
        a, b = uuid4().hex, uuid4().hex
        if case == "rollback":
            await lab.stage("fail-after-update-before-commit")
            failed = await edit(lab.first, before.bio, a)
            assert (
                failed.status_code == 502 and failed.json()["code"] == "settings.write_unconfirmed"
            )
            [event] = await lab.mutations()
            assert event.trace and event.stage == "rolled_back_after_update" and event.matched == 1
            assert await snapshot(lab) == before
            return
        if case == "extension":
            values = await read(lab.second, VALUES)
            name = lab.property_name
            [row] = [item for item in values["items"] if item["definition"]["name"] == name]
            assert name.startswith("t045") and row["editable"] is True and values["revision"]
            await lab.stage("pause-bio-before-patch-until-extension-commits")
            bio, changed = await asyncio.gather(
                edit(lab.first, before.bio, a),
                lab.second.patch(
                    VALUES,
                    json={"name": name, "value": b, "revision": values["revision"]},
                    follow_redirects=False,
                ),
            )
            assert changed.status_code == 200 and changed.json()["status"] == "completed"
            conflict(bio)
            after = await snapshot(lab)
            assert after.bio == before.bio and after.version > before.version
            assert (
                after.history != before.history
                and after.other == before.other
                and after.stable == before.stable
            )
            assert after.extension == {**before.extension, name: b}
            assert (await read(lab.first, ROOT + "/profile"))["core"]["description"] == before.bio
            return
        if case == "race":
            await lab.stage("barrier-after-both-prechecks")
            results = await asyncio.gather(
                edit(lab.first, before.bio, a), edit(lab.second, before.bio, b)
            )
            assert sorted(r.status_code for r in results) == [200, 409]
            win = 0 if results[0].status_code == 200 else 1
            completed(results[win])
            conflict(results[1 - win])
            assert_race(await lab.mutations(), before.version)
            expected = (a, b)[win]
        else:
            expected = "" if case == "clear" else a
            completed(await edit(lab.first, before.bio, expected))
            if case.startswith("stale"):
                latest = await snapshot(lab)
                conflict(await edit(lab.second, before.bio, "" if case == "stale-clear" else b))
                assert await snapshot(lab) == latest
                [only] = await lab.mutations()
                assert only.stage == "committed" and only.matched == 1
        after = await snapshot(lab)
        assert_change(before, after, expected)
        for client in (lab.first, lab.second):
            value = (await read(client, ROOT + "/profile"))["core"]
            assert value["status"] == "ready" and (value["description"] or "") == expected
