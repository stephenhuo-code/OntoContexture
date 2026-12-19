from typing import Any
from unittest.mock import AsyncMock
from uuid import UUID

import pytest
from bff_fakes import user_context

from contexture_bff.adapters.om_client import OmScope, current_om_scope
from contexture_bff.app.members import Access, MemberReader
from contexture_core.errors import ContextureError

G = str(UUID(int=1))
A = str(UUID(int=2))
OWNER = {"type": "team", "id": G, "name": "G"}
ASSET = {
    "id": A,
    "name": "a",
    "entityType": "table",
    "fullyQualifiedName": "s.t",
    "owners": [OWNER],
    "domains": [],
    "deleted": False,
}
ACCESS: Access = {"memberUsers": "denied", "memberTeams": "visible"}


def assert_group_filter(clauses: list[dict[str, Any]]) -> None:
    # 同一条嵌套引用必须同时满足类型与 UUID，不能再附加顶层 owners.id。
    owners = [clause for clause in clauses if "owners" in str(clause)]
    assert owners == [
        {
            "nested": {
                "path": "owners",
                "query": {
                    "bool": {
                        "filter": [
                            {"term": {"owners.type": "team"}},
                            {"terms": {"owners.id": [G]}},
                        ]
                    }
                },
            }
        }
    ]
    assert clauses.count({"term": {"deleted": False}}) == 1


def response(*assets: dict[str, Any]) -> dict[str, Any]:
    return {
        "timed_out": False,
        "_shards": {"total": 2, "successful": 2, "failed": 0},
        "hits": {
            "total": {"value": len(assets), "relation": "eq"},
            "hits": [{"sort": [a["id"], a["name"]], "_source": a} for a in assets],
        },
    }


class Search:
    def __init__(self, *pages: dict[str, Any]):
        self.pages = list(pages)
        self.queries: list[dict[str, Any]] = []

    async def get(self, ctx: Any, path: str, params: dict[str, Any]) -> Any:
        if path == "/teams":
            return {"data": [dict(OWNER, teamType="Group")], "paging": {}}
        if path.startswith("/permissions/"):
            return {
                "resource": path.split("/")[2],
                "permissions": [{"operation": "ViewBasic", "access": "allow"}],
            }
        assert path == "/search/query"
        self.queries.append(params)
        return self.pages.pop(0)

    async def run(self, domain: str | None = None, **params: Any) -> Any:
        token = current_om_scope.set(OmScope(domain_fqn=domain))
        try:
            reader = MemberReader(self.get)
            return await reader(
                user_context(), "listMemberTeamAssets", {"teamId": G, "path": [G], **params}, ACCESS
            )
        finally:
            current_om_scope.reset(token)


async def test_zero_or_unknown() -> None:
    assert await Search(response()).run() == {"state": "ready", "items": []}
    for result in (
        {},
        dict(response(), _shards={"total": 0, "failed": 0, "successful": 0}),
        response(dict(ASSET, owners=None)),
        dict(response(), hits={"total": {"value": 0, "relation": "gte"}, "hits": []}),
    ):
        assert await Search(result).run() == {"state": "unverified"}
    for result in (
        dict(response(), timed_out=True),
        dict(response(), _shards={"total": 2, "failed": 1, "successful": 1}),
    ):
        with pytest.raises(ContextureError) as ex:
            await Search(result).run()
        assert ex.value.status_code in (502, 504)


@pytest.mark.parametrize(
    ("kind", "domain", "visible"),
    [
        ("tableColumn", "D", False),
        ("tag", "D2", False),
        ("table", "D.child", True),
        ("table", None, False),
        ("page", None, True),
        ("table", "D", True),
    ],
)
async def test_mixed(kind: str, domain: str | None, visible: bool) -> None:
    asset = dict(ASSET, entityType=kind, domains=[{"fullyQualifiedName": domain}] if domain else [])
    assert bool((await Search(response(asset)).run("D"))["items"]) == visible
    other = dict(asset, owners=[dict(OWNER, type="user"), dict(OWNER, id=A)])
    assert (await Search(response(other)).run("D"))["items"] == []


async def test_advance_after_filtered_batches() -> None:
    first = response(dict(ASSET, owners=[dict(OWNER, type="user")]))
    second = response(dict(ASSET, id=str(UUID(int=3))))
    for r in (first, second):
        r["hits"]["total"]["value"] = 2
    search = Search(first, second)
    result = await search.run()
    assert len(result["items"]) == 1
    assert search.queries[1]["search_after"] == [A, "a"]
    assert search.queries[1]["from"] == 0
    assert (await Search(first, first).run()) == {"state": "unverified"}


