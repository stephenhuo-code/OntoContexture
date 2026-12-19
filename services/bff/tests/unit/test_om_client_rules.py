"""042 BFF 调用 OM 的公共规则：Persona 请求头与领域过滤（om-client-rules.md 第 2、3 节）。"""

import json
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from bff_fakes import user_context
from sources_helpers import FakeExchanger

from contexture_bff.adapters.om_client import OmClient, OmScope, current_om_scope

PERSONA = "11111111-2222-3333-4444-555555555555"
D = "质量"


class Recorder:
    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []

    def __call__(self, req: httpx.Request) -> httpx.Response:
        self.requests.append(req)
        return httpx.Response(200, json={"data": []})

    @property
    def last(self) -> httpx.Request:
        return self.requests[-1]

    def params(self) -> dict[str, str]:
        return dict(self.last.url.params)

    def filter(self, name: str = "query_filter") -> dict[str, Any]:
        return json.loads(self.params()[name])


@pytest.fixture
def rec() -> Recorder:
    return Recorder()


@pytest.fixture
def client(rec: Recorder) -> OmClient:
    return OmClient(
        om_url="http://om:8585",
        exchanger=FakeExchanger(),
        http=httpx.AsyncClient(transport=httpx.MockTransport(rec)),
    )


@pytest.fixture
def scoped() -> Iterator[None]:
    token = current_om_scope.set(OmScope(persona_id=PERSONA, domain_fqn=D))
    yield
    current_om_scope.reset(token)


def domain_clause(field: str = "domains.fullyQualifiedName") -> dict[str, Any]:
    return {"bool": {"should": [{"term": {field: D}}, {"prefix": {field: f"{D}."}}]}}


def mixed_clause() -> dict[str, Any]:
    result = domain_clause()
    result["bool"]["should"].append(
        {
            "bool": {
                "must": [{"term": {"entityType": "page"}}],
                "must_not": {"exists": {"field": "domains.fullyQualifiedName"}},
            }
        }
    )
    return result


CTX = user_context()

# ---------- 第 2 节：Persona 请求头 ----------


async def test_persona_header_when_scope_has_persona(
    client: OmClient, rec: Recorder, scoped: None
) -> None:
    await client.request(CTX, "GET", "/tables/name/a.b.c.d")
    assert rec.last.headers["X-OpenMetadata-Persona"] == PERSONA


async def test_persona_header_on_writes_too(client: OmClient, rec: Recorder, scoped: None) -> None:
    await client.request(CTX, "PATCH", "/tables/x", patch=[])
    assert rec.last.headers["X-OpenMetadata-Persona"] == PERSONA


async def test_no_persona_header_without_persona(client: OmClient, rec: Recorder) -> None:
    token = current_om_scope.set(OmScope(persona_id=None, domain_fqn=D))
    try:
        await client.request(CTX, "GET", "/tables/name/a")
    finally:
        current_om_scope.reset(token)
    assert "X-OpenMetadata-Persona" not in rec.last.headers


async def test_identity_reads_skip_persona(client: OmClient, rec: Recorder, scoped: None) -> None:
    await client.request(CTX, "GET", "/users/loggedInUser", persona=False)
    assert "X-OpenMetadata-Persona" not in rec.last.headers


# ---------- 第 3 节：领域过滤 ----------


async def test_row1_explicit_none_removes_domain(
    client: OmClient, rec: Recorder, scoped: None
) -> None:
    await client.request(
        CTX, "GET", "/tables", params={"domain": "x", "limit": 1}, domain_rule="none"
    )
    assert rec.params() == {"limit": "1"}


@pytest.mark.parametrize("method", ["PUT", "PATCH", "DELETE", "POST"])
async def test_row2_writes_unchanged(
    client: OmClient, rec: Recorder, scoped: None, method: str
) -> None:
    await client.request(CTX, method, "/tables", json_body={"name": "t"})
    assert "domain" not in rec.params()
    if method in ("PUT", "POST"):
        assert json.loads(rec.last.content) == {"name": "t"}


@pytest.mark.parametrize(
    "path",
    [
        "/tables/name/svc.db.sch.t",
        "/glossaryTerms/name/g.t",
        "/tables/0f8a8a64-1f4e-4c4e-9f45-0a1b2c3d4e5f",
        "/tables/0f8a8a64-1f4e-4c4e-9f45-0a1b2c3d4e5f/versions",
        "/services/databaseServices/name/mes",
    ],
)
async def test_row3_single_entity_removes_domain(
    client: OmClient, rec: Recorder, scoped: None, path: str
) -> None:
    await client.request(CTX, "GET", path, params={"domain": "x", "fields": "owners"})
    assert rec.params() == {"fields": "owners"}


