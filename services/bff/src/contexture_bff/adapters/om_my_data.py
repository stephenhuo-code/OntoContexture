"""048 的受限搜索与证据校验。调用方须先证明搜索权限等价和索引完整性。"""

import hashlib
import json
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from contexture_bff.adapters.om_assets import COLLECTIONS
from contexture_bff.adapters.om_client import OmClient, WriteOutcome, current_om_scope
from contexture_bff.adapters.om_search import (
    ENTITY_TYPES,
    RESULT_WINDOW,
    SORT_FIELDS,
    escape_keyword,
    governance,
)
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError

PAGE_SIZE = 25
COLUMN = "tableColumn"
NO_FOLLOW = {COLUMN, "glossaryTerm", "tag", "apiCollection"}
# OM 2.1.1 indexMapping.json，逐类核对记录见 048 research R7。
INDEXES = {
    "table": "table_search_index",
    "tableColumn": "column_search_index",
    "storedProcedure": "stored_procedure_search_index",
    "databaseSchema": "database_schema_search_index",
    "database": "database_search_index",
    "chart": "chart_search_index",
    "dashboard": "dashboard_search_index",
    "dashboardDataModel": "dashboard_data_model_search_index",
    "pipeline": "pipeline_search_index",
    "topic": "topic_search_index",
    "container": "container_search_index",
    "directory": "directory_search_index",
    "file": "file_search_index",
    "spreadsheet": "spreadsheet_search_index",
    "worksheet": "worksheet_search_index",
    "searchIndex": "search_entity_search_index",
    "mlmodel": "mlmodel_search_index",
    "dataProduct": "data_product_search_index",
    "metric": "metric_search_index",
    "glossaryTerm": "glossary_term_search_index",
    "tag": "tag_search_index",
    "apiCollection": "api_collection_search_index",
    "apiEndpoint": "api_endpoint_search_index",
    "page": "knowledge_page_search_index",
}


@dataclass(frozen=True)
class Scope:
    user: str
    teams: tuple[str, ...] | None
    followed_tables: frozenset[str] | None
    domain: str | None
    explicit_empty_follows: bool = False


def unavailable() -> ContextureError:
    return ContextureError("mydata.unverified", "暂时无法核实资产范围", status_code=503)


def _membership(raw: Any, team_types: Mapping[str, str] | None) -> tuple[str, ...] | None:
    # team_types 必须来自同次、已证明完整的团队读取，不能由浏览器提供。
    if team_types is None or not isinstance(raw, list):
        return None
    members: dict[str, bool] = {}
    for ref in raw:
        if (
            not isinstance(ref, dict)
            or type(ref.get("deleted", False)) is not bool
            or ref.get("type") != "team"
            or not valid_uuid(ref.get("id"))
        ):
            return None
        team = ref["id"]
        kind = team_types.get(team)
        if not kind:
            return None
        active = kind != "Organization" and not ref.get("deleted")
        if members.setdefault(team, active) != active:
            return None
    return tuple(sorted(team for team, active in members.items() if active))


def _table_ids(raw: Any) -> frozenset[str] | None:
    if not isinstance(raw, list):
        return None
    tables: dict[str, bool] = {}
    for ref in raw:
        if (
            not isinstance(ref, dict)
            or type(ref.get("deleted", False)) is not bool
            or not isinstance(ref.get("type"), str)
            or not ref.get("type")
            or not valid_uuid(ref.get("id"))
        ):
            return None
        if ref["type"] == "table":
            active = not ref.get("deleted")
            if tables.setdefault(ref["id"], active) != active:
                return None
    return frozenset(key for key, active in tables.items() if active)


async def read_scope(
    om: OmClient,
    ctx: RequestContext,
    *,
    user: str,
    team_types: Mapping[str, str] | None,
    complete_follows: bool,
    verify_teams: bool = False,
) -> Scope:
    """由通过 045 准入和审计的组合点逐请求调用。user 是已核实的 OM UUID。"""
    shell = current_om_scope.get()
    if shell is None:
        raise unavailable()
    record = await om.request(
        ctx,
        "GET",
        "/users/loggedInUser",
        params={"fields": "teams,follows"},
        persona=False,
        domain_rule="none",
    )
    if (
        not isinstance(record, dict)
        or not valid_uuid(user)
        or record.get("id") != user
        or record.get("deleted", False) is not False
    ):
        raise unavailable()
    if verify_teams:
        team_types = await _team_types(om, ctx, record.get("teams"))
    return Scope(
        user,
        _membership(record.get("teams"), team_types),
        _table_ids(record.get("follows")) if complete_follows else None,
        shell.domain_fqn,
        record.get("follows") == [] and "paging" not in record,
    )