async def test_deep_window() -> None:
    pages = []
    for i in range(0, 10001, 100):
        batch = response(
            *(
                dict(ASSET, id=str(UUID(int=j + 2)), owners=[] if j < 10000 else [OWNER])
                for j in range(i, min(i + 100, 10001))
            )
        )
        batch["hits"]["total"]["value"] = 10001
        pages.append(batch)
    assert len((await Search(*pages).run())["items"]) == 1


async def test_summary_rechecks_owner() -> None:
    summary = AsyncMock(
        return_value={
            "ref": {"id": A, "entityType": "table", "fqn": "s.t"},
            "name": "a",
            "governance": {"owners": [OWNER, dict(OWNER, type="user")], "domains": []},
        }
    )
    search = Search(response(ASSET), response(ASSET))
    read = MemberReader(search.get, summary=summary)
    params = {"teamId": G, "path": [G], "assetId": A}
    data = await read(user_context(), "getMemberTeamAsset", params, ACCESS)
    assert "users" not in data and data["teams"]["value"] == [OWNER]
    summary.return_value["governance"]["owners"] = []
    with pytest.raises(ContextureError):
        await read(user_context(), "getMemberTeamAsset", params, ACCESS)


async def test_uncertain_permissions_are_not_confirmed_empty() -> None:
    search = Search(response(ASSET))
    old = search.get

    async def get(ctx: Any, path: str, params: dict[str, Any]) -> Any:
        if path.startswith("/permissions/table/"):
            return {"resource": "table", "permissions": []}
        return await old(ctx, path, params)

    reader = MemberReader(get)
    result = await reader(
        user_context(), "listMemberTeamAssets", {"teamId": G, "path": [G]}, ACCESS
    )
    assert result == {"state": "unverified"}


async def test_invalid_shard_evidence() -> None:
    for shards in (
        {"total": 1, "successful": True, "failed": False},
        {"total": 2, "successful": 2, "failed": 0, "skipped": 3},
    ):
        assert await Search(dict(response(), _shards=shards)).run() == {"state": "unverified"}


async def test_summary_rejects_asset_moved_out_of_current_domain() -> None:
    summary = AsyncMock(
        return_value={
            "ref": {"entityType": "table", "id": A, "fqn": "s.t"},
            "governance": {
                "owners": [OWNER],
                "domains": [{"type": "domain", "id": G, "name": "D2", "fullyQualifiedName": "D2"}],
            },
        }
    )
    search = Search(response(dict(ASSET, domains=[{"fullyQualifiedName": "D"}])))
    read = MemberReader(search.get, summary=summary)
    token = current_om_scope.set(OmScope(domain_fqn="D"))
    try:
        with pytest.raises(ContextureError):
            await read(
                user_context(),
                "getMemberTeamAsset",
                {"teamId": G, "path": [G], "assetId": A},
                ACCESS,
            )
    finally:
        current_om_scope.reset(token)


@pytest.mark.parametrize("excluded", ["bot", "deleted", "denied", "renamed"])
async def test_stale_owner_ref_not_a_user_directory(excluded: str) -> None:
    user = {"type": "user", "name": "old-name", "id": str(UUID(int=12345))}
    summary = AsyncMock(
        return_value={
            "ref": {"id": A, "entityType": "table", "fqn": "s.t"},
            "governance": {"owners": [OWNER, user], "domains": []},
        }
    )
    search = Search(response(ASSET))

    async def get(ctx: Any, path: str, params: dict[str, Any]) -> Any:
        if path == "/users/" + user["id"]:
            if excluded == "denied":
                raise ContextureError("auth.om_forbidden", "denied", status_code=403)
            return dict(user, name="fresh", deleted=excluded == "deleted", isBot=excluded == "bot")
        return await search.get(ctx, path, params)

    result = await MemberReader(get, summary=summary)(
        user_context(),
        "getMemberTeamAsset",
        {"teamId": G, "path": [G], "assetId": A},
        {**ACCESS, "memberUsers": "visible"},
    )
    assert "old-name" not in str(result)
    assert result["users"] == {
        "state": "ready",
        "value": [dict(user, name="fresh")] if excluded == "renamed" else [],
    }


async def test_sort_and_identity_evidence() -> None:
    lost = response(ASSET)
    del lost["hits"]["hits"][0]["sort"]
    assert await Search(lost).run() == {"state": "unverified"}
    assert await Search(response(ASSET, dict(ASSET, entityType="topic"))).run() == {
        "state": "unverified"
    }
    swapped = AsyncMock(
        return_value={
            "ref": {"id": G, "entityType": "table", "fqn": "s.t"},
            "governance": {"owners": [OWNER], "domains": []},
        }
    )
    with pytest.raises(ContextureError) as exc:
        await MemberReader(Search(response(ASSET)).get, summary=swapped)(
            user_context(), "getMemberTeamAsset", {"teamId": G, "path": [G], "assetId": A}, ACCESS
        )
    assert exc.value.status_code == 404


