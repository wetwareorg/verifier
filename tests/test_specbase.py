from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def graph_links(rel_doc: str) -> list[tuple[str, str]]:
    text = (ROOT / rel_doc).read_text(encoding="utf-8").split("\n## Graph\n", 1)
    section = text[1].split("\n## ", 1)[0] if len(text) == 2 else ""
    base = os.path.dirname(str(ROOT / rel_doc))
    return [
        (arrow, os.path.normpath(os.path.join(base, target)))
        for arrow, target in re.findall(r"^- ([→←]) \[[^\]]*\]\(([^)]+)\)", section, re.M)
    ]


class SpecbaseInvariants(unittest.TestCase):
    def test_disclaimer_is_single_line(self) -> None:
        lines = (ROOT / "DISCLAIMER").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 1)
        self.assertIn("formal consistency", lines[0])

    def test_verifier_json_valid_and_pins_match_doc(self) -> None:
        cfg = json.loads((ROOT / "verifier.json").read_text(encoding="utf-8"))
        self.assertEqual(cfg["schema_version"], "verifier/1")
        self.assertEqual(cfg["hash_algorithm"], "sha256")
        self.assertEqual(cfg["stage0"]["idle_hardware_capex_usd"], 0)
        self.assertFalse(cfg["billing"]["public_cache_resale"])
        self.assertFalse(cfg["billing"]["billable_refusals"])
        self.assertEqual(set(cfg["billing"]["billable_verdicts"]), {"verified", "refuted"})

        pin_doc = (ROOT / "docs" / "pin-sources.md").read_text(encoding="utf-8")
        for repo, sha in cfg["pins"].items():
            with self.subTest(repo=repo):
                self.assertIn(repo, pin_doc)
                self.assertIn(sha, pin_doc)

    def test_lean_catalog_revision_matches_verifier_pin(self) -> None:
        cfg = json.loads((ROOT / "verifier.json").read_text(encoding="utf-8"))
        lakefile = (ROOT / "lean" / "lakefile.toml").read_text(encoding="utf-8")
        match = re.search(
            r'\[\[require\]\]\s+name\s*=\s*"catalog".*?rev\s*=\s*"([0-9a-f]+)"',
            lakefile,
            re.S,
        )
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1), cfg["pins"]["wetwareorg/catalog"])

    def test_graph_links_are_mutual(self) -> None:
        tracked = subprocess.run(
            ["git", "ls-files", "*.md"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.split()
        self.assertGreaterEqual(len(tracked), 11)
        for doc in tracked:
            for arrow, target in graph_links(doc):
                with self.subTest(doc=doc, target=target):
                    self.assertTrue(os.path.isfile(target), f"missing target {target}")
                    back = {"→": "←", "←": "→"}[arrow]
                    self.assertIn(
                        (back, os.path.normpath(str(ROOT / doc))),
                        graph_links(os.path.relpath(target, ROOT)),
                    )

    def test_og_checksum(self) -> None:
        text = (ROOT / "ooc" / "verifier.og").read_text(encoding="utf-8")
        lines = text.split("\n")
        claimed_lines = [line for line in lines if line.startswith("checksum: sha256:")]
        self.assertEqual(len(claimed_lines), 1)
        claimed = claimed_lines[0].split("sha256:", 1)[1]
        body = "\n".join(line for line in lines if not line.startswith("checksum:"))
        self.assertEqual(hashlib.sha256(body.encode("utf-8")).hexdigest(), claimed)

    def test_probe_classes_pinned_and_symmetric(self) -> None:
        cfg = json.loads((ROOT / "verifier.json").read_text(encoding="utf-8"))
        classes = cfg["probe_classes"]
        self.assertEqual(len(classes), 3)
        self.assertEqual([c["id"] for c in classes], ["ROBOTS", "ROCKETS", "REACTORS"])
        self.assertEqual([c["scale"] for c in classes], ["human", "superhuman", "subhuman"])
        boundary = (ROOT / "systems" / "probe-boundary.md").read_text(encoding="utf-8")
        og = (ROOT / "ooc" / "verifier.og").read_text(encoding="utf-8")
        proxy = (ROOT / "stage0" / "proxy" / "worker.js").read_text(encoding="utf-8")
        for c in classes:
            with self.subTest(probe_class=c["id"]):
                self.assertIn(c["id"], boundary)
                self.assertIn(c["regime"], boundary)
                self.assertIn(c["id"].lower(), og)
                self.assertIn(c["id"], proxy)
                self.assertIn(c["regime"], proxy)
        for token in (
            "hardware_actuation_forbidden",
            "self_verdict",
            "bad_envelope",
            "Upstream of the membrane",
        ):
            self.assertIn(token, boundary)

    def test_ownership_lint_passes(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "lint_ownership.py")],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr + proc.stdout)


if __name__ == "__main__":
    unittest.main()
