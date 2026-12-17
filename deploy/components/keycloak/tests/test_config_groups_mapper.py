"""044 T018（静态，无需 Docker）：contexture-bff 有组完整路径映射器，
且只在该客户端上（research R5.8）。"""

from pathlib import Path
from typing import Any

import yaml

CONFIG = Path(__file__).resolve().parents[1] / "config" / "contexture.yaml"


def _clients() -> list[dict[str, Any]]:
    return yaml.safe_load(CONFIG.read_text())["clients"]


def _group_mappers(client: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        m
        for m in client.get("protocolMappers") or []
        if m.get("protocolMapper") == "oidc-group-membership-mapper"
    ]


def test_bff_has_full_path_groups_mapper_in_access_token_only() -> None:
    bff = next(c for c in _clients() if c["clientId"] == "contexture-bff")
    mappers = _group_mappers(bff)
    assert len(mappers) == 1
    mapper = mappers[0]
    assert mapper["name"] == "groups-full-path"
    assert mapper["protocol"] == "openid-connect"
    assert mapper["config"] == {
        "full.path": "true",
        "claim.name": "groups",
        "access.token.claim": "true",
        "id.token.claim": "false",
        "userinfo.token.claim": "false",
    }


def test_groups_mapper_only_on_bff() -> None:
    others = [c for c in _clients() if c["clientId"] != "contexture-bff"]
    assert others
    for client in others:
        assert _group_mappers(client) == []