@pytest.mark.parametrize("fault", ["partial", "unstable", "wrong_sort", "good"])
async def test_data_asset_replays_group_pages_before_claiming_end(fault: str) -> None:
    import json

    first = dict(ASSET, domains=[{"fullyQualifiedName": "D.child"}])
    second = dict(ASSET, id=str(UUID(int=3)), entityType="page", fullyQualifiedName="page")
    pages = [response(first), response(second)]
    for batch in pages:
        batch["hits"]["total"]["value"] = 2
    if fault == "partial":
        pages[1]["_shards"]["successful"] = 1
    if fault == "unstable":
        pages[1]["hits"]["total"]["value"] = 3
    if fault == "wrong_sort":
        pages[1]["hits"]["hits"][0]["sort"] = [A]
    search = Search(*pages)
    result = await search.run(domain="D", limit=1)
    assert [p["index"] for p in search.queries] == ["dataAsset"] * 2
    for params in search.queries:
        clauses = json.loads(params["query_filter"])["query"]["bool"]["must"]
        assert_group_filter(clauses)
        assert "domains.fullyQualifiedName" not in params["query_filter"]
        assert params["sort_field"] == "id.keyword"
    assert search.queries[1]["search_after"] == [A, "a"]
    if fault != "good":
        assert result == {"state": "unverified"}
        return
    assert result["items"][0]["id"] == A
    tail = await Search(*pages).run(domain="D", limit=1, after=result["next"])
    assert [item["id"] for item in tail["items"]] == [second["id"]]
    assert "next" not in tail
    with pytest.raises(ContextureError) as stale:
        await Search(*pages).run(domain="D.child", limit=1, after=result["next"])
    assert stale.value.status_code == 409


@pytest.mark.parametrize("kind", ["service", "", " "])
async def test_unknown_owner_type_is_not_proof_of_an_empty_group(kind: str) -> None:
    malformed = dict(ASSET, owners=[dict(OWNER, type=kind)])
    assert await Search(response(malformed)).run() == {"state": "unverified"}


@pytest.mark.parametrize(
    "invalid",
    [{"fullyQualifiedName": "D", "deleted": True}, {}, {"fullyQualifiedName": "D.child "}],
)
async def test_malformed_scope_is_not_a_positive_match(invalid: dict[str, Any]) -> None:
    item = dict(ASSET, domains=[{"fullyQualifiedName": "D"}, invalid])
    assert await Search(response(item)).run("D") == {"state": "unverified"}


@pytest.mark.parametrize(
    ("changes", "status"),
    [
        ({}, 200),
        ({"domains": None}, 502),
        ({"domains": [{}]}, 502),
        ({"fullyQualifiedName": None}, 502),
        ({"deleted": True}, 404),
        ({"owners": [dict(OWNER, deleted=True)]}, 404),
        ({"owners": [OWNER, {}]}, 502),
    ],
)
async def test_summary_checks_raw_page_before_projection(
    changes: dict[str, Any], status: int
) -> None:
    from unittest.mock import Mock

    from contexture_bff.api.members import create_runtime

    page = dict(ASSET, entityType="page")
    search = Search(response(page))

    async def get(ctx: Any, method: str, path: str, **kwargs: Any) -> Any:
        assert method == "GET"
        if path.startswith("/contextCenter/pages/name/"):
            return {k: v for k, v in {**page, **changes}.items() if v is not None}
        return await search.get(ctx, path, kwargs.get("params", {}))

    runtime = create_runtime(Mock(request=get), mixed_verified=True)
    token = current_om_scope.set(OmScope(domain_fqn="D"))
    try:
        req = runtime.read(
            user_context(), "getMemberTeamAsset", {"teamId": G, "path": [G], "assetId": A}, ACCESS
        )
        if status == 200:
            result = await req
            assert isinstance(result, dict) and result["asset"]["id"] == A
        else:
            with pytest.raises(ContextureError) as exc:
                await req
            assert exc.value.status_code == status
    finally:
        current_om_scope.reset(token)


