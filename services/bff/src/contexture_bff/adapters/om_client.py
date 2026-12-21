"""以登录用户的委托令牌调用 OpenMetadata（005，research R5）。

- 令牌：用户令牌经 Keycloak 令牌交换收窄到受众 ``contexture-openmetadata``；OM 对非 bot
身份自动把密码脱敏，
  BFF 因此拿不到源库明文密码（FR-010）。
- 错误如实映射，不回退任何数据（宪法 v2.2.0）：连接失败与 5xx → ``upstream.unavailable``（502）；
  403 → ``auth.om_forbidden``；404 → ``upstream.not_found``（或 ``allow_404`` 时返回 None）；其他
  4xx → ``upstream.rejected``，
  消息取 OM 原文。
- 防御：响应中任何 ``password`` 字段一律替换为掩码。

042 公共规则（specs/042-ai-shell/contracts/om-client-rules.md）：
- 作用域 ``OmScope``（当前 Persona、当前领域）由 BFF 依赖 ``shell_scope`` 按会话行设置在
  ``current_om_scope`` 中，005/006 等适配器无须改签名即获得规则；Bearer 直调没有作用域。
- 有当前 Persona 时带 ``X-OpenMetadata-Persona``；领域按规则表第 1–9 行注入过滤。
- ``request_write()`` 把 OM 的 202 待审批、批量作业等信号统一为 ``WriteOutcome``。
"""

import json
import logging
import math
import re
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

import httpx
from opentelemetry import trace
from opentelemetry.instrumentation.utils import suppress_http_instrumentation
from pydantic import BaseModel

from contexture_core import telemetry
from contexture_core.auth import RequestContext
from contexture_core.errors import ContextureError, UpstreamUnavailable

MASK = "*********"
OM_AUDIENCE = "contexture-openmetadata"
PERSONA_HEADER = "X-OpenMetadata-Persona"
PENDING_CHANGE = "X-OpenMetadata-Pending-Change"
PENDING_CHANGE_COUNT = "X-OpenMetadata-Pending-Change-Count"

DomainRule = Literal["auto", "none"]


@dataclass(frozen=True)
class OmScope:
    """一个浏览器会话请求的作用域：会话行的当前 Persona 与当前领域（为空即不带、不过滤）。"""

    persona_id: str | None = None
    domain_fqn: str | None = None


current_om_scope: ContextVar[OmScope | None] = ContextVar("current_om_scope", default=None)


class WriteOutcome(BaseModel):
    """写结果（契约 WriteOutcome，research R9）。"""

    status: Literal["completed", "pending_approval", "in_progress"]
    changeRequestId: str | None = None  # noqa: N815 - 契约字段名
    pendingChangeCount: int | None = None  # noqa: N815
    jobId: str | None = None  # noqa: N815
    message: str | None = None


# ---------- 领域过滤（规则表第 1–9 行） ----------

_UUID = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
_SINGLE_ENTITY = re.compile(rf"^/[^/].*?/(name/.+|{_UUID}(/.*)?)$")
_IDENTITY = re.compile(r"^/(users/loggedInUser|personas|docStore|domains)(/.*)?$")
_ABOUT_ASSET = ("aboutEntity", "aboutEntityIds", "dataset")
_UNSCOPED_INDEXES = {"tag_search_index", "user_search_index", "team_search_index"}
_SEARCH_FILTER_PARAM = {
    "/search/query": "query_filter",
    "/search/entityTypeCounts": "query_filter",
    "/search/aggregate": "q",
}


_DIRECTORY = frozenset(
    {
        "/users",
        "/teams",
        "/permissions",
        "/permissions/debug/me",
        "/permissions/user",
        "/permissions/team",
        "/permissions/type",
    }
)
_VERSIONED_PATH = re.compile(rf"/(users|personas|metadata/types)/({_UUID})")
_ENTITY_TYPES = {"users": "user", "personas": "persona", "metadata/types": "type"}


@dataclass(frozen=True, slots=True)
class EntityTag:
    """OM 2.1.1 的单次本人读取版本。仅供 BFF 内部传递。"""

    entity_type: str
    entity_id: str
    version: float
    response_etag: str | None = field(repr=False)
    _context: RequestContext = field(repr=False)
    _issuer: object = field(repr=False)

    def advanced_by(self, raw_version: object) -> bool:
        version = _version_number(raw_version)
        return version is not None and version > self.version

    def belongs_to(self, issuer: object, ctx: RequestContext) -> bool:
        return self._issuer is issuer and self._context is ctx

    @property
    def if_match(self) -> str:
        return f'W/"{self.version}"'


