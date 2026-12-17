from __future__ import annotations

import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def python_result(case: dict) -> dict:
    from ref import verifier as v

    mode = case["mode"]
    if mode == "gate_action":
        result = v.gate_action(case["request"])
    elif mode == "verify_artifact":
        result = v.verify_artifact(case["request"], cache=case.get("cache"))
    elif mode == "confirm_binding":
        result = v.confirm_binding(case["request"])
    else:
        raise AssertionError(f"unknown mode: {mode}")
    return {key: value for key, value in result.items() if key != "detail"}


class LeanParityTests(unittest.TestCase):
    def test_python_and_lean_results_match_exactly(self) -> None:
        if shutil.which("lake") is None:
            if os.environ.get("VERIFIER_REQUIRE_LEAN") == "1":
                self.fail("VERIFIER_REQUIRE_LEAN=1 but lake is not on PATH")
            self.skipTest("lake is not on PATH")

        vectors_path = ROOT / "vectors" / "cache-1" / "vectors.json"
        vectors = json.loads(vectors_path.read_text(encoding="utf-8"))
        process = subprocess.run(
            ["lake", "exe", "cache-audit", "--emit", "../vectors/cache-1/vectors.json"],
            cwd=ROOT / "lean",
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(process.returncode, 0, msg=process.stderr + process.stdout)
        lean_records = json.loads(process.stdout)
        self.assertEqual(len(lean_records), len(vectors))
        for case, record in zip(vectors, lean_records, strict=True):
            with self.subTest(vector=case["name"]):
                self.assertEqual(record["name"], case["name"])
                self.assertEqual(python_result(case), record["result"])


if __name__ == "__main__":
    unittest.main()
