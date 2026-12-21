import json
import logging
from typing import Any, cast

import pytest
from fastapi import FastAPI
from my_data_samples import (
    BASE,
    EXPECTED_GROUP_IN_A,
    EXPECTED_OWNED_IN_A,
    GROUP,
    ME,
    TABLE,
    client,
    team_fixture,
)
from om_fake import FakeOM
from shell_helpers import make_shell

from contexture_bff import audit
from contexture_bff.adapters import om_my_data as md
from contexture_bff.app import member_assets
from contexture_bff.main import Services
from contexture_core.errors import ContextureError


class Personal(FakeOM):
    def _logged_in_user(self, fields: str) -> dict[str, Any]:
        return {**self.me, "id": ME, "isAdmin": True, "teams": [], "follows": []}


def events(log: pytest.LogCaptureFixture) -> list[dict[str, Any]]:
    return [json.loads(r.message) for r in log.records if r.name == audit.AUDIT_LOGGER]


def test_joint_runtime(caplog: pytest.LogCaptureFixture) -> None:
    om = Personal()
    c, _ = make_shell(om, cookie=True)
    svc: Services = cast(FastAPI, c.app).state.services
    assert svc.shell
    svc.my_data = md.build_my_data(svc.shell.om)
    assert not svc.my_data.verified
    c.headers["Origin"] = "http://testserver"
    caplog.set_level(logging.INFO, logger=audit.AUDIT_LOGGER)
    r = c.get(BASE + "/stats")
    assert r.status_code == 200 and r.json()["total"] is None
    gate, stats = events(caplog)
    assert gate["policy_refs"] == ["user.isAdmin"]
    assert stats["result_summary"]["outcome"] == "partial"
    assert stats["tenant_id"] == "local" and stats["user_id"] == gate["user_id"]
    assert stats["trace_id"] == gate["trace_id"]
    assert stats["result_summary"]["token_source"] == "session"
    assert stats["policy_refs"] == ["user.personal"]
    assert (
        c.post(
            BASE + "/search",
            json={"tab": "following", "type": "tag", "keyword": "secret-query", "page": 1},
        ).status_code
        == 200
    )
    assert events(caplog)[-1]["result_summary"]["operation"] == "read"
    assert "following.tag" in events(caplog)[-1]["resource"]["ref"]
    assert c.post(BASE + "/search", json={"tab": "owned", "page": 1}).status_code == 503
    assert events(caplog)[-1]["result_summary"]["outcome"] == "failed"
    for method in ("PUT", "DELETE"):
        assert c.request(method, BASE + f"/tables/{TABLE}/follow").status_code == 503
        event = events(caplog)[-1]
        assert event["result_summary"]["operation"] == "write"
        assert event["result_summary"]["outcome"] == "denied"
        assert TABLE in event["resource"]["ref"]
        assert event["policy_refs"] == ["mydata.G4"]
    om.fail_user_read = True
    assert c.get(BASE + "/stats").status_code == 503
    assert "secret-query" not in caplog.text


@pytest.mark.parametrize(("cookie", "status"), [(True, 403), (False, 401)])
def test_no_bearer_or_raw_audit(
    cookie: bool, status: int, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger=audit.AUDIT_LOGGER)
    r = client(cookie=cookie).get(
        BASE + "/stats",
        headers={"Authorization": "Bearer secret-bearer", "X-My-Data-Recheck": "secret-proof"},
    )
    assert r.status_code == status
    event = events(caplog)[-1]
    assert event["result_summary"]["outcome"] == "denied"
    assert "secret-bearer" not in caplog.text and "secret-proof" not in caplog.text


def test_same_visible_group_and_personal_union() -> None:
    scope = md.Scope(user=ME, teams=(GROUP,), followed_tables=None, domain="a")
    rows = team_fixture()
    assert rows["noDomainPage"]["_source"]["domains"] == []
    gone = rows["group"]["_source"] | {"owners": [{"type": "team", "id": GROUP, "deleted": True}]}
    assert not member_assets.owned(gone["owners"], GROUP)
    assert not md.owned_by_scope(gone, scope)
    visible = {
        k: v["_source"] for k, v in rows.items() if k != "forbidden" and not v["_source"]["deleted"]
    }
    group = tuple(
        k
        for k, v in visible.items()
        if member_assets.owned(v["owners"], GROUP) and member_assets.in_scope(v, "a")
    )
    assert group == EXPECTED_GROUP_IN_A
    assert (
        tuple(
            k
            for k, v in visible.items()
            if md.owned_by_scope(v, scope) and md.in_domain(v, scope, None)
        )
        == EXPECTED_OWNED_IN_A
    )