@pytest.mark.parametrize(
    ("path", "params"),
    [
        ("/tasks", {"aboutEntity": "<#E::table::a>"}),
        ("/tasks/visible", {"aboutEntityIds": "id1"}),
        ("/tasks/count", {"dataset": "a.b"}),
        ("/activity/entity/abc", {}),
    ],
)
async def test_row4_asset_tasks_and_activity(
    client: OmClient, rec: Recorder, scoped: None, path: str, params: dict[str, str]
) -> None:
    await client.request(CTX, "GET", path, params={**params, "domain": "x"})
    assert rec.params() == params


@pytest.mark.parametrize(
    "path",
    [
        "/users/loggedInUser",
        "/personas",
        "/personas/abc",
        "/docStore/name/persona.x",
        "/domains/hierarchy",
    ],
)
async def test_row5_identity_and_shell(
    client: OmClient, rec: Recorder, scoped: None, path: str
) -> None:
    await client.request(CTX, "GET", path, params={"limit": 10})
    assert rec.params() == {"limit": "10"}


@pytest.mark.parametrize(
    "index",
    [
        "tag_search_index",
        "user_search_index,team_search_index",
        ["user_search_index", "tag_search_index"],
    ],
)
async def test_row6_unscoped_indexes(
    client: OmClient, rec: Recorder, scoped: None, index: Any
) -> None:
    qf = json.dumps({"query": {"bool": {"must": [{"term": {"deleted": False}}]}}})
    await client.request(CTX, "GET", "/search/query", params={"index": index, "query_filter": qf})
    assert rec.filter() == json.loads(qf)


async def test_row7_search_query_merges_into_must(
    client: OmClient, rec: Recorder, scoped: None
) -> None:
    original = {
        "query": {
            "bool": {
                "must": [{"term": {"deleted": False}}],
                "should": [{"term": {"tier": "T1"}}],
                "must_not": [{"term": {"entityType": "tag"}}],
            }
        }
    }
    await client.request(
        CTX,
        "GET",
        "/search/query",
        params={"index": "dataAsset", "query_filter": json.dumps(original)},
    )
    got = rec.filter()["query"]["bool"]
    assert got["must"] == [{"term": {"deleted": False}}, mixed_clause()]
    assert got["should"] == [{"term": {"tier": "T1"}}]
    assert got["must_not"] == [{"term": {"entityType": "tag"}}]


async def test_row7_must_as_object_and_non_bool_query(
    client: OmClient, rec: Recorder, scoped: None
) -> None:
    qf = {"query": {"bool": {"must": {"term": {"deleted": False}}}}}
    await client.request(
        CTX, "GET", "/search/query", params={"index": "table", "query_filter": json.dumps(qf)}
    )
    assert rec.filter()["query"]["bool"]["must"] == [{"term": {"deleted": False}}, domain_clause()]
    qf2 = {"query": {"term": {"deleted": False}}}
    await client.request(
        CTX, "GET", "/search/query", params={"index": "table", "query_filter": json.dumps(qf2)}
    )
    assert rec.filter()["query"]["bool"]["must"] == [{"term": {"deleted": False}}, domain_clause()]


@pytest.mark.parametrize("raw", [None, "", "{}"])
async def test_row7_empty_filter_treated_as_empty(
    client: OmClient, rec: Recorder, scoped: None, raw: str | None
) -> None:
    params: dict[str, Any] = {"index": "table"}
    if raw is not None:
        params["query_filter"] = raw
    await client.request(CTX, "GET", "/search/query", params=params)
    assert rec.filter() == {"query": {"bool": {"must": [domain_clause()]}}}


async def test_row7_post_search_query_body(client: OmClient, rec: Recorder, scoped: None) -> None:
    body = {
        "index": "dataAsset",
        "queryFilter": json.dumps({"query": {"bool": {"must": []}}}),
        "q": "x",
    }
    await client.request(CTX, "POST", "/search/query", json_body=body)
    sent = json.loads(rec.last.content)
    assert sent["q"] == "x"
    assert json.loads(sent["queryFilter"])["query"]["bool"]["must"] == [mixed_clause()]


