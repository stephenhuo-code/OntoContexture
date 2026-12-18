import json
from typing import Any
from uuid import uuid4

import httpx
import pytest
from bff_fakes import user_context
from sources_helpers import FakeExchanger

from contexture_bff.adapters.om_client import OmClient
from contexture_bff.app.settings_profile import save_bio
from contexture_core.errors import ContextureError


@pytest.mark.parametrize(
    "mode", ["off", "ok", "clear", "stale", "conflict", "pending", "mismatch", "deny"]
)
async def test_single_field(mode: str) -> None:
    actor = user_context()
    uid = str(uuid4())
    user: dict[str, Any] = {"id": uid, "version": 1.1, "description": "old", "name": "user1"}
    writes = []

    def handle(r: httpx.Request) -> httpx.Response:
        if "permissions" in r.url.path:
            return httpx.Response(
                200,
                json={
                    "resource": "user",
                    "permissions": [
                        {"operation": "EditAll", "access": "deny" if mode == "deny" else "allow"},
                        {"operation": "EditDescription", "access": "deny"},
                    ],
                },
            )
        if r.method == "GET":
            return httpx.Response(200, json=user)
        assert r.headers["if-match"] == 'W/"1.1"'
        writes.append(json.loads(r.content))
        if mode == "conflict":
            return httpx.Response(412)
        if mode == "pending":
            return httpx.Response(
                202, json={}, headers={"X-OpenMetadata-Pending-Change": str(uuid4())}
            )
        if mode != "mismatch":
            user["description"] = writes[-1][0]["value"]
        return httpx.Response(200, json=user)

    om = OmClient(
        om_url="http://om",
        exchanger=FakeExchanger(),
        http=httpx.AsyncClient(transport=httpx.MockTransport(handle)),
    )
    text = "" if mode == "clear" else "  保留\n空白  "
    try:
        result = await save_bio(
            om, actor, uid, "other" if mode == "stale" else "old", text, verified=mode != "off"
        )
    except ContextureError as exc:
        assert (
            exc.status_code
            == {"deny": 403, "stale": 409, "conflict": 409, "mismatch": 502, "off": 503}[mode]
        )
    else:
        assert mode in ("ok", "clear", "pending")
        assert result["outcome"]["status"] == (
            "pending_approval" if mode == "pending" else "completed"
        )
    assert writes == (
        []
        if mode in ("stale", "off", "deny")
        else [[{"path": "/description", "op": "replace", "value": text}]]
    )
