"""031 T019（C1，-m cluster）：OM 2.1 起校验令牌受众（ProviderTokenValidator），
导入服务账号 contexture-provisioner 的令牌须带 contexture-openmetadata 受众，
tools.om_config 与 seed 才能调用 OM。"""

import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tests"))
from support.cluster import claims, env, issuer, port_forward, trusted_ca

pytestmark = pytest.mark.cluster

OM_AUDIENCE = "contexture-openmetadata"


def _provisioner_token() -> str:
    e = env()
    resp = httpx.post(
        f"{issuer()}/protocol/openid-connect/token",
        data={
            "grant_type": "client_credentials",
            "client_id": e["KEYCLOAK_PROVISIONER_CLIENT_ID"],
            "client_secret": e["KEYCLOAK_PROVISIONER_CLIENT_SECRET"],
        },
        verify=trusted_ca(),
    )
    resp.raise_for_status()
    return str(resp.json()["access_token"])


def test_provisioner_token_carries_om_audience() -> None:
    aud = claims(_provisioner_token()).get("aud")
    assert OM_AUDIENCE in (aud if isinstance(aud, list) else [aud])


def test_om_accepts_provisioner_token() -> None:
    token = _provisioner_token()
    with port_forward("svc/openmetadata", 8585) as url:
        resp = httpx.get(
            f"{url}/api/v1/users/loggedInUser",
            headers={"Authorization": f"Bearer {token}"},
            timeout=30,
        )
    assert resp.status_code == 200, resp.text[:300]
