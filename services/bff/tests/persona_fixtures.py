"""Cursor-only Persona list. A legacy offset is deliberately ignored."""

from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from om_fake import FakeOM
from shell_helpers import make_shell


class PersonaOM(FakeOM):
    def __init__(self, count: int = 0, *, admin: bool = True) -> None:
        super().__init__()
        self.admin = admin
        self.view_all: bool | None = None
        self.failure = ""
        for i in range(count):
            row = self.add_persona(f"P{i:03}", display="同名" if i in (0, count - 1) else f"组{i}")
            row.update(users=[], description="Alpha" if i == count - 1 else None, userCount=17)

    def _logged_in_user(self, fields: str) -> dict[str, Any]:
        return {**super()._logged_in_user(fields), "isAdmin": self.admin}

    def _shell(
        self, req: httpx.Request, path: str, q: dict[str, str], body: Any
    ) -> httpx.Response | None:
        if req.method == "GET" and path == f"/permissions/user/{self.me['id']}":
            if self.view_all is None:
                return httpx.Response(503)
            return self._ok(
                {
                    "resource": "user",
                    "permissions": [
                        {"operation": "ViewAll", "access": "allow" if self.view_all else "deny"}
                    ],
                }
            )
        if path != "/personas" or req.method != "GET":
            return super()._shell(req, path, q, body)
        start = int(q.get("after", "token+0=").split("+")[1][:-1])
        end = start + int(q["limit"])
        values = list(self.personas.values())
        paging: dict[str, Any] = {"total": len(values)}
        if end < len(values):
            paging["after"] = f"token+{end}="
        page = values[start:end]
        if start:
            if self.failure == "duplicate":
                page = [values[0]]
            if self.failure == "cycle":
                page = []
                paging["after"] = q["after"]
            if self.failure == "missing":
                return self._ok({"data": page})
            if self.failure == "short":
                page = []
            if self.failure == "down":
                return httpx.Response(503)
        return self._ok({"data": page, "paging": paging})


@pytest.fixture
def persona_client() -> TestClient:
    return make_shell(PersonaOM(1))[0]
