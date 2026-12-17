from __future__ import annotations

from collections.abc import Mapping
from typing import Any

REPO_URL = "https://github.com/wetwareorg/verifier"
DEFAULT_ORIGIN = "https://getwetware.xyz"

GATE_ACTION_EXAMPLE: dict[str, Any] = {
    "mode": "gate_action",
    "request": {
        "requested": ["checkout:merchant"],
        "granted": ["checkout:merchant", "read:ledger"],
        "policy": ["checkout:merchant"],
        "bounds": [
            {
                "kind": "interval",
                "name": "per_purchase_usd",
                "value": "45",
                "lo": "0",
                "hi": "100",
            }
        ],
    },
}

VERIFY_ARTIFACT_EXAMPLE: dict[str, Any] = {
    "mode": "verify_artifact",
    "request": {
        "pinned_law_sha": "f981ce9497c45d74c8c105cffb67619dd912df2068c6169e6fdfe1a075cad62a",
        "artifact_root": "8dcb5b295169417776b2b02abf7f623f6a6593a9876a8528aefa70c48ddfbed5",
        "views": [
            {
                "name": "panel.csv",
                "payload": {"ALDH1A1": "0.259", "GBA1": "0.170", "FEN1": "0.132"},
                "declared_root": "8dcb5b295169417776b2b02abf7f623f6a6593a9876a8528aefa70c48ddfbed5",
                "content_digest": "b33421532653bf7970c9918f2f66713af7a1c995d453c39db2e5299c67df7ac8",
            },
            {
                "name": "SPEC.md",
                "payload": {"accession": "P39748", "mem": "0.055"},
                "declared_root": "8dcb5b295169417776b2b02abf7f623f6a6593a9876a8528aefa70c48ddfbed5",
                "content_digest": "3f7fb79aceeaab062de4549f8c7e6542bbe1999a16408ffe133c0e5f7f4c39aa",
            },
        ],
        "dag": [
            {
                "id": "N1",
                "src_interface": "panel",
                "dst_interface": "ranked_targets",
                "body": {"rule": "pharma_p1_p2"},
                "deps": [],
                "constraints": [
                    {
                        "kind": "strict_margin",
                        "name": "P1_ALDH1_vs_GBA1",
                        "lhs": "0.259",
                        "rhs": "0.170",
                        "eps": "0.0005",
                        "min_margin": "0",
                    }
                ],
            }
        ],
    },
}

CONFIRM_BINDING_EXAMPLE: dict[str, Any] = {
    "mode": "confirm_binding",
    "request": {
        "held_artifact_digest": "8dcb5b295169417776b2b02abf7f623f6a6593a9876a8528aefa70c48ddfbed5",
        "pinned_law_sha": "f981ce9497c45d74c8c105cffb67619dd912df2068c6169e6fdfe1a075cad62a",
        "verdict_receipt": {
            "artifact_root": "8dcb5b295169417776b2b02abf7f623f6a6593a9876a8528aefa70c48ddfbed5",
            "pinned_law_sha": "f981ce9497c45d74c8c105cffb67619dd912df2068c6169e6fdfe1a075cad62a",
            "verdict": "verified",
            "unmatched_delta_keys": [
                "0a4c8f32a1846b6795439aac65ba5271af3332c9d8a4b73eb4820d4e027a7f2e"
            ],
            "receipt_digest": "4db050fa2ab9656276d7e1f896c1f339b713a0be37ad84eb72ffd9c4e67b21ed",
        },
    },
}

CHECK_REQUEST_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "mode": {
            "type": "string",
            "enum": ["gate_action", "verify_artifact", "confirm_binding"],
            "description": "Deterministic verifier mode.",
        },
        "request": {
            "type": "object",
            "description": "Mode-specific canonical JSON payload (integers/rational strings only, no floats).",
        },
    },
    "required": ["mode", "request"],
    "additionalProperties": False,
}

