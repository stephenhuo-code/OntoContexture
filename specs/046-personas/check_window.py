"""Inspect Playwright discovery only. No browser, credentials or requests."""

import json
import os
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]


def collect(regular: bool, write: bool, read: bool) -> set[str]:
    env = {
        "PATH": os.environ["PATH"],
        "CTX_E2E_046": str(int(regular)),
        "CTX_E2E_046_WRITE": str(int(write)),
        "CTX_E2E_046_READ": str(int(read)),
    }
    result = subprocess.run(  # noqa: S603 - fixed local executable and list-only arguments
        [
            str(ROOT / "node_modules/.bin/playwright"),
            "test",
            "-c",
            "tests/e2e/playwright.config.ts",
            "--list",
            "--project=chromium",
            "--reporter=json",
            r"persona-.*\.spec\.ts",
        ],
        cwd=ROOT,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )
    selected: set[str] = set()

    def visit(suite: dict[str, Any]) -> None:
        for spec in suite.get("specs", []):
            if any(case["expectedStatus"] != "skipped" for case in spec["tests"]):
                selected.add(spec["title"])
        for child in suite.get("suites", []):
            visit(child)

    visit(json.loads(result.stdout))
    return selected


if __name__ == "__main__":
    if collect(False, False, False) or collect(False, True, False):
        raise SystemExit("Unexpected tests without a scheduled window")
    if collect(False, False, True) != {"046 现场只读准入、目录与默认核对"}:
        raise SystemExit("Unexpected tests in read-only window")
    basic = collect(True, False, False)
    full = collect(True, True, False)
    if not basic or not basic < full:
        raise SystemExit("Missing fixture tests")
    required = {"全目录、跨页重名、领域隔离和搜索", "SC-004 三次点击内切换到已定制侧栏"}
    if missing := required - (full - basic):
        raise SystemExit(f"Missing write gate: {sorted(missing)}")
    print("Window selection verified without execution")
