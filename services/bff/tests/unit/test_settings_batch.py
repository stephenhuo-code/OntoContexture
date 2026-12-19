"""联合应用的读取工厂使用内存 OM，不访问外部服务。"""

import json
import logging
from time import monotonic
from typing import Any, cast

import httpx
import pytest
from bff_fakes import user_context
from custom_properties_helpers import item
from fastapi import FastAPI
from om_fake import FakeOM
from shell_helpers import SESSION_ID, make_shell, session_record

from contexture_bff.adapters.om_my_data import OmReads
from contexture_bff.app.settings_access import SettingsAccessService
from contexture_bff.audit import AUDIT_LOGGER
from contexture_bff.main import Services
from contexture_core.errors import ContextureError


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


def test_member_detail_uses_verified_directory_and_current_permission() -> None:
    class MemberOM(AdminOM):
        hidden: str | None = None
        allowed = True

        def _shell(
            self, req: httpx.Request, path: str, q: dict[str, str], body: Any
        ) -> httpx.Response | None:
            if path.startswith("/permissions/persona/"):
                denied = path.rsplit("/", 1)[1] == self.hidden
                grant = {"operation": "ViewAll", "access": "deny" if denied else "allow"}
                return self._ok({"resource": "persona", "permissions": [grant]})
            if path == "/permissions/user/" + self.me["id"]:
                return self._ok(
                    {
                        "resource": "user",
                        "permissions": [
                            {"operation": "ViewAll", "access": "allow" if self.allowed else "deny"}
                        ],
                    }
                )
            if path == "/users/" + self.me["id"]:
                return self._ok(
                    {
                        **self.me,
                        "isBot": False,
                        "roles": [],
                        "inheritedRoles": [],
                        "teams": [],
                        "inheritedPersonas": [],
                    }
                )
            return super()._shell(req, path, q, body)

    om = MemberOM()
    held = om.add_persona("first", display="同名")
    other = om.add_persona("other", display="同名")
    om.assign(held)
    client, _ = make_shell(om)
    services: Services = cast(FastAPI, client.app).state.services
    services.bind_settings_reads()
    client.app_state["member_deadline"] = monotonic() + 10
    url = "/bff/v1/members/users/" + om.me["id"]
    response = client.get(url)
    assert response.status_code == 200, response.text
    direct = response.json()["personas"]["value"]["direct"]
    assert [(p["id"], p["name"], p["disambiguate"]) for p in direct] == [
        (held["id"], "first", True)
    ]
    om.hidden = other["id"]
    visible = client.get(url).json()["personas"]["value"]["direct"]
    assert [(p["id"], p["disambiguate"]) for p in visible] == [(held["id"], False)]
    assert ("GET", "/permissions/persona/" + other["id"]) in om.calls
    om.hidden = held["id"]
    revoked = client.get(url)
    assert held["id"] not in revoked.text
    assert revoked.json()["personas"]["value"]["direct"] == []
    om.allowed = False
    om.calls.clear()
    assert client.get(url).status_code == 403
    assert ("GET", "/personas") not in om.calls
    assert ("GET", "/users/" + om.me["id"]) not in om.calls


@pytest.mark.parametrize("has_definition", [False, True], ids=["no-definition", "defined"])
def test_private_reads_are_request_scoped_without_domain_injection(has_definition: bool) -> None:
    class PrivateOM(AdminOM):
        allowed = True

        def _shell(
            self, req: httpx.Request, path: str, q: dict[str, str], body: Any
        ) -> httpx.Response | None:
            if path == "/permissions/user/" + self.me["id"]:
                grant = {"operation": "ViewAll", "access": "allow" if self.allowed else "deny"}
                return self._ok({"resource": "user", "permissions": [grant]})
            if path == "/metadata/types/name/user":
                return self._ok(
                    {
                        "id": "31060cab-5a2c-474e-bab1-0b35831570c4",
                        "name": "user",
                        "customProperties": [item("office")] if has_definition else [],
                    }
                )
            if path == "/users/" + self.me["id"]:
                return self._ok({"id": self.me["id"], "extension": {"office": "sample office"}})
            return super()._shell(req, path, q, body)

    om = PrivateOM()
    client, store = make_shell(om)
    store.sessions[SESSION_ID] = session_record(domain_fqn="sample")
    services: Services = cast(FastAPI, client.app).state.services
    services.bind_settings_reads()
    path = "/bff/v1/custom-properties/me/values"
    first = client.get(path)
    assert first.status_code == 200, first.text
    permission = ("GET", "/permissions/user/" + om.me["id"])
    definitions = ("GET", "/metadata/types/name/user")
    values = ("GET", "/users/" + om.me["id"])
    assert om.calls.index(permission) < om.calls.index(definitions)
    rows = first.json()["items"]
    if has_definition:
        assert om.calls.index(definitions) < om.calls.index(values)
        assert len(rows) == 1
        assert rows[0]["definition"]["name"] == "office"
        assert rows[0]["state"] == "present"
        assert rows[0]["displayValue"] == "sample office"
    else:
        assert rows == []
        assert values not in om.calls
    assert services.custom_properties is None
    om.allowed = False
    om.calls.clear()
    assert client.get(path).status_code == 403
    assert permission in om.calls
    assert values not in om.calls
    assert definitions not in om.calls

    stats = client.get("/bff/v1/my-data/stats")
    assert stats.status_code == 200, stats.text
    assert stats.json() == {"total": None, "database": None, "table": None}
    assert not om.search_requests
    assert all("domain" not in r.url.params and r.method == "GET" for r in om.requests)


