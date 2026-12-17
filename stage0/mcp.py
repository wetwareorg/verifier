from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any

from ref import verifier
from stage0 import discovery, x402

MCP_PROTOCOL_VERSION = "2025-03-26"
MCP_CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
    "Access-Control-Allow-Headers": (
        "content-type, accept, authorization, mcp-protocol-version, "
        "mcp-session-id, payment-signature, x-payment, x-stripe-checkout-session"
    ),
    "Access-Control-Expose-Headers": "mcp-session-id, payment-required, payment-response",
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "get_verifier_offer",
        "description": (
            "Get Wetware Verifier service modes, flywheel pricing (1c/unmatched delta node, "
            "cached hits free), x402/Stripe payment details, and copy-pasteable examples."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False},
    },
    {
        "name": "gate_action",
        "description": (
            "Run deterministic pre-commit action gating over an allow-only grant lattice and "
            "exact rational bounds. Paid via x402 (_meta['x402/payment']) or Stripe checkout_session_id; "
            "refusals are free."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "request": {
                    "type": "object",
                    "description": "gate_action payload (requested, granted, policy, optional bounds).",
                },
                "checkout_session_id": {
                    "type": "string",
                    "description": "Optional paid Stripe Checkout session id (cs_...).",
                },
            },
            "required": ["request"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False},
    },
    {
        "name": "verify_artifact",
        "description": (
            "Verify multi-view artifact root coherence and a proof/constraint DAG against the "
            "server-owned content-hashed lemma cache. Bills only unmatched delta nodes; cached checks are free."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "request": {
                    "type": "object",
                    "description": "verify_artifact payload (pinned_law_sha, artifact_root, views, dag).",
                },
                "checkout_session_id": {
                    "type": "string",
                    "description": "Optional paid Stripe Checkout session id (cs_...).",
                },
            },
            "required": ["request"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False},
    },
    {
        "name": "confirm_binding",
        "description": (
            "Confirm that a cached verdict receipt still binds a held artifact digest and pinned law SHA. "
            "Flat 50 cents via x402 or Stripe."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "request": {
                    "type": "object",
                    "description": "confirm_binding payload (held_artifact_digest, pinned_law_sha, verdict_receipt).",
                },
                "checkout_session_id": {
                    "type": "string",
                    "description": "Optional paid Stripe Checkout session id (cs_...).",
                },
            },
            "required": ["request"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False},
    },
    {
        "name": "get_check_result",
        "description": "Retrieve a completed deterministic verifier result by its 64-hex job_id (free).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "job_id": {
                    "type": "string",
                    "pattern": "^[0-9a-f]{64}$",
                    "description": "64-character lowercase hex job identifier.",
                }
            },
            "required": ["job_id"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False},
    },
]


def _jsonrpc_result(req_id: Any, result: dict[str, Any]) -> tuple[int, dict[str, str], dict[str, Any]]:
    return 200, dict(MCP_CORS_HEADERS), {"jsonrpc": "2.0", "id": req_id, "result": result}


def _jsonrpc_error(
    req_id: Any, code: int, message: str, *, http_status: int = 200
) -> tuple[int, dict[str, str], dict[str, Any]]:
    return (
        http_status,
        dict(MCP_CORS_HEADERS),
        {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}},
    )


def _tool_result(
    structured: dict[str, Any],
    *,
    is_error: bool = False,
    text: str | None = None,
    meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "content": [{"type": "text", "text": text if text is not None else json.dumps(structured)}],
        "structuredContent": structured,
    }
    if is_error:
        out["isError"] = True
    if meta:
        out["_meta"] = meta
    return out


def _extract_payment_headers(
    params: Mapping[str, Any],
    arguments: Mapping[str, Any],
    http_headers: Mapping[str, str],
) -> dict[str, str]:
    forwarded: dict[str, str] = {}
    for key, value in http_headers.items():
        low = key.lower()
        if low in ("payment-signature", "x-payment", "x-stripe-checkout-session"):
            forwarded[key] = value
    meta = params.get("_meta")
    if isinstance(meta, Mapping) and "x402/payment" in meta:
        payment = meta["x402/payment"]
        if isinstance(payment, str):
            forwarded["PAYMENT-SIGNATURE"] = payment
        elif isinstance(payment, Mapping):
            forwarded["PAYMENT-SIGNATURE"] = x402.encode_b64_json(payment)
    session_id = arguments.get("checkout_session_id")
    if isinstance(session_id, str) and session_id:
        forwarded["X-Stripe-Checkout-Session"] = session_id
    return forwarded


