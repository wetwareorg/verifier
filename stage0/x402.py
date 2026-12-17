from __future__ import annotations

import base64
import json
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from typing import Any

from ref import verifier

USDC_ATOMIC_PER_CENT = 10_000


class X402FacilitatorError(Exception):
    pass


def cents_to_usdc_atomic(cents: int) -> str:
    if isinstance(cents, bool) or not isinstance(cents, int) or cents < 0:
        raise ValueError("cents must be a non-negative integer")
    return str(cents * USDC_ATOMIC_PER_CENT)


def encode_b64_json(payload: Mapping[str, Any]) -> str:
    raw = verifier.canonical_json(dict(payload))
    return base64.b64encode(raw).decode("ascii")


def decode_b64_json(value: str) -> dict[str, Any] | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        raw = base64.b64decode(value.encode("ascii"), validate=True)
        parsed = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    return parsed if isinstance(parsed, dict) else None


class X402FacilitatorClient:
    def __init__(self, facilitator_url: str, *, timeout: float = 10.0):
        self.facilitator_url = facilitator_url.rstrip("/")
        self.timeout = timeout
        self._supported_cache: dict[str, Any] | None = None

    def _request(self, path: str, *, payload: Mapping[str, Any] | None = None) -> dict[str, Any]:
        data: bytes | None = None
        headers = {"Accept": "application/json"}
        if payload is not None:
            data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(
            f"{self.facilitator_url}{path}",
            data=data,
            headers=headers,
            method="POST" if data is not None else "GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                body = json.loads(response.read())
        except (
            urllib.error.HTTPError,
            urllib.error.URLError,
            TimeoutError,
            OSError,
            json.JSONDecodeError,
            UnicodeDecodeError,
        ) as exc:
            raise X402FacilitatorError(f"x402 facilitator {path} failed") from exc
        if not isinstance(body, dict):
            raise X402FacilitatorError("x402 facilitator returned a non-object JSON payload")
        return body

    def supported(self) -> dict[str, Any]:
        if self._supported_cache is None:
            self._supported_cache = self._request("/supported")
        return self._supported_cache

    def fee_payer_for(self, network: str) -> str | None:
        try:
            data = self.supported()
        except X402FacilitatorError:
            return None
        kinds = data.get("kinds")
        if not isinstance(kinds, list):
            return None
        for kind in kinds:
            if not isinstance(kind, Mapping):
                continue
            if (
                kind.get("x402Version") == 2
                and kind.get("scheme") == "exact"
                and kind.get("network") == network
            ):
                extra = kind.get("extra")
                if isinstance(extra, Mapping):
                    fee_payer = extra.get("feePayer")
                    if isinstance(fee_payer, str) and fee_payer:
                        return fee_payer
        return None

    def verify(
        self,
        payment_payload: Mapping[str, Any],
        payment_requirements: Mapping[str, Any],
    ) -> dict[str, Any]:
        return self._request(
            "/verify",
            payload={
                "x402Version": 2,
                "paymentPayload": dict(payment_payload),
                "paymentRequirements": dict(payment_requirements),
            },
        )

    def settle(
        self,
        payment_payload: Mapping[str, Any],
        payment_requirements: Mapping[str, Any],
    ) -> dict[str, Any]:
        return self._request(
            "/settle",
            payload={
                "x402Version": 2,
                "paymentPayload": dict(payment_payload),
                "paymentRequirements": dict(payment_requirements),
            },
        )


def bazaar_extension(
    example_input: Mapping[str, Any],
    input_schema: Mapping[str, Any],
    example_output: Mapping[str, Any],
) -> dict[str, Any]:
    return {
        "info": {
            "input": {
                "type": "http",
                "method": "POST",
                "bodyType": "json",
                "body": dict(example_input),
            },
            "output": {
                "type": "json",
                "example": dict(example_output),
            },
        },
        "schema": {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "type": "object",
            "properties": {
                "input": {
                    "type": "object",
                    "properties": {
                        "type": {"type": "string", "const": "http"},
                        "method": {"type": "string", "const": "POST"},
                        "bodyType": {"type": "string", "const": "json"},
                        "body": dict(input_schema),
                    },
                    "required": ["type", "method", "bodyType", "body"],
                },
                "output": {
                    "type": "object",
                    "properties": {
                        "type": {"type": "string", "const": "json"},
                        "example": {"type": "object"},
                    },
                    "required": ["type"],
                },
            },
            "required": ["input"],
        },
    }


def build_payment_requirements(
    x402_config: Mapping[str, Any],
    amount_cents: int,
    *,
    resource_url: str,
    description: str,
    fee_payer_lookup: Callable[[str], str | None] | None = None,
    bazaar: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    version = x402_config.get("version", 2)
    scheme = x402_config.get("scheme", "exact")
    max_timeout = int(x402_config.get("max_timeout_seconds", 300))
    atomic = cents_to_usdc_atomic(amount_cents)
    accepts: list[dict[str, Any]] = []
    for net in x402_config.get("networks", []):
        if not isinstance(net, Mapping):
            continue
        network = net.get("network")
        asset = net.get("asset")
        pay_to = net.get("pay_to")
        if not (isinstance(network, str) and isinstance(asset, str) and isinstance(pay_to, str)):
            continue
        extra: dict[str, Any] = {}
        if isinstance(net.get("extra"), Mapping):
            extra.update(net["extra"])
        if network.startswith("solana:") and "feePayer" not in extra:
            fee_payer = fee_payer_lookup(network) if fee_payer_lookup is not None else None
            if not fee_payer:
                continue
            extra["feePayer"] = fee_payer
        entry: dict[str, Any] = {
            "scheme": scheme,
            "network": network,
            "amount": atomic,
            "asset": asset,
            "payTo": pay_to,
            "maxTimeoutSeconds": max_timeout,
        }
        if extra:
            entry["extra"] = extra
        accepts.append(entry)

    result: dict[str, Any] = {
        "x402Version": version,
        "error": "Payment required",
        "resource": {
            "url": resource_url,
            "description": description,
            "mimeType": "application/json",
        },
        "accepts": accepts,
    }
    if bazaar is not None:
        result["extensions"] = {"bazaar": dict(bazaar)}
    return result


def match_requirement(
    payment_payload: Mapping[str, Any],
    accepts: list[dict[str, Any]],
) -> dict[str, Any] | None:
    if payment_payload.get("x402Version") != 2:
        return None
    accepted = payment_payload.get("accepted")
    if not isinstance(accepted, Mapping):
        return None
    for req in accepts:
        if (
            accepted.get("scheme") == req["scheme"]
            and accepted.get("network") == req["network"]
            and accepted.get("asset") == req["asset"]
            and accepted.get("payTo") == req["payTo"]
            and accepted.get("amount") == req["amount"]
        ):
            return req
    return None