@pytest.mark.parametrize("invalid", [{"id": "invalid"}, {"deleted": True}])
async def test_my_data_rejects_invalid_admitted_user(
    monkeypatch: pytest.MonkeyPatch, invalid: dict[str, Any]
) -> None:
    om = AdminOM()
    client, _ = make_shell(om)
    services: Services = cast(FastAPI, client.app).state.services

    async def admitted(self: Any, ctx: Any) -> dict[str, Any]:
        return {**om.me, **invalid}

    monkeypatch.setattr(SettingsAccessService, "require_personal", admitted)
    services.bind_settings_reads()
    assert isinstance(services.my_data, OmReads)
    with pytest.raises(ContextureError) as exc:
        await services.my_data.require_personal(user_context())
    assert exc.value.code == "mydata.unverified" and exc.value.status_code == 503
    assert not om.requests


def test_restricted_workspace_admin_and_revocation_audit(caplog: pytest.LogCaptureFixture) -> None:
    class RestrictedOM(FakeOM):
        allowed = True
        complete = True

        def _logged_in_user(self, fields: str) -> dict[str, Any]:
            return {**super()._logged_in_user(fields), "isAdmin": False}

        def _shell(
            self, req: httpx.Request, path: str, q: dict[str, str], body: Any
        ) -> httpx.Response | None:
            if path.startswith("/permissions/"):
                grant = path == "/permissions/team" or (
                    path == "/permissions/user/" + self.me["id"] and self.allowed
                )
                return self._ok(
                    {
                        "resource": path.split("/")[2],
                        "permissions": [
                            {"operation": op, "access": "allow" if grant else "deny"}
                            for op in (("ViewAll", "ViewBasic") if self.complete else ("ViewAll",))
                        ],
                    }
                )
            return super()._shell(req, path, q, body)

    om = RestrictedOM()
    client, _ = make_shell(om, roles=("admin",))
    services: Services = cast(FastAPI, client.app).state.services
    services.bind_settings_reads()
    client.app_state["member_deadline"] = monotonic() + 10
    url = "/bff/v1/settings/access"
    initial = client.get(url).json()
    assert initial["personal"] == initial["navigation"] == "visible"
    assert initial["members"] == initial["memberTeams"] == "visible"
    assert initial["memberUsers"] == initial["properties"] == initial["personas"] == "denied"
    om.complete = False
    assert client.get(url).json()["properties"] == "unknown"
    om.complete = True
    assert client.get("/bff/v1/members/users").status_code == 403
    assert client.get("/bff/v1/personas").status_code == 403
    assert ("GET", "/users") not in om.calls
    assert ("GET", "/personas") not in om.calls

    om.allowed = False
    om.calls.clear()
    caplog.set_level(logging.INFO, logger=AUDIT_LOGGER)
    assert client.get(url).json() == {
        k: "visible" if k == "navigation" else "denied" for k in initial
    }
    for path in (
        "settings/profile",
        "settings/permissions",
        "members/teams",
        "my-data/stats",
        "custom-properties/me/values",
    ):
        response = client.get("/bff/v1/" + path)
        assert response.status_code == 403, (path, response.text)
    assert all(
        path in ("/users/loggedInUser", "/permissions/user/" + om.me["id"]) for _, path in om.calls
    ), om.calls
    bio = client.patch(
        "/bff/v1/settings/profile/bio",
        json={"originalDescription": None, "description": "不得进入审计正文"},
    )
    assert bio.status_code == 403
    assert not any(request.method != "GET" for request in om.requests)
    assert "不得进入审计正文" not in caplog.text
    events = [json.loads(r.message) for r in caplog.records if r.name == AUDIT_LOGGER]
    for target in ("user.self.description", "user.self.profile", "user.self.permissions"):
        write = target.endswith(".description")
        event = next(e for e in events if e["resource"]["ref"] == target)
        assert event["action"] == "authz_deny"
        assert event["user_id"] == user_context().user_id
        assert event["policy_refs"] == ["user.personal"]
        assert event["result_summary"] == {
            "operation": "write" if write else "read",
            "outcome": "denied",
            "token_source": "session",
            "caller": "update_bio" if write else target.split(".")[-1],
        }
    assert SESSION_ID not in caplog.text


