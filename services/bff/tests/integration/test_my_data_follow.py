"""V5。仅供单独核准的 G4 隔离窗口，真实 BFF 读写，不修改或直接访问底座。"""

import json
import os
from contextlib import ExitStack
from pathlib import Path
from uuid import UUID

import httpx
import pytest
from my_data_window import actor, change_once, inventory, pages, request, summary

pytestmark = pytest.mark.cluster


def test_two_delegated_cycles() -> None:
    if os.environ.get("CTX_E2E_048_G4") != "approved":
        pytest.skip("需 G4 独立写核准")
    data = inventory()
    table = str(UUID(data["isolatedTable"]))
    route = f"tables/{table}/follow"
    filters = {"type": "table", "keyword": data["uniqueTerm"]}
    timeout, interval = float(data["timeout"]), float(data["interval"])
    assert data["actors"]["A"]["om"] != data["actors"]["B"]["om"]
    path = Path(os.environ["CTX_E2E_048_DENIAL_AUDIT"])
    with path.open("rb") as audit, actor(data, "C") as denied:
        audit.seek(0, 2)
        error = request(denied, route, status=403)
        assert error["trace_id"]
        events = [json.loads(line) for line in audit]
        matched = [
            e for e in events if e["trace_id"] == error["trace_id"] and e["action"] == "authz_deny"
        ]
        assert len(matched) == 1
        event = matched[0]
        assert event["user_id"] == data["actors"]["C"]["subject"]
        assert event["tenant_id"] == data["actors"]["C"]["tenant"]
        assert table in event["resource"]["ref"] and event["decision"] == "deny"
        result = event["result_summary"]
        assert (
            result["caller"]
            and result["token_source"] == "session"
            and result["outcome"] == "denied"
        )

    def check(c: httpx.Client, target: bool) -> None:
        relation = request(c, route)
        assert relation["following"] is target and relation["indexStatus"] == "synced"
        owned = list(pages(c, filters | {"tab": "owned"}))
        assert len(owned) == 1 and owned[0][1]["asset"]["id"] == table
        info = summary(c, *owned[0])
        assert info["canChangeFollow"] is True
        assert info["item"]["follow"] == ("following" if target else "absent")
        following = list(pages(c, filters | {"tab": "following"}))
        assert [i["asset"]["id"] for _, i in following] == ([table] if target else [])

    with actor(data, "A") as a, actor(data, "B") as b, ExitStack() as cleanup:
        baseline = {c: request(c, "stats") for c in (a, b)}
        pending: set[httpx.Client] = set()

        def restore(c: httpx.Client) -> bool:
            if c not in pending:
                return False
            pending.remove(c)
            check(c, True)
            delayed = change_once(c, table, False, timeout, interval)
            check(c, False)
            assert request(c, "stats") == baseline[c]
            return delayed

        for c in (a, b):
            check(c, False)
            assert all(type(n) is int for n in baseline[c].values())
        for c, other in ((a, b), (b, a)):
            check(c, False)
            delayed = change_once(c, table, True, timeout, interval)
            pending.add(c)
            cleanup.callback(restore, c)
            check(c, True)
            check(other, c is b)
            assert request(c, "stats") == baseline[c]
            assert delayed, "未实际观测关注延迟，需重新预约"
        for c, other in ((a, b), (b, a)):
            delayed = restore(c)
            assert delayed, "未实际观测取消延迟，需重新预约"
            check(other, c is a)