def _conditional_unavailable() -> ContextureError:
    return ContextureError(
        "om.conditional_write_unavailable", "当前目标无法安全执行条件写入", status_code=503
    )


def _version_number(raw: object) -> float | None:
    # 仅接受 Java Double.toString 与 Python 采用相同十进制表示的范围。
    if isinstance(raw, bool) or not isinstance(raw, int | float):
        return None
    if not (raw == 0 or 0.001 <= raw < 1e7) or math.copysign(1.0, raw) < 0:
        return None
    return float(raw)


def _indexes(raw: Any) -> list[str]:
    items = raw if isinstance(raw, list | tuple) else [raw] if raw is not None else []
    return [i.strip() for item in items for i in str(item).split(",") if i.strip()]


def _parse_filter(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    try:
        parsed = json.loads(raw) if raw else {}
    except (TypeError, ValueError) as exc:
        raise ContextureError("search.invalid_filter", "检索过滤条件无效", status_code=422) from exc
    if not isinstance(parsed, dict):
        raise ContextureError("search.invalid_filter", "检索过滤条件无效", status_code=422)
    return parsed


def scope_search_filter(raw: Any, domain: str, indexes: list[str]) -> str:
    """把领域条件并入原过滤的 query.bool.must，保留原有 must、should、must_not 与非 bool 子句。"""
    field = (
        "fullyQualifiedName"
        if indexes and all(i == "domain_search_index" for i in indexes)
        else "domains.fullyQualifiedName"
    )
    should: list[dict[str, Any]] = [
        {"term": {field: domain}},
        {"prefix": {field: f"{domain}."}},
    ]
    if {"knowledge_page_search_index", "dataAsset"}.intersection(indexes):
        should.append(
            {
                "bool": {
                    "must": [{"term": {"entityType": "page"}}],
                    "must_not": {"exists": {"field": field}},
                }
            }
        )
    clause = {"bool": {"should": should}}

    original = _parse_filter(raw)
    query = original.get("query")
    if "query" in original and not isinstance(query, dict):
        raise ContextureError("search.invalid_filter", "检索过滤条件无效", status_code=422)
    if not query:
        bool_query: dict[str, Any] = {}
    elif set(query) == {"bool"} and isinstance(query["bool"], dict):
        bool_query = dict(query["bool"])
    else:
        bool_query = {"must": [query]}
    # 添加 must 会改变仅含 should 的默认匹配数，显式保留旧语义。
    if bool_query.get("should") and not bool_query.get("must") and not bool_query.get("filter"):
        bool_query.setdefault("minimum_should_match", 1)
    must = bool_query.get("must", [])
    must = list(must) if isinstance(must, list) else [must]
    bool_query["must"] = [*must, clause]
    return json.dumps({**original, "query": {"bool": bool_query}}, ensure_ascii=False)


def apply_domain_rule(
    method: str,
    path: str,
    params: dict[str, Any] | None,
    json_body: Any,
    domain: str | None,
    rule: DomainRule,
) -> tuple[dict[str, Any] | None, Any]:
    """按规则表返回（查询参数，正文）。无当前领域时原样返回。"""
    p = dict(params or {})

    def without_domain() -> tuple[dict[str, Any] | None, Any]:
        p.pop("domain", None)
        return (p if params is not None else None), json_body

    m = method.upper()
    if m == "GET" and (
        path in _DIRECTORY or (path == "/metadata/types" and p.get("category") == "field")
    ):
        if path.startswith("/permissions") and "user" in p:
            raise ContextureError("authz.denied", "仅可查询本人权限", status_code=403)
        return without_domain()
    if domain is None:
        return params, json_body
    if rule == "none":  # 第 1 行
        return without_domain()
    search_param = _SEARCH_FILTER_PARAM.get(path)
    if m == "POST" and path == "/search/query" and isinstance(json_body, dict):  # 第 7 行 POST
        indexes = _indexes(json_body.get("index"))
        if indexes and set(indexes) <= _UNSCOPED_INDEXES:
            return params, json_body
        body = {
            **json_body,
            "queryFilter": scope_search_filter(json_body.get("queryFilter"), domain, indexes),
        }
        return params, body
    if m != "GET":  # 第 2 行
        return params, json_body
    if _IDENTITY.match(path):  # 第 5 行
        return params, json_body
    if _SINGLE_ENTITY.match(path) and not path.startswith("/search/"):  # 第 3 行
        return without_domain()
    if (path.startswith("/tasks") and any(k in p for k in _ABOUT_ASSET)) or path.startswith(
        "/activity/entity/"
    ):  # 第 4 行
        return without_domain()
    if search_param is not None:  # 第 6–8 行
        indexes = _indexes(p.get("index"))
        if indexes and set(indexes) <= _UNSCOPED_INDEXES:
            return params, json_body
        p[search_param] = scope_search_filter(p.get(search_param), domain, indexes)
        return p, json_body
    p["domain"] = domain  # 第 9 行
    return p, json_body


def _pending_count(resp: httpx.Response) -> int | None:
    try:
        n = int(resp.headers.get(PENDING_CHANGE_COUNT, ""))
    except ValueError:
        return None
    return n if n > 0 else None


def write_outcome(resp: httpx.Response, body: Any) -> WriteOutcome:
    """识别 OM 写响应信号（om-client-rules 第 4 节）。"""
    if resp.status_code == 202 and resp.headers.get(PENDING_CHANGE):
        return WriteOutcome(status="pending_approval", changeRequestId=resp.headers[PENDING_CHANGE])
    count = _pending_count(resp)
    if isinstance(body, dict) and body.get("jobId"):
        message = body.get("message")
        return WriteOutcome(
            status="in_progress",
            jobId=str(body["jobId"]),
            pendingChangeCount=count,
            message=str(message) if message else None,
        )
    return WriteOutcome(status="completed", pendingChangeCount=count)


class Exchanger(Protocol):
    async def exchange(self, subject_token: str, audience: str) -> str: ...


def mask_passwords(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: MASK if k == "password" else mask_passwords(v) for k, v in value.items()}
    if isinstance(value, list):
        return [mask_passwords(v) for v in value]
    return value


def _om_message(resp: httpx.Response) -> str:
    try:
        body = resp.json()
    except ValueError:
        return resp.text[:300] or f"HTTP {resp.status_code}"
    if isinstance(body, dict) and isinstance(body.get("message"), str):
        return str(body["message"])
    return resp.text[:300]


# HTTPX 的 INFO 日志带原始 URL。只过滤当前任务中的 OM 调用，其他客户端不受影响。
_om_outbound = ContextVar("om_outbound", default=False)


def _outside_om(record: logging.LogRecord) -> bool:
    return not _om_outbound.get()


logging.getLogger("httpx").addFilter(_outside_om)


class OmClient:
    def __init__(
        self,
        *,
        om_url: str,
        exchanger: Exchanger,
        audience: str = OM_AUDIENCE,
        http: httpx.AsyncClient | None = None,
        timeout: float = 30,
    ) -> None:
        self.base = f"{om_url.rstrip('/')}/api/v1"
        self.exchanger = exchanger
        self.audience = audience
        self.http = http or telemetry.traced_client(timeout=timeout)

    async def request(
        self,
        ctx: RequestContext,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: Any = None,
        patch: list[dict[str, Any]] | None = None,
        allow_404: bool = False,
        persona: bool = True,
        domain_rule: DomainRule = "auto",
    ) -> Any:
        resp = await self._send(
            ctx,
            method,
            path,
            params=params,
            json_body=json_body,
            patch=patch,
            persona=persona,
            domain_rule=domain_rule,
        )
        return self._body(resp, allow_404=allow_404)

    async def request_versioned(
        self,
        ctx: RequestContext,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        persona: bool = True,
        domain_rule: DomainRule = "auto",
    ) -> tuple[Any, EntityTag | None]:
        match = _VERSIONED_PATH.fullmatch(path)
        if not match:
            raise _conditional_unavailable()
        resp = await self._send(
            ctx,
            "GET",
            path,
            params=params,
            json_body=None,
            patch=None,
            persona=persona,
            domain_rule=domain_rule,
        )
        body = self._body(resp, allow_404=False)
        if not isinstance(body, dict) or body.get("id") != match[2]:
            raise _conditional_unavailable()
        version = _version_number(body.get("version"))
        if version is None:
            return body, None
        return body, EntityTag(
            _ENTITY_TYPES[match[1]], match[2], version, resp.headers.get("etag"), ctx, self
        )

    async def request_write_if_match(
        self,
        ctx: RequestContext,
        method: str,
        path: str,
        *,
        etag: EntityTag | None,
        patch: list[dict[str, Any]],
        params: dict[str, Any] | None = None,
        persona: bool = True,
        domain_rule: DomainRule = "auto",
    ) -> tuple[Any, WriteOutcome]:
        """调用方须先核实操作资格、字段基线及该实体的写入准入证据。"""
        match = _VERSIONED_PATH.fullmatch(path)
        if (
            method != "PATCH"
            or not patch
            or match is None
            or not isinstance(etag, EntityTag)
            or not etag.belongs_to(self, ctx)
            or etag.entity_type != _ENTITY_TYPES[match[1]]
            or etag.entity_id != match[2]
            or _version_number(etag.version) is None
        ):
            raise _conditional_unavailable()
        resp = await self._send(
            ctx,
            method,
            path,
            params=params,
            json_body=None,
            patch=patch,
            persona=persona,
            domain_rule=domain_rule,
            if_match=etag.if_match,
        )
        if resp.status_code == 412:
            raise ContextureError(
                "om.precondition_failed", "实体已经更新，请重新读取", status_code=409
            )
        body = self._body(resp, allow_404=False)
        return body, write_outcome(resp, body)

    async def request_write(
        self,
        ctx: RequestContext,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: Any = None,
        patch: list[dict[str, Any]] | None = None,
    ) -> tuple[Any, WriteOutcome]:
        """写操作：返回（正文，WriteOutcome）；错误映射与 ``request`` 相同。"""
        resp = await self._send(ctx, method, path, params=params, json_body=json_body, patch=patch)
        body = self._body(resp, allow_404=False)
        return body, write_outcome(resp, body)

    async def _send(
        self,
        ctx: RequestContext,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None,
        json_body: Any,
        patch: list[dict[str, Any]] | None,
        persona: bool = True,
        domain_rule: DomainRule = "auto",
        if_match: str | None = None,
    ) -> httpx.Response:
        scope = current_om_scope.get() or OmScope()
        token = await self.exchanger.exchange(ctx.token, self.audience)
        headers = {"Authorization": f"Bearer {token}"}
        if if_match is not None:
            headers["If-Match"] = if_match
        if persona and scope.persona_id:
            headers[PERSONA_HEADER] = scope.persona_id
        params, json_body = apply_domain_rule(
            method, path, params, json_body, scope.domain_fqn, domain_rule
        )
        content: bytes | None = None
        if patch is not None:
            headers["Content-Type"] = "application/json-patch+json"
            content = json.dumps(patch).encode()
        # 自动插桩采集完整 URL、异常及可配置请求头。仅传播关联上下文，
        # 手动记录方法、状态和耗时，保留一次请求一个子 span。
        with trace.get_tracer(__name__).start_as_current_span(
            "openmetadata.request",
            kind=trace.SpanKind.CLIENT,
            record_exception=False,
            set_status_on_exception=False,
        ) as span:
            span.set_attribute("http.request.method", method)
            telemetry.inject_headers(headers)
            marker = _om_outbound.set(True)
            try:
                with suppress_http_instrumentation():
                    response = await self.http.request(
                        method,
                        f"{self.base}{path}",
                        params=params,
                        json=json_body if patch is None else None,
                        content=content,
                        headers=headers,
                    )
                span.set_attribute("http.response.status_code", response.status_code)
                if response.is_error:
                    span.set_status(trace.StatusCode.ERROR)
                return response
            except httpx.HTTPError:
                span.set_status(trace.StatusCode.ERROR)
                raise UpstreamUnavailable(
                    "OpenMetadata 不可用", details={"upstream": "openmetadata"}
                ) from None
            finally:
                _om_outbound.reset(marker)

    @staticmethod
    def _body(resp: httpx.Response, *, allow_404: bool) -> Any:
        if 300 <= resp.status_code < 400:
            raise ContextureError("upstream.rejected", "无法核实重定向响应", status_code=502)
        if resp.status_code >= 500:
            raise UpstreamUnavailable(
                "OpenMetadata 不可用",
                details={
                    "upstream": "openmetadata",
                    "status": resp.status_code,
                    "message": _om_message(resp),
                },
            )
        if resp.status_code == 404:
            if allow_404:
                return None
            raise ContextureError("upstream.not_found", _om_message(resp), status_code=404)
        if resp.status_code in (401, 403):
            raise ContextureError("auth.om_forbidden", _om_message(resp), status_code=403)
        if resp.status_code >= 400:
            raise ContextureError(
                "upstream.rejected", _om_message(resp), status_code=resp.status_code
            )
        if not resp.content:
            return None
        try:
            return mask_passwords(resp.json())
        except ValueError:
            return resp.text