CHECK_ACCEPTED_EXAMPLE: dict[str, Any] = {
    "job_id": "15041c5214e6baf54fc14672751981170c5c178fe9fd77d7a8930aadb9743146",
}


def public_origin(config: Mapping[str, Any]) -> str:
    value = config.get("public_origin")
    if isinstance(value, str) and value.startswith("http"):
        return value.rstrip("/")
    return DEFAULT_ORIGIN


def _x402_summary(config: Mapping[str, Any], origin: str) -> dict[str, Any] | None:
    x402_cfg = config.get("x402")
    if not isinstance(x402_cfg, Mapping):
        return None
    networks = []
    for net in x402_cfg.get("networks", []):
        if isinstance(net, Mapping):
            networks.append(
                {
                    "network": net.get("network"),
                    "asset": net.get("asset_name", "USDC"),
                    "asset_address": net.get("asset"),
                    "payTo": net.get("pay_to"),
                }
            )
    return {
        "version": x402_cfg.get("version", 2),
        "scheme": x402_cfg.get("scheme", "exact"),
        "facilitator": x402_cfg.get("facilitator_url"),
        "networks": networks,
        "endpoint": f"POST {origin}/checks",
        "header_challenge": "PAYMENT-REQUIRED",
        "header_retry": "PAYMENT-SIGNATURE",
        "header_receipt": "PAYMENT-RESPONSE",
    }


def offer(config: Mapping[str, Any]) -> dict[str, Any]:
    origin = public_origin(config)
    price = config.get("price_cents_per_delta_node")
    min_charge = config.get("min_charge_cents", 50)
    binding_cents = config.get("confirm_binding_cents", 50)
    below_min = config.get("below_stripe_minimum", "waive")
    payment: dict[str, Any] = {
        "stripe_checkout": {
            "provider": "Stripe Checkout",
            "endpoint": f"POST {origin}/checks",
            "retry_header": "X-Stripe-Checkout-Session",
            "note": "Returns checkout_url on HTTP 402; a human opens it and pays by card, then retries POST /checks with X-Stripe-Checkout-Session.",
        }
    }
    x402_info = _x402_summary(config, origin)
    if x402_info is not None:
        payment = {"x402": x402_info, **payment}

    return {
        "service": "wetware verifier",
        "schema_version": "verifier/1",
        "description": (
            "Horizontal deterministic CPU verifier for agents. Checks allow-only grant lattices, "
            "multi-view artifact coherence, exact rational bounds, content-hashed proof-delta reuse, "
            "and verdict-to-artifact binding. Returns verified, refuted (both billable), or a free 422 refusal."
        ),
        "docs": {
            "agents": f"{origin}/checks/bot.txt",
            "openapi": f"{origin}/checks/openapi.json",
            "mcp": f"{origin}/checks/mcp",
            "x402": f"{origin}/checks/.well-known/x402",
            "repository": REPO_URL,
        },
        "modes": {
            "gate_action": "Pre-commit action gate over allow-only grant lattice and exact rational bounds (1 delta node).",
            "verify_artifact": "Multi-view root coherence + DAG lemma verification against the server-owned content-hashed cache; bills only unmatched delta nodes.",
            "confirm_binding": "Confirm a cached verdict receipt still binds a held artifact digest and pinned law SHA.",
        },
        "pricing": {
            "currency": str(config.get("currency", "usd")).upper(),
            "unit": "unmatched_delta_nodes",
            "price_cents_per_delta_node": price,
            "first_buyer_min_charge_cents": min_charge,
            "confirm_binding_cents": binding_cents,
            "below_minimum_on_cache_hit": below_min,
            "fully_cached_cents": 0,
            "refusal_cents": 0,
            "billable_verdicts": ["verified", "refuted"],
            "note": (
                "First buyer funds new lemmas (min 50 cents). Repeat buyers pay only unmatched remainder "
                "(1 cent/node; 0 cents if fully cached; 1-49 node remainders waived while below_stripe_minimum=waive). "
                "Refuted verdicts are billable early falsification; 422 refusals are always free."
            ),
        },
        "limits": {
            "max_body_bytes": config.get("max_body_bytes", 1_048_576),
            "max_wall_seconds": config.get("max_wall_seconds", 30),
            "max_rss_mb": config.get("max_rss_mb", 1024),
            "cpu_only": True,
        },
        "payment": payment,
        "endpoints": {
            "offer": {"method": "GET", "url": f"{origin}/checks"},
            "submit": {"method": "POST", "url": f"{origin}/checks"},
            "result": {"method": "GET", "url": f"{origin}/checks/{{job_id}}"},
            "openapi": {"method": "GET", "url": f"{origin}/checks/openapi.json"},
            "instructions": {"method": "GET", "url": f"{origin}/checks/bot.txt"},
            "mcp": {"method": "POST", "url": f"{origin}/checks/mcp", "transport": "streamable-http"},
        },
        "examples": {
            "gate_action": GATE_ACTION_EXAMPLE,
            "verify_artifact": VERIFY_ARTIFACT_EXAMPLE,
            "confirm_binding": CONFIRM_BINDING_EXAMPLE,
        },
    }


