"""BFF → Omnigent 代理与 Omnigent 服务端中间件共用的策略（007 T020）。

策略文件：contracts/agent/omnigent-proxy-policy.yaml。

只做纯判断，不依赖 Omnigent：路径模板匹配、请求体检查、Agent 列表过滤与请求头剥离。
路径模板中 ``{name}`` 匹配一段，``{name:path}`` 匹配其余全部；方法 ``WS`` 表示 WebSocket。
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

WS = "WS"
DEFAULT_POLICY_PATH = (
    Path(__file__).resolve().parents[4] / "contracts" / "agent" / "omnigent-proxy-policy.yaml"
)
_PARAM = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)(:path)?\}")


def template_regex(template: str) -> re.Pattern[str]:
    parts: list[str] = []
    pos = 0
    for m in _PARAM.finditer(template):
        parts.append(re.escape(template[pos : m.start()]))
        parts.append(".+" if m.group(2) else "[^/]+")
        pos = m.end()
    parts.append(re.escape(template[pos:]))
    return re.compile("^" + "".join(parts) + "$")


@dataclass(frozen=True)
class Route:
    methods: frozenset[str]
    template: str
    pattern: re.Pattern[str] = field(compare=False)
    body_rule: str | None = None
    response_filter: str | None = None

    def matches(self, method: str, path: str) -> bool:
        return method.upper() in self.methods and self.pattern.match(path) is not None


def _routes(entries: Iterable[Mapping[str, Any]]) -> tuple[Route, ...]:
    return tuple(
        Route(
            methods=frozenset(m.upper() for m in e["methods"]),
            template=str(e["path"]),
            pattern=template_regex(str(e["path"])),
            body_rule=e.get("body_rule"),
            response_filter=e.get("response_filter"),
        )
        for e in entries
    )


def _present(value: Any) -> bool:
    return value not in (None, "", [], {})


class AgentPolicy:
    def __init__(self, data: Mapping[str, Any]) -> None:
        self.data = data
        self.deny_code: str = data["deny_code"]
        self.user_allow = _routes(data["user_allow"])
        self.body_rules: Mapping[str, Mapping[str, Any]] = data["body_rules"]
        self.response_filters: Mapping[str, Mapping[str, Any]] = data["response_filters"]
        callbacks = data["callbacks"]
        self.callbacks = {
            k: _routes(callbacks[k]) for k in ("runner_binding", "host_token", "runner_token")
        }
        self.host_token_header: str = callbacks["host_token_header"].lower()
        self.runner_token_issuer: str = callbacks["runner_token_issuer"]
        self.strip_headers = frozenset(h.lower() for h in data["strip_request_headers"])
        self.strip_prefixes = tuple(h.lower() for h in data["strip_request_header_prefixes"])
        self.deny_examples: tuple[Mapping[str, str], ...] = tuple(data["deny_examples"])

    @classmethod
    def load(cls, path: Path | str | None = None) -> AgentPolicy:
        source = Path(path) if path else DEFAULT_POLICY_PATH
        return cls(yaml.safe_load(source.read_text(encoding="utf-8")))

    def match_user(self, method: str, path: str) -> Route | None:
        return next((r for r in self.user_allow if r.matches(method, path)), None)

    def match_callback(self, kind: str, method: str, path: str) -> bool:
        return any(r.matches(method, path) for r in self.callbacks[kind])

    def agent_names(self) -> frozenset[str]:
        return frozenset(self.body_rules["session_create"]["agent_names"])

    def check_body(self, rule: str, body: bytes, *, agent_ids: Iterable[str] = ()) -> str | None:
        """返回违规原因；合规返回 None。

        ``agent_ids`` 是已登记默认 Agent 的 Omnigent ID（由调用方解析）。
        """
        try:
            data = json.loads(body or b"{}")
        except ValueError:
            return "invalid_json"
        spec = self.body_rules[rule]
        if rule == "events":
            return self._check_events(spec, data)
        if not isinstance(data, dict):
            return "invalid_json"
        allowed = set(spec["allowed_fields"])
        extra = sorted(k for k, v in data.items() if k not in allowed and _present(v))
        if extra:
            return "field_not_allowed:" + ",".join(extra)
        if rule == "session_create":
            if data.get("agent_id") not in set(agent_ids):
                return "agent_not_allowed"
            if data.get("host_type") != spec["host_type"]:
                return "host_type_not_allowed"
            if data.get("sandbox_provider") not in spec["sandbox_providers"]:
                return "sandbox_provider_not_allowed"
        return None

    @staticmethod
    def _check_events(spec: Mapping[str, Any], data: Any) -> str | None:
        events = data if isinstance(data, list) else [data]
        for event in events:
            if not isinstance(event, dict) or event.get("type") not in spec["allowed_types"]:
                return "event_type_not_allowed"
            if any(_present(event.get(k)) for k in spec["forbidden_fields"]):
                return "event_field_not_allowed"
        return None

    def filter_agents(self, payload: Any) -> Any:
        """``GET /v1/agents`` 响应只保留已登记的默认 Agent。"""
        names = set(self.response_filters["agents"]["agent_names"])
        if isinstance(payload, dict) and isinstance(payload.get("data"), list):
            return {
                **payload,
                "data": [
                    a for a in payload["data"] if isinstance(a, dict) and a.get("name") in names
                ],
            }
        return payload

    def keep_header(self, name: str) -> bool:
        lower = name.lower()
        return lower not in self.strip_headers and not lower.startswith(self.strip_prefixes)