@pytest.mark.parametrize(
    ("kind", "stats"), [("tag", False), (None, False), (None, True), ("table", True)]
)
def test_shared_domain_rule_preserves_relationships(kind: str | None, stats: bool) -> None:
    from contexture_bff.adapters.om_client import apply_domain_rule

    scope = md.Scope(ME, (GROUP,), None, "a")
    params = md.search_params(scope, "owned", kind, "", 1, stats=stats)
    original = json.loads(params["query_filter"])["query"]["bool"]["filter"]
    actual, _ = apply_domain_rule("GET", "/search/query", params, None, "a", "auto")
    assert actual
    query = json.loads(actual["query_filter"])["query"]["bool"]
    assert query["filter"] == original
    if kind == "tag":
        assert "must" not in query
        return
    choices = query["must"][-1]["bool"]["should"]
    assert {"prefix": {"domains.fullyQualifiedName": "a."}} in choices
    assert any("must_not" in value.get("bool", {}) for value in choices) == (kind is None)


def test_metrics_bound_to_operations_not_subjects(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    from unittest.mock import Mock

    from contexture_bff.app import my_data

    latency, errors = Mock(), Mock()
    monkeypatch.setattr(my_data, "duration", latency)
    monkeypatch.setattr(my_data, "failures", errors)
    caplog.set_level(logging.INFO, logger=audit.AUDIT_LOGGER)
    c, _ = make_shell(Personal(), cookie=True)
    svc: Services = cast(FastAPI, c.app).state.services
    assert svc.shell
    svc.my_data = md.build_my_data(svc.shell.om)
    c.headers["Origin"] = "http://testserver"
    assert (
        c.post(
            BASE + "/search", json={"keyword": "secret-query", "tab": "owned", "page": 1}
        ).status_code
        == 503
    )
    assert c.get(BASE + "/stats").status_code == 200
    assert c.get(BASE + f"/tables/{TABLE}/follow").status_code == 503
    assert c.delete(BASE + f"/tables/{TABLE}/follow").status_code == 503
    calls = latency.record.call_args_list
    assert {call.args[1]["operation"] for call in calls} == {
        "authorize",
        "searchMyData",
        "getMyDataStats",
        "getMyDataFollow",
        "unfollowMyDataTable",
    }
    assert all(
        call.args[0] >= 0 and set(call.args[1]) == {"operation", "outcome"} for call in calls
    )
    assert errors.add.call_count == 3
    assert all(event["trace_id"] for event in events(caplog))
    for secret in ("secret-query", ME):
        assert secret not in caplog.text + str(calls) + str(errors.mock_calls)


def test_web_admin_requires_live_om_self_permission(caplog: pytest.LogCaptureFixture) -> None:
    import httpx

    class Member(Personal):
        access = "allow"
        checks = 0

        def _logged_in_user(self, fields: str) -> dict[str, Any]:
            return {**super()._logged_in_user(fields), "isAdmin": False}

        def _shell(
            self, req: httpx.Request, path: str, q: dict[str, str], body: Any
        ) -> httpx.Response | None:
            if path == "/permissions/user/" + ME:
                assert req.method == "GET"
                self.checks += 1
                return self._ok(
                    {
                        "resource": "user",
                        "permissions": [{"operation": "ViewAll", "access": self.access}],
                    }
                )
            return super()._shell(req, path, q, body)

    om = Member()
    c, _ = make_shell(om, cookie=True, roles=("admin",))
    svc: Services = cast(FastAPI, c.app).state.services
    assert svc.shell
    svc.my_data = md.build_my_data(svc.shell.om)
    caplog.set_level(logging.INFO, logger=audit.AUDIT_LOGGER)
    for permission, status, outcome in [
        ("allow", 200, "partial"),
        ("deny", 403, "denied"),
        ("unknown", 503, "failed"),
    ]:
        om.access = permission
        result = c.get(BASE + "/stats")
        assert result.status_code == status
        gate, final = events(caplog)[-2:]
        assert gate["policy_refs"] == ["user.ViewAll"]
        assert final["result_summary"]["outcome"] == outcome
    assert om.checks == 3


@pytest.mark.parametrize("missing", [True, False], ids=["omitted", "null"])
def test_missing_page_domains_cannot_prove_unassigned(missing: bool) -> None:
    scope = md.Scope(user=ME, teams=(GROUP,), followed_tables=None, domain="a")
    page = team_fixture()["noDomainPage"]["_source"]
    if missing:
        page.pop("domains")
    else:
        page["domains"] = None
    assert member_assets.owned(page["owners"], GROUP)
    assert md.owned_by_scope(page, scope)
    with pytest.raises(member_assets.Incomplete):
        member_assets.in_scope(page, "a")
    with pytest.raises(ContextureError) as exc:
        md.verify_entity(page, scope, "page", page["id"])
    assert exc.value.code == "mydata.unverified"
    assert not md.in_domain(page, scope, None)


@pytest.mark.parametrize("change", ["logout", "domain", "persona", "user", "refresh"])
def test_scope_changed_before_response(change: str, caplog: pytest.LogCaptureFixture) -> None:
    from dataclasses import replace

    from shell_helpers import SESSION_ID

    class Changed(Personal):
        def _logged_in_user(self, fields: str) -> dict[str, Any]:
            if fields == "teams,follows":
                old = sessions.sessions.pop(SESSION_ID)
                if change != "logout":
                    sessions.sessions[SESSION_ID] = {
                        "domain": replace(old, domain_fqn="next"),
                        "persona": replace(old, persona_id=GROUP),
                        "user": replace(old, user_id="other"),
                        "refresh": replace(old, access_token="replacement"),
                    }[change]
            return super()._logged_in_user(fields)

    c, sessions = make_shell(Changed())
    svc: Services = cast(FastAPI, c.app).state.services
    svc.bind_settings_reads()
    caplog.set_level(logging.INFO, logger=audit.AUDIT_LOGGER)
    result = c.get(BASE + "/stats")
    assert result.status_code == (401 if change == "logout" else 403)
    assert "total" not in result.json()
    assert events(caplog)[-1]["result_summary"]["outcome"] == "denied"
    assert "replacement" not in caplog.text


@pytest.mark.parametrize("invalid", ["user", "team", "persona", "timeout"])
def test_invalid_grant_never_starts_search(invalid: str) -> None:
    from my_data_samples import TrustedRead

    from contexture_bff.adapters.om_client import OmScope, current_om_scope
    from contexture_core.auth import RequestContext

    class BadGrant(TrustedRead):
        async def authorize(self, ctx: RequestContext) -> md.Scope:
            if invalid == "timeout":
                raise TimeoutError
            if invalid == "persona":
                current_om_scope.set(OmScope(persona_id=GROUP))
            return md.Scope(
                "bad" if invalid == "user" else ME,
                ("bad",) if invalid == "team" else (),
                frozenset(),
                None,
            )

    c = client()
    gate = BadGrant()
    cast(FastAPI, c.app).state.services.my_data = gate
    result = c.post(BASE + "/search", json={"tab": "owned", "page": 1})
    assert result.status_code == {"timeout": 504, "persona": 403}.get(invalid, 503)
    assert not gate.params and "items" not in result.json()


def test_denied_personal_scope_has_auditable_target(caplog: pytest.LogCaptureFixture) -> None:
    from my_data_samples import TrustedRead

    c = client()
    gate = TrustedRead()
    gate.denied = True
    cast(FastAPI, c.app).state.services.my_data = gate
    caplog.set_level(logging.INFO, logger=audit.AUDIT_LOGGER)
    for method in ["GET", "DELETE", "PUT"]:
        result = c.request(method, BASE + f"/tables/{TABLE}/follow")
        assert result.status_code == 403
        event = events(caplog)[-1]
        assert event["policy_refs"] == ["user.personal"]
        assert TABLE in event["resource"]["ref"] and event["decision"] == "deny"
    query = {"tab": "owned", "type": "table", "keyword": "secret-query", "page": 1}
    assert c.post(BASE + "/search", json=query).status_code == 403
    assert "owned.table.page.1" in events(caplog)[-1]["resource"]["ref"]
    assert "secret-query" not in caplog.text and not gate.params


@pytest.mark.parametrize("tab", ["owned", "following", "counts"])
def test_joint_explicit_indexes_keep_only_unassigned_pages(tab: str) -> None:
    from contexture_bff.adapters.om_client import apply_domain_rule
    from contexture_bff.adapters.om_search import ENTITY_TYPES

    scope = md.Scope(ME, (GROUP,), frozenset({TABLE}), "a")
    stats = tab == "counts"
    params = md.search_params(scope, "owned" if stats else tab, None, "", 1, stats=stats)
    path = "/search/query"
    kinds = set(ENTITY_TYPES)
    if stats:
        path = "/search/entityTypeCounts"
        params = {key: params[key] for key in ("index", "q", "query_filter")}
        kinds = set(member_assets.KINDS)
    if tab == "following":
        kinds -= {"tag", "tableColumn", "apiCollection", "glossaryTerm"}
    assert set(params["index"].split(",")) == {md.INDEXES[kind] for kind in kinds}
    field = "domains.fullyQualifiedName"
    original = json.loads(params["query_filter"])["query"]["bool"]["filter"]
    actual, _ = apply_domain_rule("GET", path, params, None, "a", "auto")
    assert actual
    query = json.loads(actual["query_filter"])["query"]["bool"]
    assert query["filter"] == original
    options = query["must"][-1]["bool"]["should"]
    assert {"term": {field: "a"}} in options
    assert {"prefix": {field: "a."}} in options
    assert {
        "bool": {
            "must": [{"term": {"entityType": "page"}}],
            "must_not": {"exists": {"field": field}},
        }
    } in options
    rows = team_fixture()
    for name in ("noDomainPage", "outsideTag", "noDomainTable", "sibling", "group"):
        src = rows[name]["_source"]
        assert member_assets.in_scope(src, "a") == md.in_domain(src, scope, None)