def openapi(config: Mapping[str, Any]) -> dict[str, Any]:
    origin = public_origin(config)
    min_charge = int(config.get("min_charge_cents", 50))
    guidance = (
        f"1. Inspect modes and examples with GET {origin}/checks. "
        f"2. Submit POST {origin}/checks with JSON {{\"mode\": \"gate_action\"|\"verify_artifact\"|\"confirm_binding\", \"request\": {{...}}}}. "
        "Malformed or refused payloads return 422 for free. Fully cached or waived checks return 202 immediately. "
        "3. On HTTP 402, either sign the x402 v2 PAYMENT-REQUIRED header (USDC on Base or Solana via PayAI) and retry POST /checks with PAYMENT-SIGNATURE, "
        "or send checkout_url to a human and retry with X-Stripe-Checkout-Session. "
        f"4. Poll GET {origin}/checks/{{job_id}} (from Location header) for the deterministic verdict. "
        f"Unauthenticated Streamable HTTP MCP: {origin}/checks/mcp."
    )
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "wetware verifier — deterministic CPU verification API",
            "version": "1.0.0",
            "description": (
                "Deterministic CPU verifier for autonomous agents: pre-commit allow-only grant gating, "
                "multi-view artifact coherence + content-hashed proof-delta reuse, and verdict binding confirmation. "
                "Pay autonomously with x402 v2 (USDC on Base or Solana) or by card via Stripe Checkout."
            ),
            "contact": {"email": "hellowetware@gmail.com", "url": REPO_URL},
            "x-guidance": guidance,
        },
        "servers": [{"url": origin}],
        "paths": {
            "/checks": {
                "get": {
                    "operationId": "get_verifier_offer",
                    "summary": "Get verifier modes, pricing, payment rails, and request examples",
                    "security": [],
                    "responses": {
                        "200": {
                            "description": "Machine-readable verifier offer (JSON by default, Markdown if Accept: text/markdown).",
                            "content": {
                                "application/json": {
                                    "schema": {"type": "object"},
                                    "example": offer(config),
                                }
                            },
                        }
                    },
                },
                "post": {
                    "operationId": "submit_check",
                    "summary": "Submit a deterministic CPU verification check (x402 v2 or Stripe Checkout)",
                    "x-payment-info": {
                        "price": {
                            "mode": "dynamic",
                            "currency": "USD",
                            "minAmount": f"{min_charge / 100:.6f}",
                        },
                        "protocols": [{"x402": {}}, {"stripe_checkout": {}}],
                    },
                    "parameters": [
                        {
                            "name": "PAYMENT-SIGNATURE",
                            "in": "header",
                            "required": False,
                            "description": "Base64-encoded x402 v2 PaymentPayload signed against PAYMENT-REQUIRED.",
                            "schema": {"type": "string"},
                        },
                        {
                            "name": "X-Stripe-Checkout-Session",
                            "in": "header",
                            "required": False,
                            "description": "Paid Stripe Checkout session id (cs_live_... or cs_test_...).",
                            "schema": {"type": "string"},
                        },
                    ],
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": CHECK_REQUEST_SCHEMA,
                                "example": GATE_ACTION_EXAMPLE,
                            }
                        },
                    },
                    "responses": {
                        "202": {
                            "description": "Check accepted and stored (free/cached/waived, or settled via x402 / Stripe).",
                            "headers": {
                                "Location": {
                                    "description": "Relative URL of the completed check result (/checks/{job_id}).",
                                    "schema": {"type": "string"},
                                },
                                "PAYMENT-RESPONSE": {
                                    "description": "Base64-encoded x402 v2 settlement response when settled via x402.",
                                    "schema": {"type": "string"},
                                },
                            },
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "type": "object",
                                        "properties": {"job_id": {"type": "string"}},
                                        "required": ["job_id"],
                                    },
                                    "example": CHECK_ACCEPTED_EXAMPLE,
                                }
                            },
                        },
                        "402": {
                            "description": "Payment required. Pay autonomously with x402 (PAYMENT-REQUIRED header) or card (checkout_url).",
                            "headers": {
                                "PAYMENT-REQUIRED": {
                                    "description": "Base64-encoded x402 v2 PaymentRequirements (Base + Solana USDC, Bazaar extension).",
                                    "schema": {"type": "string"},
                                }
                            },
                            "content": {"application/json": {"schema": {"type": "object"}}},
                        },
                        "409": {
                            "description": "Checkout session or x402 payment already bound to a different request digest.",
                            "content": {"application/json": {"schema": {"type": "object"}}},
                        },
                        "413": {
                            "description": "Request body exceeds max_body_bytes.",
                            "content": {"application/json": {"schema": {"type": "object"}}},
                        },
                        "422": {
                            "description": "Free pre-execution refusal (bad_envelope, view_drift, grant_escalation, etc.).",
                            "content": {"application/json": {"schema": {"type": "object"}}},
                        },
                    },
                },
            },
            "/checks/{job_id}": {
                "get": {
                    "operationId": "get_check_result",
                    "summary": "Fetch a completed deterministic check result",
                    "security": [],
                    "parameters": [
                        {
                            "name": "job_id",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
                        }
                    ],
                    "responses": {
                        "200": {
                            "description": "Stored request_digest and deterministic verifier result.",
                            "content": {"application/json": {"schema": {"type": "object"}}},
                        },
                        "404": {
                            "description": "Check not found.",
                            "content": {"application/json": {"schema": {"type": "object"}}},
                        },
                    },
                }
            },
            "/checks/openapi.json": {
                "get": {
                    "operationId": "get_verifier_openapi",
                    "summary": "OpenAPI 3.1 contract for the verifier API",
                    "security": [],
                    "responses": {"200": {"description": "OpenAPI 3.1 document."}},
                }
            },
            "/checks/bot.txt": {
                "get": {
                    "operationId": "get_verifier_instructions",
                    "summary": "Plain-text instructions for AI agents",
                    "security": [],
                    "responses": {"200": {"description": "Plain-text agent instructions."}},
                }
            },
            "/checks/mcp": {
                "post": {
                    "operationId": "verifier_mcp",
                    "summary": "Unauthenticated Streamable HTTP MCP endpoint (JSON-RPC 2.0)",
                    "security": [],
                    "responses": {"200": {"description": "MCP JSON-RPC 2.0 response."}},
                }
            },
        },
    }


