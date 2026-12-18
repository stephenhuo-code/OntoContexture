import pytest
from contract_helpers import SPEC
from om_fake import FakeOM
from shell_helpers import make_shell


@pytest.mark.parametrize(
    ("method", "suffix"),
    [("get", "access"), ("get", "permissions"), ("get", "profile"), ("patch", "profile/bio")],
)
def test_requires_session(method: str, suffix: str) -> None:
    url = "/bff/v1/settings/" + suffix
    assert SPEC["paths"][url][method]["security"] == [{"session": []}]
    client, _ = make_shell(FakeOM(), cookie=False)
    resp = client.request(method, url, json={"originalDescription": None, "description": "test"})
    assert resp.status_code == 401
