"""007 T091：前端结果组件的测试夹具符合 contracts/schemas/result-types.json。

复用已有的 jsonschema，不新增依赖。
"""

import json
from pathlib import Path

import jsonschema
import pytest

ROOT = Path(__file__).resolve().parents[4]
SCHEMA = json.loads((ROOT / "contracts" / "schemas" / "result-types.json").read_text())
FIXTURE_DIR = ROOT / "apps" / "web" / "src" / "features" / "agent" / "results" / "fixtures"
FIXTURES = sorted(FIXTURE_DIR.glob("*.json"))


def test_fixtures_present() -> None:
    assert {p.stem for p in FIXTURES} >= {"lineage", "object-card", "metric-diff"}


@pytest.mark.parametrize("path", FIXTURES, ids=lambda p: p.name)
def test_fixture_matches_schema(path: Path) -> None:
    jsonschema.validate(json.loads(path.read_text()), SCHEMA)


def test_fixtures_are_marked_as_samples() -> None:
    for path in FIXTURES:
        assert "样例" in path.read_text(), f"{path.name} 须标注为样例"
