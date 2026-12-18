"""联合应用的读取工厂使用内存 OM，不访问外部服务。"""

from typing import Any, cast

from fastapi import FastAPI
from om_fake import FakeOM
from shell_helpers import make_shell

from contexture_bff.adapters.om_my_data import OmReads
from contexture_bff.main import Services


class AdminOM(FakeOM):
    def _logged_in_user(self, fields: str) -> dict[str, Any]:
        return {**super()._logged_in_user(fields), "isAdmin": True}


def test_batch_factories_preserve_unverified_gates() -> None:
    om = AdminOM()
    client, _ = make_shell(om, roles=("admin",))
    services: Services = cast(FastAPI, client.app).state.services
    services.bind_settings_reads()
    members = services.members
    reads = services.my_data
    assert members is not None and members.timeout is None
    assert isinstance(reads, OmReads) and not reads.verified and not reads.complete_follows
    services.bind_settings_reads()
    assert services.members is members and services.my_data is reads
    response = client.get("/bff/v1/members/users", headers={"x-member-deadline": "999999999"})
    assert response.status_code == 503
    assert not om.requests
    access = client.get("/bff/v1/settings/access").json()
    assert access["memberUsers"] == access["memberTeams"] == "visible"
    assert access["personas"] == "visible"


def test_batch_uses_complete_navigation_and_live_admission() -> None:
    om = AdminOM()
    first = om.add_persona("first", display="同名")
    second = om.add_persona("second", display="同名")
    om.assign(first, inherited=(second,))
    client, _ = make_shell(om, roles=("admin",))
    services: Services = cast(FastAPI, client.app).state.services
    services.bind_settings_reads()
    nav = client.get("/bff/v1/shell/personas").json()["personas"]
    assert {p["fixedName"] for p in nav if p["disambiguate"]} == {"first", "second"}
    assert client.get("/bff/v1/personas").status_code == 200
    client.cookies.clear()
    om.requests.clear()
    for path in ("personas", "members/users", "custom-properties/me/values", "my-data/stats"):
        assert client.get("/bff/v1/" + path).status_code == 401
    assert not om.requests