async def test_row7_entity_type_counts(client: OmClient, rec: Recorder, scoped: None) -> None:
    await client.request(
        CTX, "GET", "/search/entityTypeCounts", params={"index": "dataAsset", "query_filter": "{}"}
    )
    assert rec.filter()["query"]["bool"]["must"] == [mixed_clause()]


async def test_row7_aggregate_filter_in_q(client: OmClient, rec: Recorder, scoped: None) -> None:
    q = json.dumps({"query": {"bool": {"must": [{"term": {"deleted": False}}]}}})
    await client.request(
        CTX, "GET", "/search/aggregate", params={"index": "table", "field": "owners", "q": q}
    )
    assert rec.filter("q")["query"]["bool"]["must"] == [
        {"term": {"deleted": False}},
        domain_clause(),
    ]
    assert rec.params()["field"] == "owners"


async def test_row7_domain_index_uses_fqn(client: OmClient, rec: Recorder, scoped: None) -> None:
    await client.request(CTX, "GET", "/search/query", params={"index": "domain_search_index"})
    assert rec.filter()["query"]["bool"]["must"] == [domain_clause("fullyQualifiedName")]


async def test_row7_domain_query_is_term_or_dot_prefix(
    client: OmClient, rec: Recorder, scoped: None
) -> None:
    """父域与子域（质量.来料检验）匹配；同名前缀的兄弟域（质量体系）与无领域资产不匹配。"""
    await client.request(CTX, "GET", "/search/query", params={"index": "table"})
    clause = rec.filter()["query"]["bool"]["must"][0]["bool"]["should"]

    def matches(value: str | None) -> bool:
        if value is None:
            return False
        return any(
            ("term" in c and value == c["term"]["domains.fullyQualifiedName"])
            or ("prefix" in c and value.startswith(c["prefix"]["domains.fullyQualifiedName"]))
            for c in clause
        )

    assert matches("质量")
    assert matches("质量.来料检验")
    assert not matches("质量体系")
    assert not matches(None)


async def test_row8_knowledge_page_allows_no_domain(
    client: OmClient, rec: Recorder, scoped: None
) -> None:
    await client.request(
        CTX,
        "GET",
        "/search/query",
        params={"index": "knowledge_page_search_index,table_search_index"},
    )
    should = rec.filter()["query"]["bool"]["must"][0]["bool"]["should"]
    assert should[-1] == {
        "bool": {
            "must": [{"term": {"entityType": "page"}}],
            "must_not": {"exists": {"field": "domains.fullyQualifiedName"}},
        }
    }
    assert len(should) == 3


@pytest.mark.parametrize(
    "path", ["/tables", "/services/databaseServices", "/tasks/visible", "/glossaryTerms"]
)
async def test_row9_lists_get_domain_param(
    client: OmClient, rec: Recorder, scoped: None, path: str
) -> None:
    await client.request(CTX, "GET", path, params={"limit": 1})
    assert rec.params() == {"limit": "1", "domain": D}


async def test_row9_overrides_caller_domain(client: OmClient, rec: Recorder, scoped: None) -> None:
    await client.request(CTX, "GET", "/tables", params={"domain": "其他"})
    assert rec.params() == {"domain": D}


# ---------- 无作用域：与现状逐字相同 ----------


@pytest.mark.parametrize(
    ("method", "path", "params"),
    [
        ("GET", "/tables", {"limit": "1"}),
        (
            "GET",
            "/search/query",
            {"index": "table", "query_filter": '{"query": {"term": {"a": 1}}}'},
        ),
        ("GET", "/search/aggregate", {"q": "{}"}),
    ],
)
async def test_no_scope_requests_unchanged(
    client: OmClient, rec: Recorder, method: str, path: str, params: dict[str, str]
) -> None:
    await client.request(CTX, method, path, params=params)
    assert rec.params() == params
    assert "X-OpenMetadata-Persona" not in rec.last.headers


async def test_persona_only_scope_does_not_filter(client: OmClient, rec: Recorder) -> None:
    token = current_om_scope.set(OmScope(persona_id=PERSONA, domain_fqn=None))
    try:
        await client.request(CTX, "GET", "/tables", params={"limit": 1})
    finally:
        current_om_scope.reset(token)
    assert rec.params() == {"limit": "1"}
    assert rec.last.headers["X-OpenMetadata-Persona"] == PERSONA