def _any(clauses: list[dict[str, Any]]) -> dict[str, Any]:
    return {"bool": {"should": clauses, "minimum_should_match": 1}}


def _owner(kind: str, ids: tuple[str, ...]) -> dict[str, Any]:
    return {
        "nested": {
            "path": "owners",
            "query": {
                "bool": {
                    "filter": [{"term": {"owners.type": kind}}, {"terms": {"owners.id": list(ids)}}]
                }
            },
        }
    }


def _relationship(scope: Scope, tab: str, kinds: list[str]) -> dict[str, Any]:
    if tab == "owned":
        if scope.teams is None:
            raise unavailable()
        owners = [_owner("user", (scope.user,))]
        if scope.teams:
            owners.append(_owner("team", scope.teams))
        return _any(owners)
    clauses: list[dict[str, Any]] = []
    if "table" in kinds:
        if scope.followed_tables is None:
            raise unavailable()
        if scope.followed_tables:
            clauses.append(
                {
                    "bool": {
                        "filter": [
                            {"term": {"entityType": "table"}},
                            {"terms": {"id": sorted(scope.followed_tables)}},
                        ]
                    }
                }
            )
    other = [k for k in kinds if k != "table" and k not in NO_FOLLOW]
    if other:
        clauses.append(
            {
                "bool": {
                    "filter": [
                        {"terms": {"entityType": other}},
                        {"term": {"followers": scope.user}},
                    ]
                }
            }
        )
    return _any(clauses) if clauses else {"match_none": {}}


def _scope_filters(scope: Scope, tab: str, kinds: list[str]) -> list[dict[str, Any]]:
    filters = [
        {"term": {"deleted": False}},
        {"terms": {"entityType": kinds}},
        _relationship(scope, tab, kinds),
    ]
    if scope.domain and "page" in kinds:
        filters.append(
            _any(
                [
                    {"exists": {"field": "domains.fullyQualifiedName"}},
                    {"term": {"entityType": "page"}},
                ]
            )
        )
    return filters


def target_types(tab: str, kind: str | None, *, stats: bool = False) -> list[str]:
    if tab not in ("owned", "following") or (kind is not None and kind not in ENTITY_TYPES):
        raise unavailable()
    kinds = [kind] if kind else list(ENTITY_TYPES)
    if stats:
        if tab != "owned" or kind not in (None, "table", "database"):
            raise unavailable()
        kinds = [k for k in kinds if k != COLUMN]
    if tab == "following":
        kinds = [k for k in kinds if k not in NO_FOLLOW]
    return kinds


def covers_scope(
    scope: Scope, targets: set[str], allowed: frozenset[str], evidence: "Evidence", *, mixed: bool
) -> bool:
    return targets.issubset(allowed) and (not mixed or evidence.allows_mixed(scope))


def search_params(
    scope: Scope, tab: str, kind: str | None, keyword: str, page: int, *, stats: bool = False
) -> dict[str, Any]:
    """只构建查询约束。042 统一追加实际域，混合索引再限制无域例外。"""
    if stats and keyword:
        raise unavailable()
    kinds = target_types(tab, kind, stats=stats)
    if not kinds:
        raise unavailable()
    filters = _scope_filters(scope, tab, kinds)
    return {
        "q": escape_keyword(keyword),
        "index": ",".join(INDEXES[k] for k in kinds),
        "from": 0,
        "size": 0 if stats else min(PAGE_SIZE * page, RESULT_WINDOW),
        "sort_field": SORT_FIELDS["popularity"],
        "sort_order": "desc",
        "track_total_hits": "true",
        "deleted": "false",
        "query_filter": json.dumps({"query": {"bool": {"filter": filters}}}, ensure_ascii=False),
    }


def _count(value: Any) -> int | None:
    return value if type(value) is int and value >= 0 else None


def _healthy(body: dict[str, Any]) -> bool:
    shards = body.get("_shards")
    if (
        not isinstance(shards, dict)
        or body.get("timed_out") is not False
        or body.get("terminated_early")
        or body.get("error")
        or shards.get("failures")
    ):
        return False
    total = _count(shards.get("total"))
    skipped = _count(shards.get("skipped", 0))
    return bool(
        total
        and skipped is not None
        and skipped <= total
        and _count(shards.get("successful")) == total
        and _count(shards.get("failed")) == 0
    )


