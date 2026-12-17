"""Deterministic horizontal CPU verifier reference kernel (stdlib-only)."""

from __future__ import annotations

import hashlib
import json
import re
from fractions import Fraction
from typing import Any

HEX64 = re.compile(r"^[0-9a-f]{64}$")
NUMERIC_BOUND = re.compile(r"[+-]?\d+(?:\.\d+)?|[+-]?\d+/\d+", re.ASCII)

REFUSAL_CODES = frozenset(
    {
        "bad_envelope",
        "unpinned_law",
        "bad_digest",
        "view_drift",
        "grant_escalation",
        "forbidden_deny_rule",
        "unchecked_nonlinear",
        "tampered_cache",
        "cycle_in_dag",
        "resource_limit",
        "self_verdict",
        "hardware_actuation_forbidden",
        "interface_mismatch",
    }
)


def canonical_json(obj: Any) -> bytes:
    """V1: Canonical UTF-8 JSON with sorted keys and compact separators."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sha256_canonical(obj: Any) -> str:
    return hashlib.sha256(canonical_json(obj)).hexdigest()


def is_hex64(value: Any) -> bool:
    return isinstance(value, str) and bool(HEX64.fullmatch(value))


def _contains_float(value: Any) -> bool:
    if isinstance(value, float):
        return True
    if isinstance(value, dict):
        return any(_contains_float(key) or _contains_float(item) for key, item in value.items())
    if isinstance(value, (list, tuple)):
        return any(_contains_float(item) for item in value)
    return False


def _refusal(code: str, detail: str = "") -> dict[str, Any]:
    assert code in REFUSAL_CODES, f"unknown refusal code: {code}"
    return {
        "status": "refusal",
        "refusal_code": code,
        "billable": False,
        "unmatched_delta_nodes": 0,
        "detail": detail,
    }


def _to_fraction(val: Any) -> Fraction:
    if isinstance(val, int) and not isinstance(val, bool):
        return Fraction(val)
    if isinstance(val, str) and NUMERIC_BOUND.fullmatch(val):
        return Fraction(val)
    raise ValueError(
        f"exact numeric bound requires int or numeric string, got {type(val).__name__}"
    )


def evaluate_constraints(constraints: list[dict[str, Any]]) -> tuple[str | None, str | None]:
    """V3/V4: Evaluate exact linear rational bounds; refuse unchecked nonlinear constraints.

    Returns (status_kind, detail) where status_kind is:
      - None: all constraints satisfied
      - "unchecked_nonlinear": non-billable refusal
      - "refuted": billable counterexample
      - "bad_envelope": malformed constraint schema
    """
    for idx, c in enumerate(constraints):
        if not isinstance(c, dict):
            return ("bad_envelope", f"constraint[{idx}] not an object")
        kind = c.get("kind")
        if kind == "nonlinear":
            if not c.get("linear_certificate"):
                return ("unchecked_nonlinear", f"constraint[{idx}] nonlinear without linear certificate")
            continue
        if kind == "interval":
            try:
                val = _to_fraction(c["value"])
                lo = _to_fraction(c["lo"])
                hi = _to_fraction(c["hi"])
            except (KeyError, ValueError, ZeroDivisionError) as exc:
                return ("bad_envelope", f"constraint[{idx}] invalid interval: {exc}")
            if lo > hi:
                return ("bad_envelope", f"constraint[{idx}] lo > hi")
            if not (lo <= val <= hi):
                name = c.get("name", f"constraint[{idx}]")
                return ("refuted", f"{name}: {val} outside [{lo}, {hi}]")
        elif kind == "strict_margin":
            # Models wetwarehq/pharma P1/P2 style worst-case interval separation:
            # (lhs - eps) > (rhs + eps) + min_margin
            try:
                lhs = _to_fraction(c["lhs"])
                rhs = _to_fraction(c["rhs"])
                eps = _to_fraction(c.get("eps", "0"))
                min_margin = _to_fraction(c.get("min_margin", "0"))
            except (KeyError, ValueError, ZeroDivisionError) as exc:
                return ("bad_envelope", f"constraint[{idx}] invalid strict_margin: {exc}")
            worst_case = (lhs - eps) - (rhs + eps)
            if worst_case <= min_margin:
                name = c.get("name", f"constraint[{idx}]")
                return ("refuted", f"{name}: worst-case margin {worst_case} <= {min_margin}")
        else:
            return ("bad_envelope", f"constraint[{idx}] unknown kind {kind!r}")
    return (None, None)


def grant_join(left: list[str], right: list[str]) -> list[str]:
    """Allow-only distributive lattice join (union)."""
    return sorted(set(left) | set(right))


def attenuate(capabilities: list[str], policy: list[str]) -> list[str]:
    """V6: Allow-only meet attenuation (intersection); never escalates."""
    return sorted(set(capabilities) & set(policy))


def gate_action(request: dict[str, Any]) -> dict[str, Any]:
    """Mode 1 (skills/gate-action.md): Pre-commit grant-lattice & realizability gate."""
    if not isinstance(request, dict):
        return _refusal("bad_envelope", "request must be an object")
    if _contains_float(request):
        return _refusal("bad_envelope", "floating-point values are outside the JSON domain")
    if request.get("actuates_hardware") is True:
        return _refusal("hardware_actuation_forbidden", "ACT returns specifications only (procedure Ax.9)")
    if "deny" in request or "deny_rules" in request:
        return _refusal("forbidden_deny_rule", "allow-only lattice forbids non-monotone deny rules")

    for field in ("requested", "granted", "policy"):
        val = request.get(field)
        if not isinstance(val, list) or not all(isinstance(x, str) for x in val):
            return _refusal("bad_envelope", f"field {field!r} must be list[str]")

    for cap in request["requested"] + request["granted"] + request["policy"]:
        if cap.startswith("!") or cap.startswith("deny:"):
            return _refusal("forbidden_deny_rule", f"negated capability {cap!r} forbidden")

    effective = set(attenuate(request["granted"], request["policy"]))
    requested = set(request["requested"])
    if not requested.issubset(effective):
        missing = sorted(requested - effective)
        return _refusal("grant_escalation", f"requested capabilities outside attenuated grant: {missing}")

    bounds = request.get("bounds", [])
    if not isinstance(bounds, list):
        return _refusal("bad_envelope", "bounds must be a list")

    status, detail = evaluate_constraints(bounds)
    if status == "bad_envelope":
        return _refusal("bad_envelope", detail or "")
    if status == "unchecked_nonlinear":
        return _refusal("unchecked_nonlinear", detail or "")
    if status == "refuted":
        return {
            "status": "verdict",
            "verdict": "refuted",
            "billable": True,
            "unmatched_delta_nodes": 1,
            "effective_grants": sorted(effective),
            "detail": detail,
        }

    return {
        "status": "verdict",
        "verdict": "verified",
        "billable": True,
        "unmatched_delta_nodes": 1,
        "effective_grants": sorted(effective),
        "detail": "pre-commit gate cleared",
    }


def compute_artifact_root(views: list[dict[str, Any]]) -> str:
    """Compute canonical root digest R across view payloads."""
    normalized = sorted(
        (
            {
                "name": v["name"],
                "content_digest": sha256_canonical(v["payload"]),
            }
            for v in views
        ),
        key=lambda item: item["name"],
    )
    return sha256_canonical({"views": normalized})


def lemma_cache_key(
    pinned_law_sha: str,
    toolchain: str,
    node: dict[str, Any],
    dep_keys: list[str],
) -> str:
    """V7: Canonical SHA-256 cache key binding all ambient assumptions."""
    return sha256_canonical(
        {
            "pinned_law_sha": pinned_law_sha,
            "toolchain": toolchain,
            "src_interface": node["src_interface"],
            "dst_interface": node["dst_interface"],
            "body": node["body"],
            "dep_keys": sorted(dep_keys),
        }
    )


def _topo_sort(nodes: list[dict[str, Any]]) -> tuple[list[dict[str, Any]] | None, str | None]:
    by_id: dict[str, dict[str, Any]] = {}
    for n in nodes:
        if not isinstance(n, dict) or not isinstance(n.get("id"), str):
            return (None, "bad_envelope")
        if n["id"] in by_id:
            return (None, "bad_envelope")
        by_id[n["id"]] = n

    indeg: dict[str, int] = {nid: 0 for nid in by_id}
    children: dict[str, list[str]] = {nid: [] for nid in by_id}
    for nid, n in by_id.items():
        deps = n.get("deps", [])
        if not isinstance(deps, list) or not all(isinstance(d, str) for d in deps):
            return (None, "bad_envelope")
        for d in deps:
            if d not in by_id:
                return (None, "bad_envelope")
            children[d].append(nid)
            indeg[nid] += 1

    ready = sorted(nid for nid, deg in indeg.items() if deg == 0)
    order: list[dict[str, Any]] = []
    while ready:
        cur = ready.pop(0)
        order.append(by_id[cur])
        for nxt in sorted(children[cur]):
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                ready.append(nxt)
                ready.sort()

    if len(order) != len(by_id):
        return (None, "cycle_in_dag")
    return (order, None)


def make_receipt(artifact_root: str, pinned_law_sha: str, verdict: str, delta_keys: list[str]) -> dict[str, Any]:
    payload = {
        "artifact_root": artifact_root,
        "pinned_law_sha": pinned_law_sha,
        "verdict": verdict,
        "unmatched_delta_keys": sorted(delta_keys),
    }
    return {
        **payload,
        "receipt_digest": sha256_canonical(payload),
    }


def compute_binding_digest(held_artifact_digest: str, pinned_law_sha: str, receipt_digest: str) -> str:
    return sha256_canonical(
        {
            "held_artifact_digest": held_artifact_digest,
            "pinned_law_sha": pinned_law_sha,
            "receipt_digest": receipt_digest,
        }
    )


def verify_artifact(
    request: dict[str, Any],
    cache: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Mode 2 (skills/verify-artifact.md + skills/cache-lemma.md): Multi-view & DAG replay."""
    if not isinstance(request, dict):
        return _refusal("bad_envelope", "request must be an object")
    if _contains_float(request) or _contains_float(cache):
        return _refusal("bad_envelope", "floating-point values are outside the JSON domain")
    if cache is not None and not isinstance(cache, dict):
        return _refusal("bad_envelope", "cache must be an object")
    if request.get("origin_is_self_probe") is True:
        return _refusal("self_verdict", "verifier may not judge its own probe runs (popper §0)")
    if request.get("actuates_hardware") is True:
        return _refusal("hardware_actuation_forbidden", "ACT returns specifications only (procedure Ax.9)")

    pinned_law_sha = request.get("pinned_law_sha")
    if not is_hex64(pinned_law_sha):
        return _refusal("unpinned_law", "pinned_law_sha must be 64-hex sha256")

    toolchain = request.get("toolchain", "leanprover/lean4:v4.35.0")
    if not isinstance(toolchain, str) or not toolchain:
        return _refusal("bad_envelope", "toolchain must be non-empty string")

    views = request.get("views")
    if not isinstance(views, list) or not views:
        return _refusal("bad_envelope", "views must be a non-empty list")

    declared_root = request.get("artifact_root")
    if not is_hex64(declared_root):
        return _refusal("bad_digest", "artifact_root must be 64-hex sha256")

    seen_names: set[str] = set()
    for v in views:
        if not isinstance(v, dict) or not isinstance(v.get("name"), str) or "payload" not in v:
            return _refusal("bad_envelope", "each view requires name and payload")
        if v["name"] in seen_names:
            return _refusal("bad_envelope", f"duplicate view name {v['name']!r}")
        seen_names.add(v["name"])
        if v.get("declared_root") != declared_root:
            return _refusal("view_drift", f"view {v['name']!r} declared_root differs from artifact_root")
        if "content_digest" in v and v["content_digest"] != sha256_canonical(v["payload"]):
            return _refusal("bad_digest", f"view {v['name']!r} content_digest mismatch")

    recomputed_root = compute_artifact_root(views)
    if recomputed_root != declared_root:
        return _refusal("view_drift", "recomputed multi-view root does not match artifact_root")

    dag = request.get("dag", [])
    if not isinstance(dag, list):
        return _refusal("bad_envelope", "dag must be a list")

    ordered, err = _topo_sort(dag)
    if err is not None or ordered is None:
        return _refusal(err or "bad_envelope", "invalid or cyclic DAG")

    cache_store = cache if cache is not None else {}
    node_keys: dict[str, str] = {}
    cache_hits: list[str] = []
    unmatched_by_key: dict[str, dict[str, Any]] = {}

    for node in ordered:
        for req_field in ("src_interface", "dst_interface", "body"):
            if req_field not in node:
                return _refusal("bad_envelope", f"node {node['id']!r} missing {req_field}")
        for dep_id in node.get("deps", []):
            dep = next(candidate for candidate in ordered if candidate["id"] == dep_id)
            if canonical_json(dep["dst_interface"]) != canonical_json(node["src_interface"]):
                return _refusal(
                    "interface_mismatch",
                    f"node {node['id']!r} source interface does not match dependency {dep_id!r}",
                )
        dep_keys = [node_keys[d] for d in node.get("deps", [])]
        ckey = lemma_cache_key(pinned_law_sha, toolchain, node, dep_keys)
        node_keys[node["id"]] = ckey

        if ckey in cache_store:
            entry = cache_store[ckey]
            if not isinstance(entry, dict):
                return _refusal("tampered_cache", f"cache entry {ckey} malformed")
            if any(field not in entry for field in ("src_interface", "dst_interface", "body")):
                return _refusal("tampered_cache", f"cache entry {ckey} malformed")
            if any(
                field in entry and not isinstance(entry[field], str)
                for field in ("pinned_law_sha", "toolchain")
            ):
                return _refusal("tampered_cache", f"cache entry {ckey} malformed")
            if "dep_keys" in entry and (
                not isinstance(entry["dep_keys"], list)
                or not all(isinstance(dep_key, str) for dep_key in entry["dep_keys"])
            ):
                return _refusal("tampered_cache", f"cache entry {ckey} malformed")
            recheck_key = lemma_cache_key(
                entry.get("pinned_law_sha", ""),
                entry.get("toolchain", ""),
                entry,
                entry.get("dep_keys", []),
            )
            if recheck_key != ckey or entry.get("verdict") != "verified":
                return _refusal("tampered_cache", f"cache entry {ckey} failed integrity audit")
            cache_hits.append(ckey)
        else:
            # V9: Deduplicate shared unmatched sub-lemmas in diamond DAGs by cache_key
            if ckey not in unmatched_by_key:
                unmatched_by_key[ckey] = node

    # Execute checks ONLY on deduplicated unmatched delta
    delta_keys = list(unmatched_by_key.keys())
    for ckey in delta_keys:
        node = unmatched_by_key[ckey]
        constraints = node.get("constraints", [])
        if not isinstance(constraints, list):
            return _refusal("bad_envelope", f"node {node['id']!r} constraints must be a list")
        status, detail = evaluate_constraints(constraints)
        if status == "bad_envelope":
            return _refusal("bad_envelope", detail or "")
        if status == "unchecked_nonlinear":
            return _refusal("unchecked_nonlinear", detail or "")
        if status == "refuted":
            receipt = make_receipt(declared_root, pinned_law_sha, "refuted", delta_keys)
            return {
                "status": "verdict",
                "verdict": "refuted",
                "billable": True,
                "cache_hits": len(cache_hits),
                "unmatched_delta_nodes": len(delta_keys),
                "receipt": receipt,
                "binding_digest": compute_binding_digest(declared_root, pinned_law_sha, receipt["receipt_digest"]),
                "counterexample_node": node["id"],
                "detail": detail,
            }

    receipt = make_receipt(declared_root, pinned_law_sha, "verified", delta_keys)
    return {
        "status": "verdict",
        "verdict": "verified",
        "billable": True,
        "cache_hits": len(cache_hits),
        "unmatched_delta_nodes": len(delta_keys),
        "receipt": receipt,
        "binding_digest": compute_binding_digest(declared_root, pinned_law_sha, receipt["receipt_digest"]),
        "detail": "all unmatched delta nodes verified under pinned laws",
    }


