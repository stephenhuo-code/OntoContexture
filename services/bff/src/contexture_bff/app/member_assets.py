"""仅消费公共客户端已施加领域约束的搜索结果；缺少执行证据时禁止判空。"""

import json
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

from contexture_bff.adapters.om_client import current_om_scope
from contexture_bff.adapters.om_members import Directory, Row, entity_id
from contexture_bff.adapters.om_search import ENTITY_TYPES, Criteria, query_params
from contexture_bff.app.member_paging import page
from contexture_bff.app.member_tree import missing
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError

type Summary = Callable[[RequestContext, str, str], Awaitable[Row]]
KINDS = frozenset(ENTITY_TYPES) - {"tableColumn"}


class Incomplete(Exception):
    """搜索成功状态或数据范围无法核实。"""


def batch(body: Any) -> tuple[int, list[Any]]:
    if not isinstance(body, dict):
        raise Incomplete
    shards = body.get("_shards")
    if body.get("timed_out") is True:
        raise ContextureError("members.timeout", "检索超时", status_code=504)
    if isinstance(shards, dict) and (shards.get("failed") or shards.get("failures")):
        raise ContextureError("upstream.unavailable", "索引读取失败", status_code=502)
    if (
        body.get("timed_out") is not False
        or not isinstance(shards, dict)
        or type(shards.get("total")) is not int
        or shards["total"] <= 0
        or type(shards.get("successful")) is not int
        or type(shards.get("failed")) is not int
        or type(shards.get("skipped", 0)) is not int
        or not 0 <= shards.get("skipped", 0) <= shards["total"]
        or shards.get("successful") != shards["total"]
        or shards.get("failed") != 0
        or body.get("terminated_early")
        or body.get("error")
    ):
        raise Incomplete
    hits = body.get("hits")
    if not isinstance(hits, dict) or not isinstance(hits.get("hits"), list):
        raise Incomplete
    total = hits.get("total")
    if (
        not isinstance(total, dict)
        or total.get("relation") != "eq"
        or type(total.get("value")) is not int
        or total["value"] < 0
    ):
        raise Incomplete
    return total["value"], hits["hits"]


def active_owners(values: Any) -> list[Row]:
    if not isinstance(values, list):
        raise Incomplete
    active: list[Row] = []
    for owner in values:
        if (
            not isinstance(owner, dict)
            or not isinstance(owner.get("type"), str)
            or owner["type"] not in ("user", "team")
            or type(owner.get("deleted", False)) is not bool
        ):
            raise Incomplete
        try:
            entity_id(owner)
        except ContextureError as exc:
            raise Incomplete from exc
        if not owner.get("deleted"):
            active.append(owner)
    return active


def owned(values: Any, group: str) -> bool:
    return any(ref["type"] == "team" and entity_id(ref) == group for ref in active_owners(values))


def in_scope(item: Row, domain: str | None) -> bool:
    if not domain:
        return True
    domains = item.get("domains")
    if not isinstance(domains, list):
        raise Incomplete
    if not domains:
        return item["entityType"] == "page"
    match = False
    for value in domains:
        if not isinstance(value, dict) or not isinstance(value.get("fullyQualifiedName"), str):
            raise Incomplete
        fqn = value["fullyQualifiedName"]
        if (
            not fqn
            or fqn.strip() != fqn
            or fqn.endswith(".")
            or value.get("deleted", False) is not False
        ):
            raise Incomplete
        if fqn == domain or fqn.startswith(domain + "."):
            match = True
    return match


def verified_source(raw: Any) -> Row:
    if not isinstance(raw, dict):
        raise Incomplete
    if raw.get("deleted") is True:
        raise missing()
    fqn = raw.get("fullyQualifiedName")
    domains = raw.get("domains")
    if (
        raw.get("deleted", False) is not False
        or not isinstance(fqn, str)
        or not fqn.strip()
        or not isinstance(domains, list)
    ):
        raise Incomplete
    for ref in domains:
        if (
            not isinstance(ref, dict)
            or ref.get("type") != "domain"
            or ref.get("deleted", False) is not False
        ):
            raise Incomplete
        try:
            entity_id(ref)
        except ContextureError as exc:
            raise Incomplete from exc
    return {**raw, "owners": active_owners(raw.get("owners"))}


