"""只验证 045 的装配调用，不以内存替身证明其他分区已验收。"""

import sys
from types import SimpleNamespace
from typing import Any

import pytest
from om_fake import FakeOM
from shell_helpers import make_shell


def test_bind_member_visibility(monkeypatch: pytest.MonkeyPatch) -> None:
    class AdminOM(FakeOM):
        def _logged_in_user(self, fields: str) -> dict[str, Any]:
            return {**super()._logged_in_user(fields), "isAdmin": True}

    om = AdminOM()

    def factory(read_self: Any, get: Any) -> Any:
        async def lookup(ctx: Any) -> tuple[bool, None]:
            me = await read_self(ctx)
            assert me["id"] == om.me["id"]
            return True, None

        return lookup

    monkeypatch.setitem(
        sys.modules, "contexture_bff.app.member_access", SimpleNamespace(member_visibility=factory)
    )
    client, _ = make_shell(om)
    body = client.get("/bff/v1/settings/access").json()
    assert body["memberUsers"] == body["members"] == "visible"
    assert body["memberTeams"] == "unknown"


def test_bind_authorized_directory_and_held_labels(monkeypatch: pytest.MonkeyPatch) -> None:
    om = FakeOM()
    first = om.add_persona("p1", display="同名")
    second = om.add_persona("p2", display="同名")
    om.assign(first, inherited=(second,))
    ids = {first["id"], second["id"]}

    def collisions(rows: list[dict[str, Any]]) -> set[str]:
        assert {r["id"] for r in rows} == ids
        return ids

    async def list_navigation_personas(reader: Any, ctx: Any) -> list[dict[str, Any]]:
        return [
            {
                "id": first["id"],
                "name": "同名",
                "fqn": "p1",
                "fixedName": "p1",
                "disambiguate": True,
            }
        ]

    monkeypatch.setitem(
        sys.modules,
        "contexture_bff.adapters.om_personas",
        SimpleNamespace(collisions=collisions, list_navigation_personas=list_navigation_personas),
    )
    client, _ = make_shell(om, roles=("admin",))
    menu = client.get("/bff/v1/shell/session").json()["personas"]
    assert [p["fixedName"] for p in menu if p["disambiguate"]] == ["p1", "p2"]
    directory = client.get("/bff/v1/shell/personas").json()["personas"]
    assert directory == menu[:1]
    assert not any(req.url.path.endswith("/personas") for req in om.requests)
