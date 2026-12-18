"""缺少 045 本人资格、公共审计或 OM 可见性证据时禁止放行。"""

import asyncio
from html.parser import HTMLParser
from typing import Any, Literal, Protocol, Self
from urllib.parse import quote
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic.alias_generators import to_camel

from contexture_bff.adapters import om_my_data as om
from contexture_bff.adapters.om_assets import COLLECTIONS, SUMMARY_FIELDS
from contexture_bff.adapters.om_search import ENTITY_TYPES, MAX_KEYWORD, governance, plain
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError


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

    async def search(self, q: Search) -> dict[str, Any]:
        targets = {q.type} if q.type else set(ENTITY_TYPES)
        issues: list[dict[str, str]] = []
        if q.tab == "following":
            for kind in sorted(targets & om.NO_FOLLOW):
                if kind != om.COLUMN:
                    issues.append({"type": kind, "reason": "unsupported"})
            targets -= om.NO_FOLLOW
            if not targets:
                return {
                    "items": [],
                    "issues": issues,
                    "more": False,
                    "overflow": False,
                    "pageState": "end",
                }
            if "table" in targets and self.scope.followed_tables is None:
                return om.interrupted("syncing")
        if not targets.issubset(self.access.verified):
            raise om.unavailable()
        params = om.search_params(self.scope, q.tab, q.type, q.keyword, q.page)
        data = await self._read("/search/query", params)
        result = om.page_result(
            data, self.scope, tab=q.tab, kind=q.type, page=q.page, prior=q.prior_prefix
        )
        result["issues"] = issues
        return result

    async def _counts(self, kind: str | None) -> dict[str, Any]:
        targets = {kind} if kind else set(ENTITY_TYPES) - {om.COLUMN}
        if not targets.issubset(self.access.verified):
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
        body = await self._counts(None)
        initial = om.exact_stats(body, {})
        missing = [k for k in ("table", "database") if initial[k] is None]
        checks = await asyncio.gather(*(self._counts(k) for k in missing))
        return om.exact_stats(body, dict(zip(missing, checks, strict=True)))

    async def summary(self, selection: Selection) -> dict[str, Any]:
        asset = selection.asset
        ref = asset.model_dump(by_alias=True, exclude_none=True)
        page = await self.search(selection.search)
        item = next((i for i in page["items"] if i["asset"] == ref), None)
        if item is None:
            raise om.changed()
        entity_type = asset.entity_type
        parent_id = asset.parent_table_id
        if parent_id:
            path = f"/tables/{parent_id}"
        else:
            path = COLLECTIONS[entity_type] + "/name/" + quote(asset.fqn, safe="")
        fields = SUMMARY_FIELDS.get("table" if parent_id else entity_type, SUMMARY_FIELDS["*"])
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
        refs = governance(
            {k: entity[k] for k in ("owners", "domains") if isinstance(entity.get(k), list)}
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
                    or not om.valid_uuid(r["id"])
                    or not all(isinstance(v, str) for v in r.values())
                ):
                    if field not in missing:
                        missing.append(field)
                    continue
                public.setdefault((r["type"], r["id"]), r)
            refs[field] = list(public.values())
        if item["follow"] == "unknown":
            missing.append("follow")
        result: dict[str, Any] = {
            "item": item,
            "owners": refs["owners"],
            "domains": refs["domains"],
            "unavailable": missing,
            "canChangeFollow": False,
        }
        if "description" not in description_src:
            missing.append("description")
        elif description_src["description"]:
            parser = DescriptionText()
            parser.feed(plain(description_src["description"]))
            parser.close()
            result["description"] = "".join(parser.parts).strip()
        return result

    async def relation(self, table_id: str) -> dict[str, Any]:
        if "table" not in self.access.verified:
            raise om.unavailable()
        entity = await self._read("/tables/" + table_id, {"fields": "followers,owners,domains"})
        entity = {**entity, "entityType": "table"}
        try:
            om.verify_entity(entity, self.scope, "table", table_id)
            actual = om.direct_follow(entity, self.scope)
            if actual is not True and not om.owned_by_scope(entity, self.scope):
                raise om.unavailable()
        except ContextureError as exc:
            raise ContextureError("mydata.not_found", "资产不可用", status_code=404) from exc
        if actual is None:
            return {"following": None, "indexStatus": "unknown"}
        raw = await self._read("/search/query", om.follow_query(table_id))
        indexed = om.index_follow(raw, table_id, self.scope)
        status = "unknown" if indexed is None else "synced" if actual == indexed else "lagging"
        return {"following": actual, "indexStatus": status}