async def candidates(directory: Directory, group: str, domain: str | None) -> AsyncIterator[Row]:
    params = query_params(Criteria(page_size=100, sort_order="asc"))
    filters = json.loads(params["query_filter"])
    # OM 将 owners 映射为 nested。类型和 UUID 必须命中同一条引用。
    owner = {
        "nested": {
            "path": "owners",
            "query": {
                "bool": {
                    "filter": [
                        {"term": {"owners.type": "team"}},
                        {"terms": {"owners.id": [group]}},
                    ]
                }
            },
        }
    }
    filters["query"]["bool"]["must"].extend([owner, {"terms": {"entityType": sorted(KINDS)}}])
    params.update(sort_field="id.keyword", query_filter=json.dumps(filters))
    expected = None
    count = 0
    previous = ""
    previous_name = ""
    while True:
        total, hits = batch(await directory.get(directory.ctx, "/search/query", dict(params)))
        if (
            (expected is not None and total != expected)
            or count + len(hits) > total
            or (not hits and count < total)
        ):
            raise Incomplete
        expected = total
        # 先验证整批原始证据，避免首页或摘要提前返回而错过尾部异常。
        checked: list[tuple[str, str, Row]] = []
        for hit in hits:
            if not isinstance(hit, dict) or not isinstance(hit.get("_source"), dict):
                raise Incomplete
            item = hit["_source"]
            try:
                key = entity_id(item)
            except ContextureError as exc:
                raise Incomplete from exc
            # OM 在 id.keyword 后追加 name.keyword。只接受与原始命中一致的完整排序键。
            name = item.get("name")
            if (
                not isinstance(name, str)
                or not name
                or hit.get("sort") != [key, name]
                or key <= previous
            ):
                raise Incomplete
            previous, previous_name = key, name
            count += 1
            kind = item.get("entityType")
            if kind == "tableColumn" or item.get("deleted") is True:
                continue
            if not isinstance(kind, str) or kind not in KINDS or item.get("deleted") is not False:
                raise Incomplete
            if not owned(item.get("owners"), group) or not in_scope(item, domain):
                continue
            checked.append((kind, key, item))
        for kind, key, item in checked:
            try:
                if not await directory.visible(kind, key):
                    continue
            except ContextureError as exc:
                if exc.code == "members.access_unknown":
                    raise Incomplete from exc
                raise
            if not item.get("fullyQualifiedName") or not item.get("name"):
                raise Incomplete
            asset: Row = {
                "id": key,
                "entityType": kind,
                "fqn": item["fullyQualifiedName"],
                "name": item["name"],
            }
            if item.get("displayName"):
                asset["displayName"] = item["displayName"]
            yield asset
        if count == expected:
            return
        params["search_after"] = [previous, previous_name]


async def asset_summary(
    directory: Directory, summary: Summary, group: str, asset: Row, users: bool
) -> Row:
    data = await summary(directory.ctx, asset["entityType"], asset["fqn"])
    reference = data.get("ref")
    if not isinstance(reference, dict) or any(
        reference.get(k) != asset[k] for k in ("id", "entityType", "fqn")
    ):
        raise missing()
    governance = data.get("governance")
    if not isinstance(governance, dict) or not owned(governance.get("owners"), group):
        raise missing()
    scope = current_om_scope.get()
    if not in_scope(
        {"entityType": asset["entityType"], "domains": governance.get("domains")},
        scope.domain_fqn if scope else None,
    ):
        raise Incomplete
    out: Row = {"asset": asset}
    for kind in ["domain", "team", "user"] if users else ["domain", "team"]:
        refs = governance.get("domains") if kind == "domain" else governance.get("owners")
        if not isinstance(refs, list):
            out[kind + "s"] = {"state": "unavailable"}
            continue
        try:
            items = await directory.refs(
                [r for r in refs if isinstance(r, dict) and r.get("type") == kind], kind
            )
            out[kind + "s"] = {"state": "ready", "value": items}
        except ContextureError as exc:
            if exc.status_code == 401:
                raise
            out[kind + "s"] = {"state": "unavailable"}
    return out


async def read_assets(
    directory: Directory, params: Row, group: str, users: bool, summary: Summary | None
) -> Row:
    ctx = directory.ctx
    current = current_om_scope.get()
    domain = current.domain_fqn if current else None
    stream = candidates(directory, group, domain)
    try:
        if "assetId" in params:
            if summary is None:
                raise ContextureError("members.not_configured", "摘要未配置", status_code=503)
            async for asset in stream:
                if asset["id"] == str(params["assetId"]):
                    return await asset_summary(directory, summary, group, asset, users)
            raise missing()
        scope = json.dumps(
            [
                ctx.tenant_id,
                ctx.user_id,
                current.persona_id if current else None,
                "group-assets",
                group,
                users,
                domain,
                [str(k) for k in params["path"]],
            ]
        )
        items, next_page = await page(
            stream, lambda a: a["id"], scope, params.get("limit", 20), params.get("after")
        )
        return {"state": "ready", "items": items, **({"next": next_page} if next_page else {})}
    except Incomplete as exc:
        if "assetId" in params:
            raise ContextureError("upstream.unavailable", "无法核实资产", status_code=502) from exc
        return {"state": "unverified"}
