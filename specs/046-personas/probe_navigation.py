"""T060 standalone regression against the shared 042 route. In-memory only."""

from typing import Any

import httpx
import pytest
from persona_fixtures import PersonaOM
from shell_helpers import make_shell


class InvalidRead(PersonaOM):
    def __init__(self, case: str) -> None:
        super().__init__(2)
        self.case = case

    def _shell(
        self, req: httpx.Request, path: str, q: dict[str, str], body: Any
    ) -> httpx.Response | None:
        if req.method == "GET":
            if path.startswith("/docStore/name/"):
                if self.case == "empty":
                    return self._ok({})
                if self.case == "no-content":
                    return httpx.Response(204)
            if path.startswith("/personas/") and self.case == "wrong-id":
                return self._ok(list(self.personas.values())[1])
        return super()._shell(req, path, q, body)


@pytest.mark.parametrize("case", ["empty", "no-content", "wrong-id"])
def test_navigation_must_reject_before_writing(case: str) -> None:
    om = InvalidRead(case)
    client, _ = make_shell(om, roles=("admin",))
    path = "/bff/v1/shell/navigation/" + next(iter(om.personas))
    body = {"items": [{"id": "home", "title": "home", "pageId": "home", "isHidden": False}]}
    result = client.put(path, json=body)
    writes = [(method, target) for method, target in om.calls if method != "GET"]
    if writes or result.status_code != 502 or om.documents:
        pytest.fail(f"{case} returned {result.status_code}, writes={writes}")
