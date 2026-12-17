from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ref import verifier as v


LAW_SHA = v.sha256_canonical({"law_set": "wetware-verifier-v1-test"})


def make_views(payloads: dict[str, dict]) -> tuple[str, list[dict]]:
    raw = [{"name": name, "payload": body} for name, body in payloads.items()]
    root = v.compute_artifact_root(raw)
    return root, [
        {
            "name": item["name"],
            "payload": item["payload"],
            "declared_root": root,
            "content_digest": v.sha256_canonical(item["payload"]),
        }
        for item in raw
    ]


class VerifierKernelTests(unittest.TestCase):
    def test_vectors_match_expected_outcomes(self) -> None:
        vectors = json.loads((ROOT / "vectors" / "cache-1" / "vectors.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(vectors), 10)
        for case in vectors:
            with self.subTest(case=case["name"]):
                mode = case["mode"]
                if mode == "gate_action":
                    res = v.gate_action(case["request"])
                elif mode == "verify_artifact":
                    res = v.verify_artifact(case["request"], cache=case.get("cache"))
                elif mode == "confirm_binding":
                    res = v.confirm_binding(case["request"])
                else:
                    self.fail(f"unknown mode: {mode}")

                for key, expected in case["expect"].items():
                    self.assertEqual(res.get(key), expected)

    def test_grant_lattice_laws_and_no_escalation(self) -> None:
        a = ["read", "spend:100"]
        b = ["spend:100", "book:travel"]
        c = ["read", "book:travel"]
        # Distributivity: meet(join(a, b), c) == join(meet(a, c), meet(b, c))
        lhs = v.attenuate(v.grant_join(a, b), c)
        rhs = v.grant_join(v.attenuate(a, c), v.attenuate(b, c))
        self.assertEqual(lhs, rhs)
        # No escalation: attenuate(a, b) subseteq a
        self.assertTrue(set(v.attenuate(a, b)).issubset(set(a)))

    def test_diamond_dag_deduplicates_unmatched_delta_and_reuses_cache(self) -> None:
        root, views = make_views({"cad": {"mm": 10}, "pcb": {"layers": 4}, "bom": {"parts": 12}})
        # Diamond DAG: A and B both depend on identical sub-lemma L1/L2 (same body -> same cache key)
        shared_body = {"rule": "mass_conservation", "eq": "m_in == m_out"}
        node_l1 = {
            "id": "L1",
            "src_interface": "raw",
            "dst_interface": "balanced",
            "body": shared_body,
            "deps": [],
            "constraints": [{"kind": "interval", "name": "tolerance", "value": "10", "lo": "9", "hi": "11"}],
        }
        node_l2 = {
            "id": "L2",
            "src_interface": "raw",
            "dst_interface": "balanced",
            "body": shared_body,
            "deps": [],
            "constraints": [{"kind": "interval", "name": "tolerance", "value": "10", "lo": "9", "hi": "11"}],
        }
        node_top = {
            "id": "TOP",
            "src_interface": "balanced",
            "dst_interface": "cert",
            "body": {"rule": "compose"},
            "deps": ["L1", "L2"],
            "constraints": [],
        }

        req = {
            "pinned_law_sha": LAW_SHA,
            "artifact_root": root,
            "views": views,
            "dag": [node_l1, node_l2, node_top],
        }
        res_cold = v.verify_artifact(req, cache={})
        self.assertEqual(res_cold["verdict"], "verified")
        # L1 and L2 share one cache key; TOP is second -> 2 unique unmatched delta nodes, NOT 3
        self.assertEqual(res_cold["unmatched_delta_nodes"], 2)

        # Warm cache with shared lemma -> only TOP remains unmatched (1 delta node, 2 cache hits)
        shared_key = v.lemma_cache_key(LAW_SHA, "leanprover/lean4:v4.35.0", node_l1, [])
        cache = {
            shared_key: {
                "pinned_law_sha": LAW_SHA,
                "toolchain": "leanprover/lean4:v4.35.0",
                "src_interface": node_l1["src_interface"],
                "dst_interface": node_l1["dst_interface"],
                "body": node_l1["body"],
                "dep_keys": [],
                "verdict": "verified",
            }
        }
        res_warm = v.verify_artifact(req, cache=cache)
        self.assertEqual(res_warm["verdict"], "verified")
        self.assertEqual(res_warm["cache_hits"], 2)
        self.assertEqual(res_warm["unmatched_delta_nodes"], 1)

        # Confirm binding passes on exact digest, fails on 1-byte tamper
        bind_ok = v.confirm_binding(
            {
                "held_artifact_digest": root,
                "pinned_law_sha": LAW_SHA,
                "verdict_receipt": res_warm["receipt"],
                "expected_binding_digest": res_warm["binding_digest"],
            }
        )
        self.assertTrue(bind_ok["bound"])

        tampered_root = ("0" if root[0] != "0" else "1") + root[1:]
        bind_bad = v.confirm_binding(
            {
                "held_artifact_digest": tampered_root,
                "pinned_law_sha": LAW_SHA,
                "verdict_receipt": res_warm["receipt"],
            }
        )
        self.assertEqual(bind_bad["refusal_code"], "bad_digest")

    def test_hex_digest_rejects_trailing_newline(self) -> None:
        self.assertFalse(v.is_hex64("a" * 64 + "\n"))

    def test_float_values_are_rejected_before_mode_specific_checks(self) -> None:
        self.assertEqual(v.gate_action({"requested": [1.0]})["refusal_code"], "bad_envelope")
        self.assertEqual(v.confirm_binding({"nested": [float("nan")]})["refusal_code"], "bad_envelope")
        self.assertEqual(
            v.verify_artifact({"origin_is_self_probe": True, "view": {"value": float("inf")}})[
                "refusal_code"
            ],
            "bad_envelope",
        )
        self.assertEqual(v.verify_artifact({}, cache={"value": 1.0})["refusal_code"], "bad_envelope")
        self.assertEqual(v.verify_artifact({}, cache=[])["refusal_code"], "bad_envelope")

    def test_numeric_bounds_use_closed_ascii_grammar(self) -> None:
        for accepted in (7, "+7", "-7.25", "3/4", "-3/4"):
            with self.subTest(value=accepted):
                self.assertIsInstance(v._to_fraction(accepted), type(v.Fraction(1)))
        for rejected in (True, 1.0, " 1", "1 ", "1e3", "1_000", ".5", "inf", "1/0", "١"):
            with self.subTest(value=rejected):
                with self.assertRaises((ValueError, ZeroDivisionError)):
                    v._to_fraction(rejected)

    def test_cache_entry_shape_and_optional_field_types_are_audited(self) -> None:
        root, views = make_views({"view": {"ok": True}})
        node = {
            "id": "N",
            "src_interface": "source",
            "dst_interface": "result",
            "body": {"rule": "identity"},
            "deps": [],
        }
        request = {"pinned_law_sha": LAW_SHA, "artifact_root": root, "views": views, "dag": [node]}
        key = v.lemma_cache_key(LAW_SHA, "leanprover/lean4:v4.35.0", node, [])
        valid_entry = {
            "pinned_law_sha": LAW_SHA,
            "toolchain": "leanprover/lean4:v4.35.0",
            "src_interface": node["src_interface"],
            "dst_interface": node["dst_interface"],
            "body": node["body"],
            "dep_keys": [],
            "verdict": "verified",
        }
        for mutate in (
            lambda entry: entry.pop("body"),
            lambda entry: entry.update(pinned_law_sha=1),
            lambda entry: entry.update(toolchain=None),
            lambda entry: entry.update(dep_keys="not-a-list"),
            lambda entry: entry.update(dep_keys=[1]),
        ):
            entry = dict(valid_entry)
            mutate(entry)
            with self.subTest(entry=entry):
                result = v.verify_artifact(request, cache={key: entry})
                self.assertEqual(result["refusal_code"], "tampered_cache")

    def test_confirm_binding_rejects_non_string_delta_keys(self) -> None:
        request = {
            "held_artifact_digest": "a" * 64,
            "pinned_law_sha": "b" * 64,
            "verdict_receipt": {
                "artifact_root": "a" * 64,
                "pinned_law_sha": "b" * 64,
                "verdict": "verified",
                "unmatched_delta_keys": "not-a-list",
                "receipt_digest": "c" * 64,
            },
        }
        self.assertEqual(v.confirm_binding(request)["refusal_code"], "bad_envelope")

    def test_dependency_interface_mismatch_is_refused(self) -> None:
        root, views = make_views({"view": {"ok": True}})
        request = {
            "pinned_law_sha": LAW_SHA,
            "artifact_root": root,
            "views": views,
            "dag": [
                {
                    "id": "A",
                    "src_interface": "input",
                    "dst_interface": {"type": "A"},
                    "body": {},
                    "deps": [],
                },
                {
                    "id": "B",
                    "src_interface": {"type": "B"},
                    "dst_interface": "output",
                    "body": {},
                    "deps": ["A"],
                },
            ],
        }
        self.assertEqual(v.verify_artifact(request)["refusal_code"], "interface_mismatch")


if __name__ == "__main__":
    unittest.main()
