"""缺少 045 本人资格、公共审计或 OM 可见性证据时禁止放行。"""

import asyncio
from dataclasses import replace
from html.parser import HTMLParser
from time import perf_counter
from typing import Any, Literal, Protocol, Self
from urllib.parse import quote
from uuid import UUID

from opentelemetry import metrics, trace
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic.alias_generators import to_camel

from contexture_bff.adapters import om_my_data as om
from contexture_bff.adapters.om_assets import COLLECTIONS
from contexture_bff.adapters.om_search import ENTITY_TYPES, MAX_KEYWORD, plain
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError

meter = metrics.get_meter(__name__)
duration = meter.create_histogram("my_data.operation.duration", unit="s")
failures = meter.create_counter("my_data.operation.errors")


def observe(operation: str, outcome: str, start: float) -> None:
    """仅使用操作常量和枚举结果作为指标维度，关联信息由同一请求的审计和 span 承载。"""
    labels = {"operation": operation, "outcome": outcome}
    duration.record(perf_counter() - start, labels)
    if outcome in {"failed", "denied", "conflict", "unknown"}:
        failures.add(1, labels)
    trace.get_current_span().add_event("my_data.operation", attributes=labels)


class ClosedModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, alias_generator=to_camel)


class Stats(ClosedModel):
    total: int | None = Field(ge=0)
    table: int | None = Field(ge=0)
    database: int | None = Field(ge=0)


