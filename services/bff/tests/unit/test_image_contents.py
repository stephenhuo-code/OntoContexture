"""007：BFF 镜像须携带代理策略文件（DOKS 实测：安装后的包内没有仓库路径，缺失时代理全部 500）。"""

from pathlib import Path

DOCKERFILE = Path(__file__).resolve().parents[2] / "Dockerfile"


def test_policy_file_shipped_and_configured() -> None:
    text = DOCKERFILE.read_text(encoding="utf-8")
    target = "/app/contracts/agent/omnigent-proxy-policy.yaml"
    assert f"COPY contracts/agent/omnigent-proxy-policy.yaml {target}" in text
    assert f"CTX_AGENT_POLICY_PATH={target}" in text
