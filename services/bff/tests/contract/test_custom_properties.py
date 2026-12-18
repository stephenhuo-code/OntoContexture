"""049 六个操作均须由会话访问，不能继承根契约中的 Bearer 备选。"""

from typing import cast

import jsonschema
import pytest
from contract_helpers import ERROR, SPEC
from custom_properties_helpers import property_client
from fastapi import FastAPI
from om_fake import FakeOM
from shell_helpers import make_shell

ROOT = "/bff/v1/custom-properties"
OPERATIONS = [
    (path, method, operation["operationId"])
    for path, item in SPEC["paths"].items()
    if path.startswith(ROOT)
    for method, operation in item.items()
    if method in {"get", "patch", "post"}
]


def test_operations() -> None:
    assert len(OPERATIONS) == 6
    client, _ = make_shell(FakeOM())
    actual = cast(FastAPI, client.app).openapi()["paths"]
    for path, method, name in OPERATIONS:
        assert SPEC["paths"][path][method]["security"] == [{"session": []}]
        assert actual[path][method]["operationId"] == name


@pytest.mark.parametrize(("path", "method", "name"), OPERATIONS)
@pytest.mark.parametrize("bearer", [False, True])
async def test_session_required(path: str, method: str, name: str, bearer: bool) -> None:
    client = property_client(cookie=False)
    response = await client.request(
        method,
        path.format(category="user", target="glossary"),
        headers={"Authorization": "Bearer fake"} if bearer else {},
        json={} if method != "get" else None,
    )
    assert response.status_code == 401, name
    jsonschema.validate(response.json(), ERROR)


async def test_no_browser_controls() -> None:
    client = property_client()
    for args in ({"userId": "other"}, {"fields": "*"}, {"persona": "other"}):
        assert (await client.get(ROOT + "/me/values", params=args)).status_code == 422
    for header, status in [({"Origin": "https://outside.invalid"}, 403), ({"If-Match": "*"}, 422)]:
        assert (
            await client.patch(ROOT + "/me/values", headers=header, json={})
        ).status_code == status