def _total(body: dict[str, Any]) -> int | None:
    hits = body.get("hits")
    raw = hits.get("total") if isinstance(hits, dict) else None
    if not _healthy(body) or not isinstance(raw, dict) or raw.get("relation") != "eq":
        return None
    return _count(raw.get("value"))


def _verified_buckets(body: dict[str, Any], total: int | None) -> dict[str, int] | None:
    """空字典表示需独立核验，None 表示分桶与总数矛盾。"""
    aggs = body.get("aggregations")
    if total is None or not isinstance(aggs, dict):
        return {}
    agg = aggs.get("sterms#entityType", aggs.get("entityType"))
    if not isinstance(agg, dict) or agg.get("doc_count_error_upper_bound"):
        return {}
    buckets = agg.get("buckets")
    if not isinstance(buckets, list):
        return {}
    verified: dict[str, int] = {}
    seen: set[str] = set()
    remaining = total
    for bucket in buckets:
        if not isinstance(bucket, dict):
            return None
        name = bucket.get("key")
        value = _count(bucket.get("doc_count"))
        if (
            not isinstance(name, str)
            or name not in ENTITY_TYPES
            or name == COLUMN
            or name in seen
            or value is None
            or value > remaining
        ):
            return None
        seen.add(name)
        remaining -= value
        if not bucket.get("doc_count_error_upper_bound"):
            verified[name] = value
    if "sum_other_doc_count" in agg and _count(agg["sum_other_doc_count"]) != remaining:
        return None
    return verified


def exact_stats(body: dict[str, Any], checks: dict[str, dict[str, Any]]) -> dict[str, int | None]:
    """禁止用缺桶补零。独立核对值只取相同范围的精确查询。"""
    total = _total(body)
    buckets = _verified_buckets(body, total)
    if buckets is None:
        total = None
        buckets = {}
    counts: dict[str, int | None] = {
        "total": total,
        "table": buckets.get("table"),
        "database": buckets.get("database"),
    }
    for name in ("table", "database"):
        if counts[name] is None:
            counts[name] = _total(checks.get(name, {}))
    if total is not None and sum(counts[k] or 0 for k in ("table", "database")) > total:
        return {"total": None, "table": None, "database": None}
    return counts


def interrupted(reason: str) -> dict[str, Any]:
    return {
        "items": [],
        "more": False,
        "overflow": None,
        "issues": [],
        "pageState": "interrupted",
        "stopReason": reason,
    }


def _uuid(value: Any) -> str:
    if not isinstance(value, str):
        raise unavailable()
    try:
        return str(UUID(value))
    except ValueError as exc:
        raise unavailable() from exc


