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
import re
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any, Literal, Protocol

import httpx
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


def _indexes(raw: Any) -> list[str]:
    items = raw if isinstance(raw, list | tuple) else [raw] if raw is not None else []
    return [i.strip() for item in items for i in str(item).split(",") if i.strip()]


def _parse_filter(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    try:
        parsed = json.loads(raw) if raw else {}
    except (TypeError, ValueError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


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
    if "knowledge_page_search_index" in indexes:
        should.append({"bool": {"must_not": {"exists": {"field": field}}}})
    clause = {"bool": {"should": should}}

    original = _parse_filter(raw)
    query = original.get("query")
    if not isinstance(query, dict) or not query:
        bool_query: dict[str, Any] = {}
    elif set(query) == {"bool"} and isinstance(query["bool"], dict):
        bool_query = dict(query["bool"])
    else:
        bool_query = {"must": [query]}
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
    if domain is None:
        return params, json_body
    p = dict(params or {})

    def without_domain() -> tuple[dict[str, Any] | None, Any]:
        p.pop("domain", None)
        return (p if params is not None else None), json_body

    m = method.upper()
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
    ) -> httpx.Response:
        scope = current_om_scope.get() or OmScope()
        token = await self.exchanger.exchange(ctx.token, self.audience)
        headers = {"Authorization": f"Bearer {token}"}
        if persona and scope.persona_id:
            headers[PERSONA_HEADER] = scope.persona_id
        params, json_body = apply_domain_rule(
            method, path, params, json_body, scope.domain_fqn, domain_rule
        )
        content: bytes | None = None
        if patch is not None:
            headers["Content-Type"] = "application/json-patch+json"
            content = json.dumps(patch).encode()
        try:
            return await self.http.request(
                method,
                f"{self.base}{path}",
                params=params,
                json=json_body if patch is None else None,
                content=content,
                headers=headers,
            )
        except httpx.HTTPError as exc:
            raise UpstreamUnavailable(
                "OpenMetadata 不可用", details={"upstream": "openmetadata"}
            ) from exc

    @staticmethod
    def _body(resp: httpx.Response, *, allow_404: bool) -> Any:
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
