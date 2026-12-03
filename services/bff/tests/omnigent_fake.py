"""007 测试夹具：内存中的 Omnigent（只实现 BFF 用到的 REST 接口，形状按 v0.24.0 实测）。"""

import itertools
import json
import time
from typing import Any

import httpx

from contexture_bff.adapters.omnigent import OmnigentClient

AGENT_ID = "9" * 32


class FakeExchanger:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    async def exchange(self, subject_token: str, audience: str) -> str:
        self.calls.append((subject_token, audience))
        return f"omni:{subject_token}"


class FakeOmnigent:
    def __init__(self) -> None:
        self.sessions: dict[str, dict[str, Any]] = {}
        self.items: dict[str, list[dict[str, Any]]] = {}
        self.events: list[tuple[str, dict[str, Any]]] = []
        self.owner: dict[str, str] = {}
        self.down = False
        self.stream_body = b'event: message\ndata: {"type":"session.status","status":"idle"}\n\n'
        self.me_user: str | None = "user-1-id"
        self._ids = itertools.count(1)

    def add_session(
        self, owner_token: str, title: str = "已有对话", items: list[dict[str, Any]] | None = None
    ) -> str:
        sid = f"conv_{next(self._ids):04d}"
        now = int(time.time())
        self.sessions[sid] = {
            "id": sid,
            "title": title,
            "status": "idle",
            "created_at": now,
            "updated_at": now,
            "agent_id": AGENT_ID,
        }
        self.items[sid] = list(items or [])
        self.owner[sid] = owner_token
        return sid

    def handler(self, request: httpx.Request) -> httpx.Response:
        if self.down:
            return httpx.Response(503, json={"detail": "down"})
        path = request.url.path
        auth = request.headers.get("authorization", "")
        if path == "/v1/me":
            if self.me_user is None:
                return httpx.Response(401, json={"detail": "no"})
            return httpx.Response(200, json={"user_id": self.me_user, "is_admin": False})
        if not auth.startswith("Bearer omni:"):
            return httpx.Response(401, json={"detail": "unauthenticated"})
        caller = auth.removeprefix("Bearer omni:")
        if path == "/v1/agents":
            return httpx.Response(200, json={"data": [{"id": AGENT_ID, "name": "genius"}]})
        if path == "/v1/sessions" and request.method == "GET":
            mine = [s for sid, s in self.sessions.items() if self.owner[sid] == caller]
            mine.sort(key=lambda s: s["updated_at"], reverse=True)
            return httpx.Response(200, json={"data": mine, "has_more": False, "last_id": None})
        if path == "/v1/sessions" and request.method == "POST":
            body = json.loads(request.content)
            sid = self.add_session(caller, title=body.get("title") or "")
            return httpx.Response(201, json=self.sessions[sid])
        parts = path.split("/")
        if len(parts) >= 4 and parts[2] == "sessions":
            sid = parts[3]
            if sid not in self.sessions or self.owner[sid] != caller:
                return httpx.Response(404, json={"detail": "not found"})
            tail = "/".join(parts[4:])
            if tail == "items":
                return httpx.Response(200, json={"data": self.items[sid], "has_more": False})
            if tail == "events":
                event = json.loads(request.content)
                self.events.append((sid, event))
                if event["type"] == "message":
                    item_id = f"msg_{next(self._ids):04d}"
                    self.items[sid].append(
                        {
                            "id": item_id,
                            "type": "message",
                            "role": "user",
                            "content": event["data"]["content"],
                        }
                    )
                return httpx.Response(202, json={"pending_id": f"pend_{len(self.events)}"})
            if tail == "stream":
                return httpx.Response(
                    200, headers={"content-type": "text/event-stream"}, content=self.stream_body
                )
        return httpx.Response(404, json={"detail": "no route"})

    def client(self) -> OmnigentClient:
        http = httpx.AsyncClient(transport=httpx.MockTransport(self.handler))
        return OmnigentClient(
            base_url="http://omnigent.test",
            exchanger=FakeExchanger(),
            audience="contexture-omnigent",
            agent_name="genius",
            http=http,
        )