def valid_uuid(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    try:
        return str(UUID(value)) == value
    except ValueError:
        return False


def in_domain(src: dict[str, Any], scope: Scope, kind: str | None) -> bool:
    if not scope.domain or kind == "tag":
        return True
    domains = src.get("domains")
    if not isinstance(domains, list):
        return False
    if not domains:
        return src["entityType"] == "page"
    for d in domains:
        name = d.get("fullyQualifiedName") if isinstance(d, dict) else None
        if not isinstance(name, str) or not name.strip() or name.rstrip().endswith("."):
            return False
        if name == scope.domain or name.startswith(scope.domain + "."):
            return True
    return False


def owned_by_scope(src: dict[str, Any], scope: Scope) -> bool:
    owners = src.get("owners")
    if scope.teams is None or not isinstance(owners, list):
        return False
    return any(
        isinstance(o, dict)
        and o.get("deleted", False) is False
        and (
            (o.get("type") == "user" and o.get("id") == scope.user)
            or (o.get("type") == "team" and o.get("id") in scope.teams)
        )
        for o in owners
    )


def _follow(src: dict[str, Any], scope: Scope) -> str:
    kind = src["entityType"]
    if kind in NO_FOLLOW:
        return "unsupported"
    if kind == "table":
        if scope.followed_tables is None:
            return "unknown"
        return "following" if src["id"] in scope.followed_tables else "absent"
    followers = src.get("followers")
    if not isinstance(followers, list) or not all(valid_uuid(x) for x in followers):
        return "unknown"
    return "following" if scope.user in followers else "absent"


def _project(row: Any, scope: Scope, kind: str | None) -> dict[str, Any]:
    src = row.get("_source") if isinstance(row, dict) else None
    if not isinstance(src, dict) or src.get("deleted") is not False:
        raise unavailable()
    entity = src.get("entityType")
    if entity not in ENTITY_TYPES or (kind and entity != kind) or not in_domain(src, scope, kind):
        raise unavailable()
    name, fqn = src.get("name"), src.get("fullyQualifiedName")
    if not isinstance(name, str) or not name or not isinstance(fqn, str) or not fqn:
        raise unavailable()
    asset = {"entityType": entity, "fqn": fqn}
    if entity == COLUMN:
        parent = src.get("table")
        if (
            not isinstance(parent, dict)
            or not parent.get("fullyQualifiedName")
            or not fqn.startswith(str(parent["fullyQualifiedName"]) + ".")
        ):
            raise unavailable()
        asset.update(id=fqn, parentTableId=_uuid(parent.get("id")))
    else:
        asset["id"] = _uuid(src.get("id"))
    item: dict[str, Any] = {"asset": asset, "name": name, "follow": _follow(src, scope)}
    if isinstance(src.get("displayName"), str):
        item["displayName"] = src["displayName"]
    return item


def _prefix(keys: list[str | tuple[str, str]]) -> str:
    return hashlib.sha256(
        json.dumps(keys, ensure_ascii=False, separators=(",", ":")).encode()
    ).hexdigest()


def page_result(
    body: dict[str, Any],
    scope: Scope,
    *,
    tab: str = "owned",
    kind: str | None = None,
    page: int = 1,
    prior: str | None = None,
) -> dict[str, Any]:
    """仅接收已通过 G1–G3 的查询。旧前缀摘要不参与授权。"""
    total = _total(body)
    if total is None:
        return interrupted("incomplete")
    rows = body["hits"].get("hits")
    start = (page - 1) * PAGE_SIZE
    if not isinstance(rows, list) or len(rows) != min(total, start + PAGE_SIZE):
        return interrupted("incomplete")
    if start and start >= len(rows):
        return interrupted("drift")
    keys: list[str | tuple[str, str]] = []
    seen: set[str | tuple[str, str]] = set()
    items: list[dict[str, Any]] = []
    for idx, row in enumerate(rows):
        item = _project(row, scope, kind)
        if tab == "owned" and not owned_by_scope(row["_source"], scope):
            raise unavailable()
        if tab == "following" and item["follow"] != "following":
            return interrupted("syncing")
        asset = item["asset"]
        key = (asset["parentTableId"], asset["id"]) if "parentTableId" in asset else asset["id"]
        if key in seen:
            return interrupted("duplicate")
        seen.add(key)
        keys.append(key)
        if idx >= start:
            items.append(item)
    if start and prior != _prefix(keys[:start]):
        return interrupted("drift")
    more = len(rows) < min(total, RESULT_WINDOW)
    result = {
        "items": items,
        "more": more,
        "overflow": total > RESULT_WINDOW,
        "issues": [],
        "pageState": "next" if more else "end",
    }
    if more:
        result["prefix"] = _prefix(keys)
    return result


def verify_entity(
    entity: dict[str, Any],
    scope: Scope,
    kind: str | None,
    expected_id: str,
    expected_fqn: str | None = None,
) -> None:
    if (
        entity.get("deleted") is not False
        or entity.get("id") != expected_id
        or (expected_fqn is not None and entity.get("fullyQualifiedName") != expected_fqn)
    ):
        raise changed()
    if not in_domain(entity, scope, kind):
        raise unavailable()


def changed() -> ContextureError:
    return ContextureError("mydata.changed", "资产已变更，请重新检索", status_code=409)


def column_by_fqn(entity: dict[str, Any], fqn: str) -> dict[str, Any]:
    roots = entity.get("columns")
    if not isinstance(roots, list):
        raise changed()
    pending = list(roots)
    matches: list[dict[str, Any]] = []
    while pending:
        entry = pending.pop()
        if not isinstance(entry, dict):
            raise changed()
        if entry.get("fullyQualifiedName") == fqn:
            matches.append(entry)
        children = entry.get("children")
        if isinstance(children, list):
            pending.extend(children)
        elif children is not None:
            raise changed()
    if len(matches) != 1:
        raise changed()
    return matches[0]


@dataclass(frozen=True)
class FollowActions:
    """仅由服务端装配。G4 前生产 OmReads 不提供此能力。"""

    view_basic: Callable[[RequestContext, str], Awaitable[bool | None]]
    submit: Callable[[RequestContext, str, str, str | None], Awaitable[WriteOutcome]]

    async def change(
        self, ctx: RequestContext, table_id: str, scope: Scope, target: bool
    ) -> WriteOutcome:
        # 路径和 JSON 字符串均由已核实的表与本人构造，禁止透传请求或重试。
        path = f"/tables/{table_id}/followers"
        if target:
            return await self.submit(ctx, "PUT", path, scope.user)
        return await self.submit(ctx, "DELETE", path + "/" + scope.user, None)


def direct_follow(entity: dict[str, Any], scope: Scope) -> bool | None:
    followers = entity.get("followers")
    if not isinstance(followers, list) or not all(
        isinstance(x, dict)
        and x.get("type", "user") == "user"
        and x.get("deleted", False) is False
        and valid_uuid(x.get("id"))
        for x in followers
    ):
        return None
    ids = {x["id"] for x in followers}
    if len(ids) != len(followers):
        return None
    actual = scope.user in ids
    if scope.followed_tables is None or (entity["id"] in scope.followed_tables) != actual:
        return None
    return actual


def follow_query(table_id: str) -> dict[str, Any]:
    return {
        "index": INDEXES["table"],
        "q": "*",
        "from": 0,
        "size": 1,
        "track_total_hits": "true",
        "deleted": "false",
        "query_filter": json.dumps(
            {
                "query": {
                    "bool": {"filter": [{"term": {"id": table_id}}, {"term": {"deleted": False}}]}
                }
            }
        ),
    }


def index_follow(body: dict[str, Any], table_id: str, scope: Scope) -> bool | None:
    if _total(body) != 1:
        return None
    rows = body["hits"].get("hits")
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
        return None
    src = rows[0].get("_source")
    if not isinstance(src, dict) or src.get("entityType") != "table":
        return None
    # 被替换的索引行不能说明已核实表的同步状态，不提取其他表的关系。
    if src.get("id") != table_id:
        return None
    verify_entity(src, scope, "table", table_id)
    followers = src.get("followers")
    if not isinstance(followers, list) or not all(valid_uuid(v) for v in followers):
        return None
    if len(set(followers)) != len(followers):
        return None
    return scope.user in followers


def public_references(entity: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    refs = governance(
        {
            k: [r for r in entity[k] if isinstance(r, dict) and r.get("deleted", False) is False]
            for k in ("owners", "domains")
            if isinstance(entity.get(k), list)
        }
    )
    missing: list[str] = []
    for field, allowed in (("owners", {"user", "team"}), ("domains", {"domain"})):
        public: dict[tuple[str, str], dict[str, Any]] = {}
        raw = entity.get(field)
        if not isinstance(raw, list) or len(raw) != len(refs[field]):
            missing.append(field)
        for r in refs[field]:
            if (
                not isinstance(r["type"], str)
                or r["type"] not in allowed
                or not valid_uuid(r["id"])
                or not all(isinstance(v, str) for v in r.values())
            ):
                if field not in missing:
                    missing.append(field)
                continue
            public.setdefault((r["type"], r["id"]), r)
        refs[field] = list(public.values())
    return refs, missing


async def _team_types(om: OmClient, ctx: RequestContext, refs: Any) -> dict[str, str] | None:
    if not isinstance(refs, list):
        return None
    verified: dict[str, str] = {}
    for ref in refs:
        if (
            not isinstance(ref, dict)
            or type(ref.get("deleted", False)) is not bool
            or ref.get("type") != "team"
            or not valid_uuid(ref.get("id"))
        ):
            return None
        key = str(ref["id"])
        if key in verified or ref.get("deleted"):
            continue
        try:
            team = await om.request(ctx, "GET", f"/teams/{key}")
        except ContextureError as exc:
            if exc.status_code in (401, 403):
                raise
            return None
        if (
            not isinstance(team, dict)
            or team.get("id") != key
            or team.get("deleted", False) is not False
        ):
            return None
        kind = team.get("teamType")
        if not isinstance(kind, str) or not kind:
            return None
        verified[key] = kind
    return verified


def _allowed_read(path: str) -> bool:
    if path in {"/search/query", "/search/entityTypeCounts"}:
        return True
    if path.startswith("/tables/") and valid_uuid(path.removeprefix("/tables/")):
        return True
    collection, marker, name = path.partition("/name/")
    return (
        bool(marker)
        and collection in COLLECTIONS.values()
        and name not in {"", ".", ".."}
        and "/" not in name
        and "?" not in name
        and "#" not in name
    )


@dataclass(frozen=True)
class Evidence:
    """逐项核实的服务端能力。单一检索命中不能证明其他字段或跨索引正确性。"""

    ownership: frozenset[str] = frozenset()
    following: frozenset[str] = frozenset()
    summary: frozenset[str] = frozenset()
    counts: frozenset[str] = frozenset()
    # 必须验证同分排序补键、全局唯一及窗口完整性，计数不依赖排序。
    stable: frozenset[str] = frozenset()
    mixed: bool = False
    mixed_domain: bool = False
    follow_filter_limit: int | None = None

    def allows_mixed(self, scope: Scope) -> bool:
        return self.mixed and (scope.domain is None or self.mixed_domain)


@dataclass(frozen=True)
class OmReads:
    """供公共装配使用。需注入经过公共审计的本人门禁，返回核实过的 OM UUID。

    verified 仅允许包含通过完整性及同权校验的类型。默认无已验证类型。
    不持有登录状态、用户关系或跨请求查询结果。
    """

    om: OmClient
    require_personal: Callable[[RequestContext], Awaitable[str]]
    verified: frozenset[str] = frozenset()
    complete_follows: bool = False
    evidence: Evidence = Evidence()

    reconcile_tables: bool = False

    def can_reconcile(self, scope: Scope) -> bool:
        shell = current_om_scope.get()
        return (
            self.reconcile_tables
            and scope.domain is None
            and scope.teams is not None
            and shell is not None
            and shell.domain_fqn is None
            and (shell.persona_id is None or valid_uuid(shell.persona_id))
        )

    async def authorize(self, ctx: RequestContext) -> Scope:
        user = await self.require_personal(ctx)
        return await read_scope(
            self.om,
            ctx,
            user=user,
            team_types=None,
            complete_follows=self.complete_follows,
            verify_teams=True,
        )

    async def read(self, ctx: RequestContext, path: str, params: dict[str, Any]) -> dict[str, Any]:
        if path in ("/tables", "/databases") and self.reconcile_tables:
            if params != {"fields": "owners,domains", "limit": INVENTORY_LIMIT} and not (
                path == "/tables"
                and params == {"fields": "owners,domains,followers", "limit": INVENTORY_LIMIT}
            ):
                raise unavailable()
        elif not _allowed_read(path):
            raise unavailable()
        raw = await self.om.request(ctx, "GET", path, params=params)
        if not isinstance(raw, dict):
            raise unavailable()
        return raw


def build_my_data(om: OmClient) -> OmReads:
    """共享 045 的本人资格检查。未获证实的索引和直接关系保持关闭。"""
    from contexture_bff.app.settings_access import SettingsAccessService

    personal = SettingsAccessService(om)

    async def require_user(ctx: RequestContext) -> str:
        user = await personal.require_personal(ctx)
        if not valid_uuid(user.get("id")) or user.get("deleted", False) is not False:
            raise unavailable()
        return str(user["id"])

    return OmReads(om, require_user, reconcile_tables=True)


# 只允许一次独立实体清单与一个完整结果页核对，不延伸游标。
INVENTORY_LIMIT = 100


MIXED_LIMIT = 200


def checked_inventory(inventory: dict[str, Any], kind: str) -> list[dict[str, Any]]:
    data, paging = inventory.get("data"), inventory.get("paging")
    if (
        not isinstance(data, list)
        or not data
        or not isinstance(paging, dict)
        or _count(paging.get("total")) != len(data)
        or len(data) > INVENTORY_LIMIT
        or paging.get("after") is not None
        or paging.get("before") is not None
    ):
        raise unavailable()
    seen: set[str] = set()
    for entity in data:
        if not isinstance(entity, dict):
            raise unavailable()
        key, fqn = entity.get("id"), entity.get("fullyQualifiedName")
        owners = entity.get("owners")
        if (
            not isinstance(key, str)
            or not valid_uuid(key)
            or key in seen
            or not isinstance(fqn, str)
            or not fqn.strip()
            or entity.get("entityType", kind) != kind
            or entity.get("deleted") is not False
            or not isinstance(owners, list)
            or any(
                not isinstance(o, dict)
                or not valid_uuid(o.get("id"))
                or o.get("type") not in ("user", "team")
                or type(o.get("deleted", False)) is not bool
                for o in owners
            )
        ):
            raise unavailable()
        seen.add(key)
    return data


def owned_tables(inventory: dict[str, Any], scope: Scope) -> dict[str, dict[str, Any]]:
    owned = {e["id"]: e for e in checked_inventory(inventory, "table") if owned_by_scope(e, scope)}

    if not owned:
        raise unavailable()
    return owned


def column_keys(owned: dict[str, dict[str, Any]]) -> set[tuple[str, str]]:
    keys: set[tuple[str, str]] = set()
    for key, entity in owned.items():
        columns = entity.get("columns")
        if not isinstance(columns, list):
            raise unavailable()
        for column in columns:
            if (
                not isinstance(column, dict)
                or column.get("children")
                or column.get("deleted", False) is not False
            ):
                raise unavailable()
            fqn = column.get("fullyQualifiedName")
            if (
                not isinstance(fqn, str)
                or not fqn.startswith(entity["fullyQualifiedName"] + ".")
                or (key, fqn) in keys
            ):
                raise unavailable()
            keys.add((key, fqn))
            if len(keys) > MIXED_LIMIT:
                raise unavailable()
    if not keys:
        raise unavailable()
    return keys


def reconciled_page(
    body: dict[str, Any],
    scope: Scope,
    owned: dict[str, dict[str, Any]],
    columns: set[tuple[str, str]],
    kind: str | None,
    *,
    page: int = 1,
    prior: str | None = None,
    filtered: bool = False,
) -> dict[str, Any]:
    """先核对完整集合，最后只向分页器提供原始有序前缀。"""
    total = _total(body)
    limit = PAGE_SIZE if kind == "table" else MIXED_LIMIT
    if total is None or total > limit:
        raise unavailable()
    rows = body["hits"].get("hits")
    if not isinstance(rows, list) or len(rows) != total:
        raise unavailable()
    tables: set[str] = set()
    seen: set[tuple[str, str]] = set()
    sorts: set[tuple[Any, ...]] = set()
    for row in rows:
        asset = _project(row, scope, kind)["asset"]
        src = row["_source"]
        if not owned_by_scope(src, scope):
            raise unavailable()
        if kind != "table":
            sort = row.get("sort")
            if (
                not isinstance(sort, list)
                or len(sort) != 3
                or not all(type(v) in (int, float, str) for v in sort)
                or tuple(sort) in sorts
            ):
                raise unavailable()
            sorts.add(tuple(sort))
        if asset["entityType"] == "table":
            key = asset["id"]
            if key in tables or owned.get(key, {}).get("fullyQualifiedName") != asset["fqn"]:
                raise unavailable()
            tables.add(key)
        elif asset["entityType"] == COLUMN:
            pair = (asset["parentTableId"], asset["fqn"])
            parent = src["table"]
            if (
                pair not in columns
                or pair in seen
                or parent.get("deleted") is not False
                or parent.get("type") != "table"
                or parent["fullyQualifiedName"] != owned[pair[0]]["fullyQualifiedName"]
            ):
                raise unavailable()
            seen.add(pair)
        else:
            raise unavailable()
    if not filtered and ((kind != COLUMN and tables != set(owned)) or seen != columns):
        raise unavailable()
    prefix = {**body, "hits": {**body["hits"], "hits": rows[: page * PAGE_SIZE]}}
    return page_result(prefix, scope, kind=kind, page=page, prior=prior)


def empty_index(body: dict[str, Any]) -> bool:
    return _total(body) == 0 and body["hits"].get("hits") == []


def raw_follow_params(scope: Scope, kind: str | None) -> dict[str, Any]:
    # 不能使用 F 修正后的 match_none 自证为空。直接按委托用户查询原始关系。
    kinds = target_types("following", kind)
    return {
        "index": ",".join(INDEXES[t] for t in kinds),
        "q": "*",
        "from": 0,
        "size": 1,
        "track_total_hits": "true",
        "deleted": "false",
        "query_filter": json.dumps(
            {
                "query": {
                    "bool": {
                        "filter": [
                            {"term": {"deleted": False}},
                            {"terms": {"entityType": kinds}},
                            {"term": {"followers": scope.user}},
                        ]
                    }
                }
            }
        ),
    }