def _call_check_mode(
    app: Any,
    mode: str,
    params: Mapping[str, Any],
    arguments: Mapping[str, Any],
    http_headers: Mapping[str, str],
) -> dict[str, Any]:
    if not isinstance(arguments.get("request"), Mapping):
        return _tool_result(
            {"error": "bad_envelope", "message": "arguments.request must be a JSON object"},
            is_error=True,
        )
    raw = verifier.canonical_json({"mode": mode, "request": dict(arguments["request"])})
    forwarded = _extract_payment_headers(params, arguments, http_headers)
    status, resp_headers, body = app.post_checks(raw, forwarded)

    if status == 202:
        job_id = body.get("job_id", "")
        check_status, _, check_body = app.get_check(job_id)
        payload: dict[str, Any] = {
            "job_id": job_id,
            "location": resp_headers.get("Location", f"/checks/{job_id}"),
        }
        if check_status == 200:
            payload["request_digest"] = check_body.get("request_digest")
            payload["result"] = check_body.get("result")
        meta: dict[str, Any] | None = None
        if "PAYMENT-RESPONSE" in resp_headers:
            decoded = x402.decode_b64_json(resp_headers["PAYMENT-RESPONSE"])
            if decoded is not None:
                meta = {"x402/payment-response": decoded}
        return _tool_result(payload, is_error=False, meta=meta)

    if status == 402:
        meta = None
        text_prefix = ""
        if "PAYMENT-REQUIRED" in resp_headers:
            decoded = x402.decode_b64_json(resp_headers["PAYMENT-REQUIRED"])
            if decoded is not None:
                meta = {"x402/payment-required": decoded}
                text_prefix = (
                    'Payment required. Sign _meta["x402/payment-required"] and retry this tool '
                    'with _meta["x402/payment"], or complete checkout_url and retry with checkout_session_id. '
                )
        return _tool_result(
            body,
            is_error=True,
            text=text_prefix + json.dumps(body),
            meta=meta,
        )

    return _tool_result(body, is_error=True)


def handle_mcp(
    app: Any,
    raw_body: bytes,
    headers: Mapping[str, str],
) -> tuple[int, dict[str, str], dict[str, Any] | None]:
    if len(raw_body) > app.config["max_body_bytes"]:
        return _jsonrpc_error(None, -32600, "request body exceeds max_body_bytes", http_status=413)
    try:
        message = json.loads(raw_body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return _jsonrpc_error(None, -32700, "Parse error", http_status=400)
    if not isinstance(message, Mapping) or message.get("jsonrpc") != "2.0":
        return _jsonrpc_error(None, -32600, "Invalid Request", http_status=400)

    req_id = message.get("id")
    method = message.get("method")
    raw_params = message.get("params")
    params: Mapping[str, Any] = raw_params if isinstance(raw_params, Mapping) else {}

    if not isinstance(method, str):
        return _jsonrpc_error(req_id, -32600, "Invalid Request", http_status=400)

    if method == "notifications/initialized" or (method.startswith("notifications/") and req_id is None):
        return 202, dict(MCP_CORS_HEADERS), None

    if method == "initialize":
        client_version = params.get("protocolVersion")
        protocol_version = (
            client_version if isinstance(client_version, str) and client_version else MCP_PROTOCOL_VERSION
        )
        return _jsonrpc_result(
            req_id,
            {
                "protocolVersion": protocol_version,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "wetware-verifier", "version": "1.0.0"},
                "instructions": (
                    "Deterministic CPU verifier for AI agents (gate_action, verify_artifact, confirm_binding). "
                    "Call get_verifier_offer first for pricing and examples. "
                    "Paid calls accept x402 v2 via _meta['x402/payment'] (USDC on Base or Solana) or Stripe checkout_session_id."
                ),
            },
        )

    if method == "ping":
        return _jsonrpc_result(req_id, {})

    if method == "tools/list":
        return _jsonrpc_result(req_id, {"tools": TOOLS})

    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments")
        if arguments is None:
            arguments = {}
        if not isinstance(name, str) or not isinstance(arguments, Mapping):
            return _jsonrpc_error(req_id, -32602, "Invalid params")

        if name == "get_verifier_offer":
            return _jsonrpc_result(req_id, _tool_result(discovery.offer(app.config)))

        if name in ("gate_action", "verify_artifact", "confirm_binding"):
            return _jsonrpc_result(
                req_id, _call_check_mode(app, name, params, arguments, headers)
            )

        if name == "get_check_result":
            job_id = arguments.get("job_id")
            if not isinstance(job_id, str) or not re.fullmatch(r"[0-9a-f]{64}", job_id):
                return _jsonrpc_result(
                    req_id,
                    _tool_result(
                        {"error": "invalid_job_id", "message": "job_id must be a 64-char hex string"},
                        is_error=True,
                    ),
                )
            status, _, body = app.get_check(job_id)
            return _jsonrpc_result(req_id, _tool_result(body, is_error=(status != 200)))

        return _jsonrpc_error(req_id, -32602, f"Unknown tool: {name}")

    return _jsonrpc_error(req_id, -32601, f"Method not found: {method}")