@pytest.mark.parametrize("value", ["", "0", "-1", "60", "60.001", "nan", "inf", "true", "5s"])
def test_invalid_member_budget(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    from pydantic import ValidationError

    from contexture_bff.settings import BffSettings
    from contexture_core.config import load_settings

    monkeypatch.setenv("CTX_TENANT_ID", "local")
    monkeypatch.setenv("CTX_KEYCLOAK_ORGANIZATION", "demo-factory")
    monkeypatch.setenv("CTX_MEMBER_AGGREGATE_TIMEOUT_SECONDS", value)
    with pytest.raises(ValidationError) as exc:
        load_settings(BffSettings)
    assert exc.value.errors()[0]["loc"] == ("member_aggregate_timeout_seconds",)


@pytest.mark.parametrize("budget", [None, 1.25, 59.999])
async def test_member_budget_lifespan(
    monkeypatch: pytest.MonkeyPatch, budget: float | None
) -> None:
    from unittest.mock import AsyncMock, Mock

    from contexture_bff import main
    from contexture_bff.api import members
    from contexture_bff.settings import BffSettings
    from contexture_core.config import load_settings

    monkeypatch.setenv("CTX_TENANT_ID", "local")
    monkeypatch.setenv("CTX_KEYCLOAK_ORGANIZATION", "demo-factory")
    key = "CTX_MEMBER_AGGREGATE_TIMEOUT_SECONDS"
    monkeypatch.delenv(key, raising=False)
    if budget is not None:
        monkeypatch.setenv(key, str(budget))
    cfg = load_settings(BffSettings)
    assert cfg.member_aggregate_timeout_seconds == budget
    monkeypatch.setattr(main, "create_async_engine", Mock(return_value=AsyncMock()))
    monkeypatch.setattr(main, "_cleanup_loop", AsyncMock())
    original = members.create_runtime
    factory = Mock(wraps=original)
    monkeypatch.setattr(members, "create_runtime", factory)
    app = main.create_app(cfg)
    async with app.router.lifespan_context(app):
        services: Services = app.state.services
        assert services.shell is not None
        factory.assert_called_once_with(
            services.shell.om, timeout=budget, mixed_verified=False, unscoped_verified=True
        )
        assert services.members is not None and services.members.timeout == budget


def test_member_budget_earlier_ingress_wins() -> None:
    om = AdminOM()
    client, _ = make_shell(om)
    app = cast(FastAPI, client.app)
    services: Services = app.state.services
    cfg = app.state.settings.model_copy(update={"member_aggregate_timeout_seconds": 5.0})
    services.bind_settings_reads(cfg)
    client.app_state["member_deadline"] = monotonic() - 1
    response = client.get("/bff/v1/members/users", headers={"x-member-deadline": "999999999"})
    assert response.status_code == 504
    assert response.json()["code"] == "members.timeout"
    assert not om.requests


def test_member_budget_rejects_boolean() -> None:
    from pydantic import ValidationError

    from contexture_bff.settings import BffSettings

    with pytest.raises(ValidationError) as exc:
        BffSettings.model_validate(
            {
                "tenant_id": "local",
                "keycloak_organization": "demo",
                "member_aggregate_timeout_seconds": True,
            }
        )
    assert exc.value.errors()[0]["loc"] == ("member_aggregate_timeout_seconds",)
