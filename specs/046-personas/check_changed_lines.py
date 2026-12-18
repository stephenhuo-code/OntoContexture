"""Offline B1-R2-046 gate. Run from the worktree root with coverage.json and lcov.info."""

import json
import re
import sys
from pathlib import Path


def read_reports(python_json: Path, lcov: Path) -> dict[str, dict[int, bool]]:
    reports: dict[str, dict[int, bool]] = {}
    for name, data in json.loads(python_json.read_text())["files"].items():
        reports[name] = {line: False for line in data["missing_lines"]}
        reports[name].update(dict.fromkeys(data["executed_lines"], True))
    for line in lcov.read_text().splitlines():
        if line.startswith("SF:"):
            name = "apps/web/" + line[3:]
            reports[name] = {}
        if line.startswith("DA:"):
            number, hits, *_ = line[3:].split(",")
            reports[name][int(number)] = int(hits) > 0
    return reports


def changed_lines() -> dict[str, set[int]]:
    changed: dict[str, set[int]] = {}
    name = ""
    for line in sys.stdin:
        if line.startswith("+++ b/"):
            name = line[6:].strip()
        match = re.match(r"^@@ -[0-9,]+ \+(\d+)(?:,(\d+))? @@", line)
        if (
            match
            and ".test." not in name
            and (
                (
                    name.startswith("apps/web/src/features/personas/")
                    and name.endswith((".ts", ".tsx"))
                )
                or name
                in {
                    "services/bff/src/contexture_bff/api/personas.py",
                    "services/bff/src/contexture_bff/app/personas.py",
                    "services/bff/src/contexture_bff/adapters/om_personas.py",
                }
            )
        ):
            start = int(match[1])
            changed.setdefault(name, set()).update(range(start, start + int(match[2] or 1)))
    return changed


def main(python_json: Path, lcov: Path) -> None:
    reports = read_reports(python_json, lcov)
    changed = changed_lines()
    for prefix in ("apps/", "services/"):
        covered = total = 0
        for name, numbers in changed.items():
            if not name.startswith(prefix):
                continue
            if name not in reports:
                raise SystemExit(f"Missing coverage data for {name}")
            measured = numbers.intersection(reports[name])
            total += len(measured)
            covered += sum(reports[name][n] for n in measured)
        if not total:
            raise SystemExit(f"No measured changes under {prefix}")
        print(f"{prefix} {covered}/{total} = {covered / total:.2%}")
        if covered * 100 < total * 80:
            raise SystemExit(f"Below 80% for {prefix}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