class Search(ClosedModel):
    tab: Literal["owned", "following"]
    page: int = Field(ge=1, le=400)
    keyword: str = Field(default="", max_length=MAX_KEYWORD)
    type: str | None = None
    prior_prefix: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")

    @field_validator("keyword", mode="before")
    @classmethod
    def normalize(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def validate_query(self) -> Self:
        if "type" in self.model_fields_set and self.type not in ENTITY_TYPES:
            raise ValueError("不支持的资产类型")
        if (self.page > 1) != (self.prior_prefix is not None) or (
            self.page == 1 and "prior_prefix" in self.model_fields_set
        ):
            raise ValueError("请从首页重新检索")
        return self


class Asset(ClosedModel):
    entity_type: str
    id: str = Field(min_length=1)
    fqn: str = Field(min_length=1)
    parent_table_id: str | None = None

    @model_validator(mode="after")
    def validate_reference(self) -> Self:
        if self.entity_type not in ENTITY_TYPES:
            raise ValueError("不支持的资产类型")
        if self.entity_type == "tableColumn":
            if self.id != self.fqn or not self.parent_table_id:
                raise ValueError("列引用不完整")
            self.parent_table_id = str(UUID(self.parent_table_id))
        else:
            if "parent_table_id" in self.model_fields_set:
                raise ValueError("非列资产不应有父表")
            self.id = str(UUID(self.id))
        return self


class Selection(ClosedModel):
    search: Search
    asset: Asset


def unconfigured() -> ContextureError:
    return ContextureError("mydata.unconfigured", "我的数据与关注尚未配置", status_code=503)


class TrustedReads(Protocol):
    """仅由服务端组合。前提为 045 本人门禁、公共审计、字段授权及 G1–G3 完整性证据。"""

    @property
    def evidence(self) -> om.Evidence: ...
    @property
    def verified(self) -> frozenset[str]: ...
    async def authorize(self, ctx: RequestContext) -> om.Scope: ...
    async def read(
        self, ctx: RequestContext, path: str, params: dict[str, Any]
    ) -> dict[str, Any]: ...


class DescriptionText(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"br", "p", "div", "li"}:
            self.parts.append("\n")


class MyData:
    def __init__(self, access: TrustedReads, ctx: RequestContext, scope: om.Scope) -> None:
        # 每次请求通过本人资格后重新构造，授权与会话快照均不跨请求复用。
        if not ctx.tenant_id or not ctx.user_id or not om.valid_uuid(scope.user):
            raise om.unavailable()
        if scope.teams is not None and not all(map(om.valid_uuid, scope.teams)):
            raise om.unavailable()
        if scope.followed_tables is not None and not all(map(om.valid_uuid, scope.followed_tables)):
            raise om.unavailable()
        self.access = access
        self.ctx = ctx
        self.scope = scope

    async def _read(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        try:
            return await self.access.read(self.ctx, path, params)
        except ContextureError as exc:
            status = exc.status_code if exc.status_code in {401, 403, 404, 409, 503, 504} else 502
            raise ContextureError("mydata.read_failed", "资产读取失败", status_code=status) from exc
        except TimeoutError as exc:
            raise ContextureError("mydata.timeout", "资产读取超时", status_code=504) from exc

    def _reconcile_tables(self) -> bool:
        return isinstance(self.access, om.OmReads) and self.access.can_reconcile(self.scope)

    async def _inventory(self) -> dict[str, dict[str, Any]]:
        raw = await self._read("/tables", {"fields": "owners,domains", "limit": om.INVENTORY_LIMIT})
        return om.owned_tables(raw, self.scope)

    async def _checked_page(self, owned: dict[str, dict[str, Any]], q: Search) -> dict[str, Any]:
        columns = om.column_keys(owned) if q.type != "table" else set()

        async def read(keyword: str) -> dict[str, Any]:
            params = om.search_params(self.scope, "owned", q.type, keyword, 1)
            if q.type != "table":
                params["size"] = om.MIXED_LIMIT
            return await self._read("/search/query", params)

        full = await read("")
        if q.keyword:
            om.reconciled_page(full, self.scope, owned, columns, q.type)
            full = await read(q.keyword)
        return om.reconciled_page(
            full,
            self.scope,
            owned,
            columns,
            q.type,
            page=q.page,
            prior=q.prior_prefix,
            filtered=bool(q.keyword),
        )

    async def _empty_following(self, q: Search) -> bool:
        if not self.scope.explicit_empty_follows or q.page != 1:
            return False
        data = await self._read(
            "/tables", {"fields": "owners,domains,followers", "limit": om.INVENTORY_LIMIT}
        )
        tables = om.checked_inventory(data, "table")
        empty = replace(self.scope, followed_tables=frozenset())
        if not all(om.direct_follow(t, empty) is False for t in tables):
            return False
        for kind in (None, "table") if q.type is None else ("table",):
            index = await self._read("/search/query", om.raw_follow_params(self.scope, kind))
            if not om.empty_index(index):
                return False
        return True

    async def _database_zero(self) -> bool:
        data = await self._read(
            "/databases", {"fields": "owners,domains", "limit": om.INVENTORY_LIMIT}
        )
        databases = om.checked_inventory(data, "database")
        if any(om.owned_by_scope(d, self.scope) for d in databases):
            return False
        index = await self._read(
            "/search/query", om.search_params(self.scope, "owned", "database", "", 1)
        )
        return om.empty_index(index)

    async def search(self, q: Search) -> dict[str, Any]:
        if q.tab == "owned" and q.type in (None, "table", om.COLUMN) and self._reconcile_tables():
            return await self._checked_page(await self._inventory(), q)
        targets = set(om.target_types(q.tab, q.type))
        issues: list[dict[str, str]] = []
        if q.tab == "following":
            for kind in sorted(om.NO_FOLLOW if q.type is None else om.NO_FOLLOW & {q.type}):
                if kind != om.COLUMN:
                    issues.append({"type": kind, "reason": "unsupported"})
            if not targets or (
                "table" in targets and self._reconcile_tables() and await self._empty_following(q)
            ):
                return {
                    "items": [],
                    "issues": issues,
                    "more": False,
                    "overflow": False,
                    "pageState": "end",
                }
            if "table" in targets:
                tables = self.scope.followed_tables
                limit = self.access.evidence.follow_filter_limit
                # 已确定空集无需 terms 条件。非空集合必须能够一次完整提交。
                if tables is None:
                    return om.interrupted("incomplete")
                if tables and (type(limit) is not int or len(tables) > limit):
                    return om.interrupted("syncing")
        evidence = self.access.evidence
        allowed = evidence.ownership if q.tab == "owned" else evidence.following
        if not om.covers_scope(
            self.scope, targets, self.access.verified & allowed, evidence, mixed=q.type is None
        ):
            raise om.unavailable()
        if not targets.issubset(evidence.stable):
            return om.interrupted("incomplete")
        params = om.search_params(self.scope, q.tab, q.type, q.keyword, q.page)
        data = await self._read("/search/query", params)
        result = om.page_result(
            data, self.scope, tab=q.tab, kind=q.type, page=q.page, prior=q.prior_prefix
        )
        for item in result["items"]:
            kind = item["asset"]["entityType"]
            if kind not in evidence.following and kind not in om.NO_FOLLOW:
                item["follow"] = "unknown"
        result["issues"] = issues
        return result

    async def _counts(self, kind: str | None) -> dict[str, Any]:
        targets = set(om.target_types("owned", kind, stats=True))
        evidence = self.access.evidence
        if not om.covers_scope(
            self.scope,
            targets,
            self.access.verified & evidence.ownership & evidence.counts,
            evidence,
            mixed=kind is None,
        ):
            return {}
        try:
            params = om.search_params(self.scope, "owned", kind, "", 1, stats=True)
            if kind:
                return await self._read("/search/query", params)
            return await self._read(
                "/search/entityTypeCounts", {k: params[k] for k in ("index", "q", "query_filter")}
            )
        except ContextureError as exc:
            if exc.status_code in (502, 503, 504):
                return {}
            raise

    async def stats(self) -> dict[str, int | None]:
        if self._reconcile_tables():
            counts: dict[str, int | None] = {"total": None, "table": None, "database": None}
            try:
                if await self._database_zero():
                    counts["database"] = 0
            except ContextureError as exc:
                if exc.status_code not in (502, 503, 504):
                    raise
            try:
                owned = await self._inventory()
            except ContextureError as exc:
                if exc.status_code not in (502, 503, 504):
                    raise
                return counts
            for key, query in (
                ("table", Search(tab="owned", type="table", page=1)),
                ("total", Search(tab="owned", page=1)),
            ):
                try:
                    await self._checked_page(owned, query)
                    counts[key] = len(owned)
                except ContextureError as exc:
                    if exc.status_code not in (502, 503, 504):
                        raise
            return counts
        body = await self._counts(None)
        initial = om.exact_stats(body, {})
        missing = [k for k in ("table", "database") if initial[k] is None]
        checks = await asyncio.gather(*(self._counts(k) for k in missing))
        return om.exact_stats(body, dict(zip(missing, checks, strict=True)))

    async def summary(self, selection: Selection) -> dict[str, Any]:
        asset = selection.asset
        dynamic = (
            asset.entity_type in ("table", om.COLUMN)
            and selection.search.type in (None, "table", om.COLUMN)
            and selection.search.tab == "owned"
            and self._reconcile_tables()
        )
        if not dynamic and asset.entity_type not in self.access.evidence.summary:
            raise om.unavailable()
        ref = asset.model_dump(by_alias=True, exclude_none=True)
        page = await self.search(selection.search)
        item = next((i for i in page["items"] if i["asset"] == ref), None)
        if item is None:
            raise om.changed()
        entity_type = asset.entity_type
        parent_id = asset.parent_table_id
        if dynamic:
            path = f"/tables/{parent_id or asset.id}"
        elif parent_id:
            path = f"/tables/{parent_id}"
        else:
            path = COLLECTIONS[entity_type] + "/name/" + quote(asset.fqn, safe="")
        fields = "owners,domains,columns" if parent_id else "owners,domains"
        data = await self._read(path, {"fields": fields})
        expected_type = "table" if parent_id else entity_type
        if data.get("entityType", expected_type) != expected_type:
            raise om.changed()
        entity = {**data, "entityType": expected_type}
        om.verify_entity(
            entity,
            self.scope,
            selection.search.type,
            parent_id or asset.id,
            None if parent_id else asset.fqn,
        )
        if selection.search.tab == "owned" and not om.owned_by_scope(entity, self.scope):
            raise om.changed()
        description_src = entity
        if parent_id:
            if not entity.get("fullyQualifiedName") or not asset.fqn.startswith(
                str(entity["fullyQualifiedName"]) + "."
            ):
                raise om.changed()
            description_src = om.column_by_fqn(entity, asset.fqn)
        refs, missing = om.public_references(entity)
        if item["follow"] == "unknown":
            missing.append("follow")
        result: dict[str, Any] = {
            "item": item,
            "owners": refs["owners"],
            "domains": refs["domains"],
            "unavailable": missing,
            "canChangeFollow": False,
        }
        if entity_type == "table" and self.actions:
            actual, owned = await self.table_state(asset.id)
            if (
                actual is None
                or item["follow"] == "unknown"
                or actual != (item["follow"] == "following")
            ):
                result["item"] = {**item, "follow": "unknown"}
                if "follow" not in missing:
                    missing.append("follow")
            else:
                result["canChangeFollow"] = owned
        if "description" not in description_src:
            missing.append("description")
        elif description_src["description"]:
            parser = DescriptionText()
            parser.feed(plain(description_src["description"]))
            parser.close()
            result["description"] = "".join(parser.parts).strip()
        return result

    @property
    def actions(self) -> om.FollowActions | None:
        capability = getattr(self.access, "follow_actions", None)
        return capability if isinstance(capability, om.FollowActions) else None

    async def table_state(self, table_id: str) -> tuple[bool | None, bool]:
        evidence = self.access.evidence
        if "table" not in self.access.verified & evidence.following:
            raise om.unavailable()
        # 缺少可验证的拥有路径时，完整本人集合是发起单表读取的必要条件。
        if ("table" not in evidence.ownership or self.scope.teams is None) and (
            self.scope.followed_tables is None or table_id not in self.scope.followed_tables
        ):
            raise ContextureError("mydata.not_found", "资产不可用", status_code=404)
        if self.actions:
            try:
                allowed = await self.actions.view_basic(self.ctx, table_id)
            except TimeoutError as exc:
                raise ContextureError(
                    "mydata.timeout", "查看权限核实超时", status_code=504
                ) from exc
            if allowed is False:
                raise ContextureError("mydata.denied", "无权查看此表", status_code=403)
            if allowed is not True:
                raise om.unavailable()
        entity = await self._read("/tables/" + table_id, {"fields": "followers,owners,domains"})
        if entity.get("entityType", "table") != "table":
            raise ContextureError("mydata.not_found", "资产不可用", status_code=404)
        entity = {**entity, "entityType": "table"}
        try:
            om.verify_entity(entity, self.scope, "table", table_id)
            actual = om.direct_follow(entity, self.scope)
            owned = "table" in evidence.ownership and om.owned_by_scope(entity, self.scope)
            if actual is not True and not owned:
                raise om.unavailable()
        except ContextureError as exc:
            raise ContextureError("mydata.not_found", "资产不可用", status_code=404) from exc
        return actual, owned

    async def before_change(self, table_id: str, target: bool) -> bool:
        actual, owned = await self.table_state(table_id)
        if actual is None:
            raise om.unavailable()
        if actual != target and not owned:
            # 当前直接关注可读，但取消后的范围尚无受信证明。
            raise ContextureError("mydata.denied", "无法核实变更后的查看范围", status_code=403)
        return actual

    async def relation(self, table_id: str) -> dict[str, Any]:
        actual, _ = await self.table_state(table_id)
        return await self.compare_index(table_id, actual)

    async def compare_index(self, table_id: str, actual: bool | None) -> dict[str, Any]:
        if actual is None:
            return {"following": None, "indexStatus": "unknown"}
        try:
            raw = await self._read("/search/query", om.follow_query(table_id))
        except ContextureError as exc:
            if exc.status_code not in (502, 503, 504):
                raise
            return {"following": actual, "indexStatus": "unknown"}
        indexed = om.index_follow(raw, table_id, self.scope)
        status = "unknown" if indexed is None else "synced" if actual == indexed else "lagging"
        return {"following": actual, "indexStatus": status}
