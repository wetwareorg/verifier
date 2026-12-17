from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ref import verifier


def dispatch(body: Any) -> dict[str, Any]:
    if not isinstance(body, dict):
        return verifier._refusal("bad_envelope", "request body must be an object")
    mode = body.get("mode")
    request = body.get("request")
    if mode == "gate_action":
        return verifier.gate_action(request)
    if mode == "verify_artifact":
        return verifier.verify_artifact(request, cache=body.get("cache"))
    if mode == "confirm_binding":
        return verifier.confirm_binding(request)
    return verifier._refusal("bad_envelope", "unknown mode")


def main() -> None:
    try:
        body = json.load(sys.stdin)
    except (json.JSONDecodeError, UnicodeDecodeError):
        result = verifier._refusal("bad_envelope", "request body must be valid JSON")
    else:
        result = dispatch(body)
    sys.stdout.buffer.write(verifier.canonical_json(result))


if __name__ == "__main__":
    main()
