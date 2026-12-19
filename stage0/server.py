from __future__ import annotations

import base64
import json
import math
import os
import re
import resource
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ref import verifier
from stage0 import discovery, mcp, x402

MODES = frozenset({"gate_action", "verify_artifact", "confirm_binding"})
SESSION_ID = re.compile(r"cs_(?:test|live)_[A-Za-z0-9]+\Z")
STRIPE_API = "https://api.stripe.com/v1"


def load_config() -> dict[str, Any]:
    return json.loads((ROOT / "verifier.json").read_text(encoding="utf-8"))["stage0"]


def request_digest(body: dict[str, Any]) -> str:
    return verifier.sha256_canonical(
        {"mode": body.get("mode"), "request": body.get("request")}
    )


def lemma_entries(request: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(request, dict):
        return {}
    try:
        ordered, error = verifier._topo_sort(request.get("dag", []))
        if error is not None or ordered is None:
            return {}
        pinned_law_sha = request.get("pinned_law_sha")
        toolchain = request.get("toolchain", "leanprover/lean4:v4.35.0")
        node_keys: dict[str, str] = {}
        entries: dict[str, dict[str, Any]] = {}
        for node in ordered:
            dep_keys = [node_keys[dep_id] for dep_id in node.get("deps", [])]
            cache_key = verifier.lemma_cache_key(
                pinned_law_sha, toolchain, node, dep_keys
            )
            entry = {
                "src_interface": node["src_interface"],
                "dst_interface": node["dst_interface"],
                "body": node["body"],
                "pinned_law_sha": pinned_law_sha,
                "toolchain": toolchain,
                "dep_keys": dep_keys,
                "verdict": "verified",
            }
            entries[cache_key] = entry
            node_keys[node["id"]] = cache_key
        return entries
    except (AttributeError, KeyError, TypeError, ValueError):
        return {}


def _set_resource_limits(rss_mb: int, wall_seconds: float) -> None:
    address_space = int(rss_mb) * 1024 * 1024
    cpu_seconds = max(1, math.ceil(wall_seconds))
    resource.setrlimit(resource.RLIMIT_AS, (address_space, address_space))
    resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))


def run_check(body: dict[str, Any], *, wall_seconds: float, rss_mb: int) -> dict[str, Any]:
    try:
        process = subprocess.run(
            [sys.executable, "-m", "stage0.worker"],
            input=verifier.canonical_json(body),
            capture_output=True,
            timeout=wall_seconds,
            cwd=ROOT,
            preexec_fn=lambda: _set_resource_limits(rss_mb, wall_seconds),
            check=False,
        )
    except (OSError, subprocess.SubprocessError, ValueError):
        return verifier._refusal("resource_limit", "worker could not complete within its limits")
    if process.returncode != 0:
        return verifier._refusal("resource_limit", "worker exited unsuccessfully")
    try:
        result = json.loads(process.stdout)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return verifier._refusal("resource_limit", "worker returned invalid output")
    if not isinstance(result, dict):
        return verifier._refusal("resource_limit", "worker returned invalid output")
    return result


class StripeAPIError(Exception):
    pass


class StripeSessionMissing(StripeAPIError):
    pass