@pytest.mark.parametrize("domain", [None, "D"])
async def test_mixed_wire_scope_and_continuation(domain: str | None) -> None:
    import json
    from unittest.mock import Mock

    import httpx

    from contexture_bff.adapters.om_client import OmClient
    from contexture_bff.api.members import create_runtime
    from contexture_bff.app.member_assets import KINDS

    second = dict(ASSET, id=str(UUID(int=3)), entityType="page")
    pages = [response(dict(ASSET, domains=[{"fullyQualifiedName": "D.child"}])), response(second)]
    for batch in pages:
        batch["hits"]["total"]["value"] = 2
    search = Search(*pages)

    async def reply(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET" and request.headers["authorization"] == "Bearer delegated"
        path = request.url.path.removeprefix("/api/v1")
        params = request.url.params
        assert "domain" not in params
        if path == "/search/query":
            assert params["index"] == "dataAsset" and params["deleted"] == "false"
            assert params["track_total_hits"] == "true" and params["from"] == "0"
            assert params["sort_field"] == "id.keyword" and params["sort_order"] == "asc"
            assert params.get_list("search_after") == ([A, "a"] if search.queries else [])
            clauses = json.loads(params["query_filter"])["query"]["bool"]["must"]
            assert_group_filter(clauses)
            assert clauses.count({"terms": {"entityType": sorted(KINDS)}}) == 1
            filters = [
                c["bool"]["should"]
                for c in clauses
                if "bool" in c and "domains.fullyQualifiedName" in str(c)
            ]
            if domain:
                assert len(filters) == 1
                assert {"term": {"domains.fullyQualifiedName": "D"}} in filters[0]
                assert {"prefix": {"domains.fullyQualifiedName": "D."}} in filters[0]
                assert any("page" in str(c) and "must_not" in str(c) for c in filters[0])
            else:
                assert not filters
        return httpx.Response(200, json=await search.get(None, path, dict(params)))

    token = current_om_scope.set(OmScope(domain_fqn=domain))
    try:
        async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as http:
            om = OmClient(
                om_url="https://om.invalid",
                exchanger=Mock(exchange=AsyncMock(return_value="delegated")),
                http=http,
            )
            args = (user_context(), "listMemberTeamAssets", {"teamId": G, "path": [G]}, ACCESS)
            with pytest.raises(ContextureError) as exc:
                await create_runtime(om).read(*args)
            assert exc.value.status_code == 503 and not search.queries
            result = await create_runtime(om, mixed_verified=True).read(*args)
            assert isinstance(result, dict) and [item["id"] for item in result["items"]] == [
                A,
                second["id"],
            ]
            assert len(search.queries) == 2
    finally:
        current_om_scope.reset(token)


def test_source_preserves_live_domains_and_rejects_invalid_ids() -> None:
    from contexture_bff.app.member_assets import Incomplete, verified_source

    domain = {"id": G, "type": "domain", "fullyQualifiedName": "D"}
    raw = dict(ASSET, domains=[domain])
    assert verified_source(raw) == raw
    for invalid in (
        [],
        dict(raw, domains=[dict(domain, id="invalid")]),
        dict(raw, domains=[dict(domain, deleted=True)]),
    ):
        with pytest.raises(Incomplete):
            verified_source(invalid)


@pytest.mark.parametrize("scope", [None, OmScope(domain_fqn="D"), OmScope(domain_fqn="")])
async def test_unscoped_needs_explicit_all_domains(scope: OmScope | None) -> None:
    from unittest.mock import Mock

    from contexture_bff.api.members import create_runtime

    search = Search(response(ASSET))

    async def get(ctx: Any, method: str, path: str, **kwargs: Any) -> Any:
        return await search.get(ctx, path, kwargs["params"])

    runtime = create_runtime(Mock(request=get), unscoped_verified=True)
    token = current_om_scope.set(scope)
    try:
        for operation in ("listMemberTeamAssets", "getMemberTeamAsset"):
            params = {"teamId": G, "path": [G]}
            if operation == "getMemberTeamAsset":
                params["assetId"] = A
            with pytest.raises(ContextureError) as exc:
                await runtime.read(user_context(), operation, params, ACCESS)
            assert exc.value.code == "members.not_configured"
        assert not search.queries
    finally:
        current_om_scope.reset(token)


@pytest.mark.parametrize(
    "case",
    [
        "good",
        "partial",
        "duplicate",
        "late_invalid",
        "missing_shards",
        "short_sort",
        "wrong_name",
        "reverse",
    ],
)
async def test_unscoped_requires_complete_batch_even_for_first_detail(case: str) -> None:
    from unittest.mock import Mock

    from contexture_bff.api.members import create_runtime

    items: list[dict[str, Any]] = [dict(ASSET, id=str(UUID(int=i))) for i in (2, 3, 4)]
    body = response(*items)
    if case == "partial":
        body["hits"]["total"]["value"] = 4
    elif case == "duplicate":
        body["hits"]["hits"][-1] = body["hits"]["hits"][1]
    elif case == "late_invalid":
        items[-1]["owners"] = None
    elif case == "short_sort":
        body["hits"]["hits"][-1]["sort"] = [items[-1]["id"]]
    elif case == "wrong_name":
        body["hits"]["hits"][-1]["sort"] = [items[-1]["id"], "different"]
    elif case == "reverse":
        body["hits"]["hits"].reverse()
    elif case == "missing_shards":
        del body["_shards"]
    search = Search(body, body, body)
    details = []

    async def get(ctx: Any, method: str, path: str, **kwargs: Any) -> Any:
        assert method == "GET"
        if "/name/" in path:
            details.append(path)
            return ASSET
        return await search.get(ctx, path, kwargs["params"])

    runtime = create_runtime(Mock(request=get), unscoped_verified=True)
    token = current_om_scope.set(OmScope())
    try:
        params: dict[str, Any] = {"teamId": G, "path": [G], "limit": 1}
        first = await runtime.read(user_context(), "listMemberTeamAssets", params, ACCESS)
        detail = runtime.read(
            user_context(), "getMemberTeamAsset", {**params, "assetId": A}, ACCESS
        )
        if case != "good":
            assert first == {"state": "unverified"}
            with pytest.raises(ContextureError) as exc:
                await detail
            assert exc.value.status_code == 502 and not details
            assert len(search.queries) == 2
            return
        summary = await detail
        assert isinstance(summary, dict) and summary["asset"]["id"] == A and "users" not in summary
        assert isinstance(first, dict) and first["items"][0]["id"] == A
        page2 = await runtime.read(
            user_context(), "listMemberTeamAssets", {**params, "after": first["next"]}, ACCESS
        )
        assert isinstance(page2, dict) and page2["items"][0]["id"] == items[1]["id"]
        assert len(search.queries) == 3 and not any("search_after" in q for q in search.queries)
    finally:
        current_om_scope.reset(token)


async def test_production_group_pages_recheck_permissions_and_domain() -> None:
    from unittest.mock import Mock

    from contexture_bff.main import Services
    from contexture_bff.settings import BffSettings

    items: list[dict[str, Any]] = [
        dict(ASSET, id=str(UUID(int=i)), name=f"n{i}", fullyQualifiedName=f"s.n{i}")
        for i in range(2, 9)
    ]
    search = Search(*(response(*items) for _ in range(4)))
    checks: list[str] = []

    async def get(ctx: Any, method: str, path: str, **kwargs: Any) -> Any:
        assert method == "GET"
        if path.startswith("/permissions/table/"):
            checks.append(path.rsplit("/", 1)[1])
            if path.endswith(str(UUID(int=3))):
                raise ContextureError("auth.om_forbidden", "denied", status_code=403)
        if "/name/" in path:
            assert path == "/tables/name/s.n8"
            return items[-1]
        return await search.get(ctx, path, kwargs["params"])

    svc = Services(
        sessions=Mock(),
        oidc=Mock(),
        object_types=Mock(),
        object_data=Mock(),
        authenticator=None,
        shell=Mock(om=Mock(request=get)),
    )
    svc.bind_settings_reads(
        BffSettings(
            tenant_id="local", keycloak_organization="offline", member_aggregate_timeout_seconds=30
        )
    )
    runtime = svc.members
    assert runtime and runtime.timeout == 30
    params: dict[str, Any] = {"teamId": G, "path": [G], "limit": 2}
    token = current_om_scope.set(OmScope())
    try:
        result: list[str] = []
        for _ in range(3):
            part = await runtime.read(user_context(), "listMemberTeamAssets", params, ACCESS)
            assert isinstance(part, dict) and part["state"] == "ready"
            result.extend(x["id"] for x in part["items"])
            params["after"] = part.get("next")
        assert params["after"] is None
        assert set(checks) == {item["id"] for item in items}
        assert result == [item["id"] for i, item in enumerate(items) if i != 1]
        summary = await runtime.read(
            user_context(),
            "getMemberTeamAsset",
            {"teamId": G, "path": [G], "assetId": result[-1]},
            ACCESS,
        )
        assert isinstance(summary, dict) and summary["asset"]["id"] == result[-1]
        assert checks.count(result[-1]) >= 2
        current_om_scope.set(OmScope(domain_fqn="D"))
        with pytest.raises(ContextureError) as ex:
            await runtime.read(user_context(), "listMemberTeamAssets", params, ACCESS)
        assert ex.value.code == "members.not_configured" and len(search.queries) == 4
    finally:
        current_om_scope.reset(token)