def confirm_binding(request: dict[str, Any]) -> dict[str, Any]:
    """Mode 3 (skills/confirm-binding.md): Confirm cached verdict still binds held artifact."""
    if not isinstance(request, dict):
        return _refusal("bad_envelope", "request must be an object")
    if _contains_float(request):
        return _refusal("bad_envelope", "floating-point values are outside the JSON domain")
    held = request.get("held_artifact_digest")
    law = request.get("pinned_law_sha")
    receipt = request.get("verdict_receipt")
    if not is_hex64(held) or not is_hex64(law) or not isinstance(receipt, dict):
        return _refusal("bad_digest", "held_artifact_digest, pinned_law_sha, and verdict_receipt required")

    for k in ("artifact_root", "pinned_law_sha", "verdict", "unmatched_delta_keys", "receipt_digest"):
        if k not in receipt:
            return _refusal("bad_envelope", f"receipt missing {k}")
    if not isinstance(receipt["unmatched_delta_keys"], list) or not all(
        isinstance(key, str) for key in receipt["unmatched_delta_keys"]
    ):
        return _refusal("bad_envelope", "receipt unmatched_delta_keys must be list[str]")

    expected_receipt_digest = sha256_canonical(
        {
            "artifact_root": receipt["artifact_root"],
            "pinned_law_sha": receipt["pinned_law_sha"],
            "verdict": receipt["verdict"],
            "unmatched_delta_keys": sorted(receipt["unmatched_delta_keys"]),
        }
    )
    if receipt["receipt_digest"] != expected_receipt_digest:
        return _refusal("bad_digest", "receipt_digest mismatch")
    if receipt["artifact_root"] != held or receipt["pinned_law_sha"] != law:
        return _refusal("bad_digest", "verdict receipt does not bind held artifact and pinned law")

    binding_digest = compute_binding_digest(held, law, expected_receipt_digest)
    expected_binding = request.get("expected_binding_digest")
    if expected_binding is not None and expected_binding != binding_digest:
        return _refusal("bad_digest", "expected_binding_digest mismatch")

    return {
        "status": "bound",
        "bound": True,
        "verdict": receipt["verdict"],
        "binding_digest": binding_digest,
    }
