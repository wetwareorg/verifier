from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TERMS = re.compile(r"ERC-721|ERC721|ownerOf|Token-2022|x402|PAYMENT-|payTo|payer")


def main() -> int:
    paths = (
        [ROOT / "README.md", ROOT / "DISCLAIMER"]
        + sorted((ROOT / "docs").glob("*.md"))
        + sorted((ROOT / "skills").glob("*.md"))
        + sorted((ROOT / "systems").glob("*.md"))
        + sorted((ROOT / "ooc").glob("*.og"))
        + [ROOT / "lean" / "AUDIT.md"]
        + [ROOT / "lean" / "AUDIT.md"]
    )
    violations: list[str] = []
    for path in paths:
        relative = path.relative_to(ROOT)
        text = path.read_text(encoding="utf-8")
        for match in TERMS.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            violations.append(f"{relative}:{line}: banned term {match.group(0)}")
    if violations:
        print("\n".join(violations), file=sys.stderr)
        return 1
    print(f"ownership lint passed ({len(paths)} core specifications)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