def well_known_x402(config: Mapping[str, Any]) -> dict[str, Any]:
    origin = public_origin(config)
    x402_info = _x402_summary(config, origin) or {}
    return {
        "x402Version": x402_info.get("version", 2),
        "provider": {"name": "wetware", "url": origin, "repository": REPO_URL},
        "resources": [
            {
                "url": f"{origin}/checks",
                "method": "POST",
                "type": "http",
                "description": "Deterministic CPU verification check (gate_action, verify_artifact, confirm_binding). 1 cent per unmatched delta node (50 cent first-buyer minimum; cached hits free).",
                "openapi": f"{origin}/checks/openapi.json",
                "scheme": x402_info.get("scheme", "exact"),
                "facilitator": x402_info.get("facilitator"),
                "networks": x402_info.get("networks", []),
            },
            {
                "url": f"{origin}/checks/mcp",
                "method": "POST",
                "type": "mcp",
                "description": "Streamable HTTP MCP server for Wetware Verifier (tools: get_verifier_offer, gate_action, verify_artifact, confirm_binding, get_check_result).",
            },
        ],
    }


def bot_txt(config: Mapping[str, Any]) -> str:
    origin = public_origin(config)
    price = config.get("price_cents_per_delta_node", 1)
    min_charge = config.get("min_charge_cents", 50)
    binding_cents = config.get("confirm_binding_cents", 50)
    return f"""# wetware verifier

Deterministic CPU verifier for AI agents. Formal consistency, allow-only grant gating,
multi-view artifact coherence, exact rational bounds, content-hashed proof-delta reuse,
and verdict-to-artifact binding confirmation.

Base URL: {origin}/checks
Offer JSON: GET {origin}/checks
OpenAPI 3.1: GET {origin}/checks/openapi.json
MCP (Streamable HTTP): POST {origin}/checks/mcp
x402 discovery: GET {origin}/checks/.well-known/x402
Source & Lean 4 contract: {REPO_URL}

## Pricing (flywheel)
- Unit: unmatched_delta_nodes ({price} cent USD per unmatched node)
- First buyer (no cache hits): max(nodes * {price}c, {min_charge}c)
- Repeat buyer (cache hits): unmatched_remainder * {price}c (fully cached = free; 1-49c remainders waived)
- confirm_binding: flat {binding_cents}c
- Both `verified` and `refuted` are billable; 422 refusals are always free.

## 1. Submit a check (HTTP)

POST {origin}/checks
Content-Type: application/json

Example (gate_action):
{{"mode":"gate_action","request":{{"requested":["checkout:merchant"],"granted":["checkout:merchant","read:ledger"],"policy":["checkout:merchant"],"bounds":[{{"kind":"interval","name":"per_purchase_usd","value":"45","lo":"0","hi":"100"}}]}}}}

Note: all numeric bounds must be integers or exact decimal/rational strings (floats are refused as bad_envelope).

## 2. Pay autonomously with x402 v2 (USDC on Base or Solana)

First POST returns HTTP 402 with a `PAYMENT-REQUIRED` header (Base64 x402 v2 JSON,
`exact` scheme, USDC on Base `eip155:8453` or Solana `solana:5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp`,
settled by PayAI). Sign one accepted requirement and retry the identical POST body with:

  PAYMENT-SIGNATURE: <base64 PaymentPayload>

On success you receive HTTP 202, `Location: /checks/<job_id>`, `PAYMENT-RESPONSE` header,
and `{{"job_id":"<64-hex>"}}`. Then fetch the deterministic result:

  GET {origin}/checks/<job_id>

## 2b. Or pay by card (Stripe Checkout)

The same HTTP 402 JSON body includes `checkout_url` and `checkout_session_id`.
Open `checkout_url` to pay by card, then retry the identical POST body with:

  X-Stripe-Checkout-Session: cs_...

## 3. Or call via MCP (Streamable HTTP)

Endpoint: {origin}/checks/mcp (unauthenticated JSON-RPC 2.0)
Tools: get_verifier_offer, gate_action, verify_artifact, confirm_binding, get_check_result.
Unpaid paid-tool calls return `_meta["x402/payment-required"]`; retry with `_meta["x402/payment"]`.
"""
