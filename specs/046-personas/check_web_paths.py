"""Check each documented Vitest selector separately; a combined run can hide omissions."""

import re
from pathlib import Path

FEATURE = Path(__file__).resolve().parent
WEB = FEATURE.parents[1] / "apps/web"


def main() -> None:
    missing: list[str] = []
    for name in ("test-evidence.md", "quickstart.md"):
        source = (FEATURE / name).read_text(encoding="utf-8")
        blocks = re.findall(r"```bash\n(.*?)```", source, re.S)
        selectors = [word for block in blocks for word in block.split() if word.startswith("src/")]
        if not selectors:
            raise SystemExit(f"No Web selectors in {name}")
        for word in selectors:
            group = re.search(r"\{([^{}]+)\}", word)
            paths = (
                [word.replace(group[0], item) for item in group[1].split(",")]
                if group
                else [word]
            )
            for path in paths:
                target = WEB / path
                if not target.is_file() and not any(target.rglob("*.test.ts*")):
                    missing.append(f"{name} -> {path}")
    if missing:
        raise SystemExit("\n".join(missing))
    print("Web selectors resolved in both verification guides")


if __name__ == "__main__":
    main()