class StripeClient:
    def __init__(self, secret_key: str, api_version: str):
        self.secret_key = secret_key
        self.api_version = api_version

    def _request(
        self,
        path: str,
        *,
        data: bytes | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        token = base64.b64encode(f"{self.secret_key}:".encode("utf-8")).decode("ascii")
        headers = {
            "Authorization": f"Basic {token}",
            "Stripe-Version": self.api_version,
        }
        if data is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        if idempotency_key is not None:
            headers["Idempotency-Key"] = idempotency_key
        request = urllib.request.Request(
            f"{STRIPE_API}{path}",
            data=data,
            headers=headers,
            method="POST" if data is not None else "GET",
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                payload = json.loads(response.read())
        except urllib.error.HTTPError as exc:
            try:
                error_payload = json.loads(exc.read())
            except Exception:
                error_payload = None
            stripe_error = (
                error_payload.get("error")
                if isinstance(error_payload, dict)
                else None
            )
            if (
                exc.code == 404
                and isinstance(stripe_error, dict)
                and stripe_error.get("code") == "resource_missing"
            ):
                raise StripeSessionMissing("Stripe session not found") from exc
            raise StripeAPIError("Stripe request failed") from exc
        except (
            urllib.error.URLError,
            TimeoutError,
            OSError,
            json.JSONDecodeError,
            UnicodeDecodeError,
        ) as exc:
            raise StripeAPIError("Stripe request failed") from exc
        if not isinstance(payload, dict):
            raise StripeAPIError("Stripe returned an invalid response")
        return payload

    def create_session(
        self,
        request_digest_value: str,
        nodes: int,
        amount_cents: int,
        currency: str,
        success_url: str,
    ) -> tuple[str, str]:
        fields = {
            "mode": "payment",
            "line_items[0][quantity]": "1",
            "line_items[0][price_data][currency]": currency,
            "line_items[0][price_data][unit_amount]": str(amount_cents),
            "line_items[0][price_data][product_data][name]": "verifier check",
            "success_url": success_url,
            "client_reference_id": request_digest_value,
            "metadata[request_digest]": request_digest_value,
            "metadata[unmatched_delta_nodes]": str(nodes),
            "metadata[amount_cents]": str(amount_cents),
        }
        payload = self._request(
            "/checkout/sessions",
            data=urllib.parse.urlencode(fields).encode("ascii"),
            idempotency_key=request_digest_value,
        )
        session_id = payload.get("id")
        checkout_url = payload.get("url")
        if not isinstance(session_id, str) or not isinstance(checkout_url, str):
            raise StripeAPIError("Stripe returned an invalid checkout session")
        return session_id, checkout_url

    def retrieve_session(self, session_id: str) -> dict[str, Any]:
        if not SESSION_ID.fullmatch(session_id):
            raise ValueError("bad_session_id")
        return self._request(f"/checkout/sessions/{urllib.parse.quote(session_id, safe='')}")


class Stage0App:
    def __init__(
        self,
        store: Any,
        stripe: Any,
        config: dict[str, Any],
        lemmas: Any | None = None,
        facilitator: Any | None = None,
    ):
        self.store = store
        self.stripe = stripe
        self.config = config
        self.lemmas = lemmas if lemmas is not None else {}
        self.facilitator = facilitator

    def _x402_requirements(self, amount_cents: int) -> dict[str, Any] | None:
        x402_cfg = self.config.get("x402")
        if not isinstance(x402_cfg, Mapping):
            return None
        origin = discovery.public_origin(self.config)
        fee_lookup = (
            self.facilitator.fee_payer_for
            if self.facilitator is not None and hasattr(self.facilitator, "fee_payer_for")
            else None
        )
        bazaar = x402.bazaar_extension(
            discovery.GATE_ACTION_EXAMPLE,
            discovery.CHECK_REQUEST_SCHEMA,
            discovery.CHECK_ACCEPTED_EXAMPLE,
        )
        return x402.build_payment_requirements(
            x402_cfg,
            amount_cents,
            resource_url=f"{origin}/checks",
            description="Deterministic CPU verification check (gate_action, verify_artifact, confirm_binding).",
            fee_payer_lookup=fee_lookup,
            bazaar=bazaar,
        )

    def _accepted_x402_job(
        self, key: str, digest: str
    ) -> tuple[int, dict[str, str], dict[str, Any]] | None:
        if key not in self.store:
            return None
        job_id = self.store[key]
        job_key = f"job:{job_id}"
        record = self.store[job_key] if job_key in self.store else None
        if isinstance(record, Mapping) and record.get("request_digest") == digest:
            resp_headers = {"Location": f"/checks/{job_id}"}
            payment_response = record.get("x402_payment_response")
            if isinstance(payment_response, str) and payment_response:
                resp_headers["PAYMENT-RESPONSE"] = payment_response
            return self._response(202, {"job_id": job_id}, resp_headers)
        return self._response(409, {"error": "payment_replay_conflict"})

    def _run_check(self, body: dict[str, Any]) -> dict[str, Any]:
        worker_body = {"mode": body.get("mode"), "request": body.get("request")}
        if body.get("mode") == "verify_artifact":
            entries = lemma_entries(body.get("request"))
            worker_body["cache"] = {
                key: self.lemmas[key] for key in entries if key in self.lemmas
            }
        return run_check(
            worker_body,
            wall_seconds=self.config["max_wall_seconds"],
            rss_mb=self.config["max_rss_mb"],
        )

    def quote(self, result: dict[str, Any], mode: str) -> tuple[int, int]:
        if mode == "confirm_binding" and result.get("status") == "bound":
            return self.config["confirm_binding_cents"], 0
        nodes = result.get("unmatched_delta_nodes", 0)
        hits = result.get("cache_hits", 0)
        if nodes == 0:
            return 0, 0
        price = self.config.get("price_cents_per_delta_node")
        if price is None:
            raise ValueError("pricing is not configured")
        minimum = self.config["min_charge_cents"]
        raw = nodes * price
        if hits == 0:
            return max(raw, minimum), 0
        if raw >= minimum:
            return raw, 0
        policy = self.config["below_stripe_minimum"]
        if policy == "waive":
            return 0, raw if raw > 0 else 0
        if policy == "floor":
            return minimum, 0
        raise ValueError("below_stripe_minimum must be waive or floor")

    def _bump(self, key: str, n: int) -> None:
        current = self.store[key] if key in self.store else 0
        self.store[key] = current + n

    def _metric(self, name: str) -> int:
        key = f"metric:{name}"
        return self.store[key] if key in self.store else 0

    def _store_verified_lemmas(
        self, body: dict[str, Any], result: dict[str, Any]
    ) -> None:
        if (
            body.get("mode") == "verify_artifact"
            and result.get("status") == "verdict"
            and result.get("verdict") == "verified"
        ):
            for key, entry in lemma_entries(body.get("request")).items():
                self.lemmas[key] = entry

    def _response(
        self,
        status: int,
        json_body: dict[str, Any],
        headers: dict[str, str] | None = None,
    ) -> tuple[int, dict[str, str], dict[str, Any]]:
        return status, headers or {}, json_body

    def _accepted_job(
        self, session_key: str, digest: str
    ) -> tuple[int, dict[str, str], dict[str, Any]] | None:
        if session_key not in self.store:
            return None
        job_id = self.store[session_key]
        job_key = f"job:{job_id}"
        record = self.store[job_key] if job_key in self.store else None
        if isinstance(record, Mapping) and record.get("request_digest") == digest:
            return self._response(202, {"job_id": job_id}, {"Location": f"/checks/{job_id}"})
        return self._response(409, {"error": "checkout_session_conflict"})

    def post_checks(
        self, raw_body: bytes, headers: Mapping[str, str]
    ) -> tuple[int, dict[str, str], dict[str, Any]]:
        if len(raw_body) > self.config["max_body_bytes"]:
            return self._response(413, {"error": "request_too_large"})
        has_payment_header = any(
            key.lower() in ("payment-signature", "x-payment", "x-stripe-checkout-session")
            for key in headers
        )
        if not raw_body.strip() and not has_payment_header:
            requirements = self._x402_requirements(self.config["min_charge_cents"])
            if requirements is not None and requirements.get("accepts"):
                return self._response(
                    402,
                    {
                        "error": "payment_required",
                        "message": "POST /checks with a JSON verification request (mode + request). See GET /checks or GET /checks/openapi.json.",
                        "amount_cents": self.config["min_charge_cents"],
                        "currency": self.config["currency"],
                        "x402": {
                            "version": requirements["x402Version"],
                            "facilitator": self.config["x402"].get("facilitator_url"),
                            "accepts": requirements["accepts"],
                        },
                    },
                    {"PAYMENT-REQUIRED": x402.encode_b64_json(requirements)},
                )
        try:
            body = json.loads(raw_body)
        except (json.JSONDecodeError, UnicodeDecodeError):
            return self._response(
                422, verifier._refusal("bad_envelope", "request body must be valid JSON")
            )
        if not isinstance(body, dict):
            return self._response(
                422, verifier._refusal("bad_envelope", "request body must have a supported mode")
            )
        if "cache" in body:
            return self._response(
                422,
                verifier._refusal(
                    "bad_envelope", "stage0 supplies its own lemma cache"
                ),
            )
        if not isinstance(body.get("mode"), str) or body["mode"] not in MODES:
            return self._response(
                422, verifier._refusal("bad_envelope", "request body must have a supported mode")
            )

        digest = request_digest(body)
        x402_header = next(
            (
                value
                for key, value in headers.items()
                if key.lower() in ("payment-signature", "x-payment")
            ),
            None,
        )
        if x402_header:
            return self._post_checks_x402(body, digest, str(x402_header))

        header_value = next(
            (
                value
                for key, value in headers.items()
                if key.lower() == "x-stripe-checkout-session"
            ),
            None,
        )
        currency = self.config["currency"]
        if header_value:
            session_id = str(header_value)
            if not SESSION_ID.fullmatch(session_id):
                return self._response(
                    402,
                    {"error": "settlement_not_accepted", "reason": "bad_session_id"},
                )
            try:
                session = self.stripe.retrieve_session(session_id)
            except StripeSessionMissing:
                return self._response(
                    402,
                    {"error": "settlement_not_accepted", "reason": "unknown_session"},
                )
            except Exception:
                return self._response(502, {"error": "stripe_unavailable"})

            session_key = f"session:{session_id}"
            existing = self._accepted_job(session_key, digest)
            if existing is not None and existing[0] == 409:
                return existing
            reason = self._settlement_reason(
                session, digest, currency, self.config["min_charge_cents"]
            )
            if reason is not None:
                return self._response(
                    402, {"error": "settlement_not_accepted", "reason": reason}
                )
            if existing is not None:
                return existing

            result = self._run_check(body)
            job_id = verifier.sha256_canonical(
                {"request_digest": digest, "checkout_session_id": session_id}
            )
            self.store[f"job:{job_id}"] = {
                "request_digest": digest,
                "checkout_session_id": session_id,
                "result": result,
            }
            self.store[session_key] = job_id
            self._bump("metric:collected_cents", session["amount_total"])
            self._bump("metric:paid_checks", 1)
            self._store_verified_lemmas(body, result)
            return self._response(
                202, {"job_id": job_id}, {"Location": f"/checks/{job_id}"}
            )

        result = self._run_check(body)
        if result.get("status") == "refusal":
            return self._response(422, result)
        nodes = result.get("unmatched_delta_nodes", 0)
        if not isinstance(nodes, int) or isinstance(nodes, bool) or nodes < 0:
            return self._response(
                422,
                verifier._refusal(
                    "resource_limit", "worker returned an invalid node count"
                ),
            )
        try:
            amount, waived = self.quote(result, body["mode"])
        except ValueError:
            return self._response(503, {"error": "pricing_not_configured"})

        if amount == 0:
            job_id = verifier.sha256_canonical(
                {"request_digest": digest, "settlement": "free"}
            )
            self.store[f"job:{job_id}"] = {"request_digest": digest, "result": result}
            if waived:
                self._bump("metric:waived_cents", waived)
            self._store_verified_lemmas(body, result)
            return self._response(
                202, {"job_id": job_id}, {"Location": f"/checks/{job_id}"}
            )

        resp_headers: dict[str, str] = {}
        x402_block: dict[str, Any] | None = None
        requirements = self._x402_requirements(amount)
        if requirements is not None and requirements.get("accepts"):
            resp_headers["PAYMENT-REQUIRED"] = x402.encode_b64_json(requirements)
            x402_block = {
                "version": requirements["x402Version"],
                "facilitator": self.config["x402"].get("facilitator_url"),
                "accepts": requirements["accepts"],
            }

        try:
            session_id, checkout_url = self.stripe.create_session(
                digest,
                nodes,
                amount,
                currency,
                self.config["success_url"],
            )
        except Exception:
            return self._response(502, {"error": "stripe_unavailable"})
        quote_body: dict[str, Any] = {
            "request_digest": digest,
            "unmatched_delta_nodes": nodes,
            "amount_cents": amount,
            "currency": currency,
            "checkout_session_id": session_id,
            "checkout_url": checkout_url,
        }
        if x402_block is not None:
            quote_body["x402"] = x402_block
        return self._response(402, quote_body, resp_headers)

    def _post_checks_x402(
        self,
        body: dict[str, Any],
        digest: str,
        raw_header: str,
    ) -> tuple[int, dict[str, str], dict[str, Any]]:
        if self.facilitator is None or not isinstance(self.config.get("x402"), Mapping):
            return self._response(
                402,
                {"error": "settlement_not_accepted", "reason": "x402_not_configured"},
            )
        sig_key = f"x402:{verifier.sha256_canonical(raw_header)}"
        existing = self._accepted_x402_job(sig_key, digest)
        if existing is not None:
            return existing

        payment_payload = x402.decode_b64_json(raw_header)
        if payment_payload is None:
            return self._response(
                402,
                {"error": "settlement_not_accepted", "reason": "bad_payment_header"},
            )

        result = self._run_check(body)
        if result.get("status") == "refusal":
            return self._response(422, result)
        nodes = result.get("unmatched_delta_nodes", 0)
        if not isinstance(nodes, int) or isinstance(nodes, bool) or nodes < 0:
            return self._response(
                422,
                verifier._refusal(
                    "resource_limit", "worker returned an invalid node count"
                ),
            )
        try:
            amount, waived = self.quote(result, body["mode"])
        except ValueError:
            return self._response(503, {"error": "pricing_not_configured"})

        if amount == 0:
            job_id = verifier.sha256_canonical(
                {"request_digest": digest, "settlement": "free"}
            )
            self.store[f"job:{job_id}"] = {"request_digest": digest, "result": result}
            if waived:
                self._bump("metric:waived_cents", waived)
            self._store_verified_lemmas(body, result)
            return self._response(
                202, {"job_id": job_id}, {"Location": f"/checks/{job_id}"}
            )

        requirements = self._x402_requirements(amount)
        if requirements is None or not requirements.get("accepts"):
            return self._response(
                402,
                {"error": "settlement_not_accepted", "reason": "x402_not_configured"},
            )
        req_header = {"PAYMENT-REQUIRED": x402.encode_b64_json(requirements)}
        matched = x402.match_requirement(payment_payload, requirements["accepts"])
        if matched is None:
            return self._response(
                402,
                {"error": "settlement_not_accepted", "reason": "requirement_mismatch"},
                req_header,
            )

        try:
            verified = self.facilitator.verify(payment_payload, matched)
        except Exception:
            return self._response(502, {"error": "facilitator_unavailable"})
        if verified.get("isValid") is not True:
            reason = verified.get("invalidReason")
            return self._response(
                402,
                {
                    "error": "settlement_not_accepted",
                    "reason": reason if isinstance(reason, str) and reason else "invalid_payment",
                },
                req_header,
            )

        try:
            settled = self.facilitator.settle(payment_payload, matched)
        except Exception:
            return self._response(502, {"error": "facilitator_unavailable"})
        tx = settled.get("transaction")
        network = settled.get("network") if isinstance(settled.get("network"), str) else matched["network"]
        if settled.get("success") is not True or not isinstance(tx, str) or not tx.strip():
            reason = settled.get("errorReason")
            return self._response(
                402,
                {
                    "error": "settlement_not_accepted",
                    "reason": reason if isinstance(reason, str) and reason else "settlement_failed",
                },
                req_header,
            )

        tx_key = f"x402tx:{network}:{tx}"
        existing_tx = self._accepted_x402_job(tx_key, digest)
        if existing_tx is not None:
            return existing_tx

        payment_response_b64 = x402.encode_b64_json(settled)
        job_id = verifier.sha256_canonical(
            {
                "request_digest": digest,
                "x402_network": network,
                "x402_transaction": tx,
            }
        )
        self.store[f"job:{job_id}"] = {
            "request_digest": digest,
            "x402_network": network,
            "x402_transaction": tx,
            "x402_payment_response": payment_response_b64,
            "result": result,
        }
        self.store[sig_key] = job_id
        self.store[tx_key] = job_id
        self._bump("metric:collected_cents", amount)
        self._bump("metric:paid_checks", 1)
        self._store_verified_lemmas(body, result)
        return self._response(
            202,
            {"job_id": job_id},
            {
                "Location": f"/checks/{job_id}",
                "PAYMENT-RESPONSE": payment_response_b64,
            },
        )

    @staticmethod
    def _settlement_reason(
        session: Any, digest: str, currency: str, minimum: int
    ) -> str | None:
        if not isinstance(session, Mapping):
            return "invalid_session"
        if session.get("payment_status") != "paid":
            return "payment_status"
        if session.get("status") != "complete":
            return "session_status"
        metadata = session.get("metadata")
        if not isinstance(metadata, Mapping) or metadata.get("request_digest") != digest:
            return "request_digest"
        if session.get("client_reference_id") != digest:
            return "client_reference_id"
        amount_text = metadata.get("amount_cents")
        if not isinstance(amount_text, str) or not re.fullmatch(r"[0-9]+", amount_text):
            return "amount_cents"
        try:
            amount = int(amount_text)
        except ValueError:
            return "amount_cents"
        amount_total = session.get("amount_total")
        if (
            not isinstance(amount_total, int)
            or isinstance(amount_total, bool)
            or amount_total != amount
            or amount_total < minimum
        ):
            return "amount_total"
        if session.get("currency") != currency:
            return "currency"
        return None

    def get_check(
        self, job_id: str
    ) -> tuple[int, dict[str, str], dict[str, Any]]:
        key = f"job:{job_id}"
        if key not in self.store:
            return self._response(404, {"error": "not_found"})
        record = self.store[key]
        return self._response(
            200,
            {
                "job_id": job_id,
                "request_digest": record["request_digest"],
                "result": record["result"],
            },
        )

    def get_metrics(self) -> tuple[int, dict[str, str], dict[str, Any]]:
        waived = self._metric("waived_cents")
        collected = self._metric("collected_cents")
        return self._response(
            200,
            {
                "waived_cents": waived,
                "collected_cents": collected,
                "paid_checks": self._metric("paid_checks"),
                "price_alarm": waived > collected,
            },
        )


def app_from_env(store: Any, lemmas: Any) -> Stage0App:
    secret_key = os.environ.get("STRIPE_SECRET_KEY")
    success_url = os.environ.get("STAGE0_SUCCESS_URL")
    if not secret_key or not success_url:
        raise RuntimeError("STRIPE_SECRET_KEY and STAGE0_SUCCESS_URL are required")
    config = load_config()
    config["success_url"] = success_url
    stripe = StripeClient(secret_key, config["stripe_api_version"])
    facilitator = None
    x402_cfg = config.get("x402")
    if isinstance(x402_cfg, Mapping):
        fac_url = os.environ.get("STAGE0_X402_FACILITATOR_URL") or x402_cfg.get("facilitator_url")
        if isinstance(fac_url, str) and fac_url:
            facilitator = x402.X402FacilitatorClient(fac_url)
    return Stage0App(store, stripe, config, lemmas, facilitator=facilitator)


def make_handler(app: Stage0App) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def __getattr__(self, name: str) -> Any:
            if name.startswith("do_"):
                return self._not_found
            raise AttributeError(name)

        def _not_found(self) -> None:
            self._send_json(404, {}, {"error": "not_found"})

        def _send_bytes(
            self,
            status: int,
            headers: dict[str, str],
            payload: bytes,
            content_type: str | None = None,
        ) -> None:
            self.send_response(status)
            if content_type is not None:
                self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            for name, value in headers.items():
                self.send_header(name, value)
            self.end_headers()
            if payload and self.command != "HEAD":
                self.wfile.write(payload)

        def _send_json(
            self,
            status: int,
            headers: dict[str, str],
            json_body: dict[str, Any],
        ) -> None:
            payload = verifier.canonical_json(json_body)
            self._send_bytes(status, headers, payload, "application/json")

        def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
            self._send_json(code, {}, {"error": "http_error"})

        def _read_body(self) -> bytes | None:
            try:
                content_length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(
                    422,
                    {},
                    verifier._refusal("bad_envelope", "invalid Content-Length"),
                )
                return None
            if content_length < 0:
                self._send_json(
                    422,
                    {},
                    verifier._refusal("bad_envelope", "invalid Content-Length"),
                )
                return None
            read_size = min(content_length, app.config["max_body_bytes"] + 1)
            return self.rfile.read(read_size)

        def do_OPTIONS(self) -> None:
            path = urllib.parse.urlsplit(self.path).path
            if path in (
                "/checks",
                "/checks/mcp",
                "/checks/openapi.json",
                "/checks/bot.txt",
                "/checks/.well-known/x402",
                "/.well-known/x402",
            ):
                self._send_bytes(204, dict(mcp.MCP_CORS_HEADERS), b"")
                return
            self._not_found()

        def do_HEAD(self) -> None:
            self.do_GET()

        def do_POST(self) -> None:
            path = urllib.parse.urlsplit(self.path).path
            if path == "/checks":
                raw_body = self._read_body()
                if raw_body is None:
                    return
                status, headers, json_body = app.post_checks(
                    raw_body, dict(self.headers.items())
                )
                self._send_json(status, headers, json_body)
                return
            if path == "/checks/mcp":
                raw_body = self._read_body()
                if raw_body is None:
                    return
                status, headers, json_body = mcp.handle_mcp(
                    app, raw_body, dict(self.headers.items())
                )
                if json_body is None:
                    self._send_bytes(status, headers, b"")
                else:
                    self._send_json(status, headers, json_body)
                return
            self._send_json(404, {}, {"error": "not_found"})

        def do_GET(self) -> None:
            path = urllib.parse.urlsplit(self.path).path
            if path == "/checks":
                origin = discovery.public_origin(app.config)
                link_header = (
                    f'<{origin}/checks/openapi.json>; rel="service-desc", '
                    f'<{origin}/checks/bot.txt>; rel="describedby"'
                )
                accept = self.headers.get("Accept", "")
                if "text/markdown" in accept.lower() and "application/json" not in accept.lower():
                    self._send_bytes(
                        200,
                        {"Vary": "Accept", "Link": link_header},
                        discovery.bot_txt(app.config).encode("utf-8"),
                        "text/markdown; charset=utf-8",
                    )
                    return
                self._send_json(
                    200,
                    {"Vary": "Accept", "Link": link_header},
                    discovery.offer(app.config),
                )
                return
            if path == "/checks/openapi.json":
                self._send_json(200, {}, discovery.openapi(app.config))
                return
            if path == "/checks/bot.txt":
                self._send_bytes(
                    200,
                    {},
                    discovery.bot_txt(app.config).encode("utf-8"),
                    "text/plain; charset=utf-8",
                )
                return
            if path in ("/.well-known/x402", "/checks/.well-known/x402"):
                self._send_json(200, {}, discovery.well_known_x402(app.config))
                return
            if path == "/checks/mcp":
                self._send_json(
                    405,
                    {**mcp.MCP_CORS_HEADERS, "Allow": "POST, OPTIONS"},
                    {
                        "error": "method_not_allowed",
                        "message": "POST JSON-RPC 2.0 to /checks/mcp",
                    },
                )
                return
            if path == "/metrics":
                status, headers, json_body = app.get_metrics()
                self._send_json(status, headers, json_body)
                return
            prefix = "/checks/"
            job_id = path[len(prefix) :] if path.startswith(prefix) else ""
            if not re.fullmatch(r"[0-9a-f]{64}", job_id):
                self._send_json(404, {}, {"error": "not_found"})
                return
            status, headers, json_body = app.get_check(job_id)
            self._send_json(status, headers, json_body)

    return Handler


def serve(
    port: int,
    app: Stage0App,
    *,
    on_ready: Callable[[HTTPServer], None] | None = None,
) -> None:
    server = HTTPServer(("0.0.0.0", port), make_handler(app))
    if on_ready is not None:
        on_ready(server)
    server.serve_forever()
