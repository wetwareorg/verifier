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

MODES = frozenset({"gate_action", "verify_artifact", "confirm_binding"})
SESSION_ID = re.compile(r"cs_(?:test|live)_[A-Za-z0-9]+\Z")
STRIPE_API = "https://api.stripe.com/v1"


def load_config() -> dict[str, Any]:
    return json.loads((ROOT / "verifier.json").read_text(encoding="utf-8"))["stage0"]


def request_digest(body: dict[str, Any]) -> str:
    payload = {"mode": body.get("mode"), "request": body.get("request")}
    if "cache" in body:
        payload["cache"] = body["cache"]
    return verifier.sha256_canonical(payload)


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
        except (
            urllib.error.HTTPError,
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
    def __init__(self, store: Any, stripe: Any, config: dict[str, Any]):
        self.store = store
        self.stripe = stripe
        self.config = config

    def _run_check(self, body: dict[str, Any]) -> dict[str, Any]:
        return run_check(
            body,
            wall_seconds=self.config["max_wall_seconds"],
            rss_mb=self.config["max_rss_mb"],
        )

    def amount_cents(self, nodes: int) -> int:
        if nodes == 0:
            return 0
        price = self.config.get("price_cents_per_delta_node")
        if price is None:
            raise ValueError("pricing is not configured")
        return max(nodes * price, self.config["min_charge_cents"])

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
        try:
            body = json.loads(raw_body)
        except (json.JSONDecodeError, UnicodeDecodeError):
            return self._response(
                422, verifier._refusal("bad_envelope", "request body must be valid JSON")
            )
        if (
            not isinstance(body, dict)
            or not isinstance(body.get("mode"), str)
            or body["mode"] not in MODES
        ):
            return self._response(
                422, verifier._refusal("bad_envelope", "request body must have a supported mode")
            )

        result = self._run_check(body)
        if result.get("status") == "refusal":
            return self._response(422, result)
        nodes = result.get("unmatched_delta_nodes", 0)
        if not isinstance(nodes, int) or isinstance(nodes, bool) or nodes < 0:
            return self._response(
                422, verifier._refusal("resource_limit", "worker returned an invalid node count")
            )
        digest = request_digest(body)
        if nodes == 0:
            job_id = verifier.sha256_canonical(
                {"request_digest": digest, "settlement": "free"}
            )
            self.store[f"job:{job_id}"] = {"request_digest": digest, "result": result}
            return self._response(
                202, {"job_id": job_id}, {"Location": f"/checks/{job_id}"}
            )

        price = self.config.get("price_cents_per_delta_node")
        if price is None:
            return self._response(503, {"error": "pricing_not_configured"})
        amount = self.amount_cents(nodes)
        header_value = next(
            (
                value
                for key, value in headers.items()
                if key.lower() == "x-stripe-checkout-session"
            ),
            None,
        )
        currency = self.config["currency"]
        if not header_value:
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
            return self._response(
                402,
                {
                    "request_digest": digest,
                    "unmatched_delta_nodes": nodes,
                    "amount_cents": amount,
                    "currency": currency,
                    "checkout_session_id": session_id,
                    "checkout_url": checkout_url,
                },
            )

        session_id = str(header_value)
        if not SESSION_ID.fullmatch(session_id):
            return self._response(
                402,
                {"error": "settlement_not_accepted", "reason": "bad_session_id"},
            )
        try:
            session = self.stripe.retrieve_session(session_id)
        except Exception:
            return self._response(502, {"error": "stripe_unavailable"})

        session_key = f"session:{session_id}"
        existing = self._accepted_job(session_key, digest)
        if existing is not None and existing[0] == 409:
            return existing
        reason = self._settlement_reason(session, digest, amount, currency)
        if reason is not None:
            return self._response(
                402, {"error": "settlement_not_accepted", "reason": reason}
            )
        if existing is not None:
            return existing

        job_id = verifier.sha256_canonical(
            {"request_digest": digest, "checkout_session_id": session_id}
        )
        result = self._run_check(body)
        job_key = f"job:{job_id}"
        self.store[job_key] = {
            "request_digest": digest,
            "checkout_session_id": session_id,
            "result": result,
        }
        self.store[session_key] = job_id
        return self._response(
            202, {"job_id": job_id}, {"Location": f"/checks/{job_id}"}
        )

    @staticmethod
    def _settlement_reason(
        session: Any, digest: str, amount: int, currency: str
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
        if session.get("amount_total") != amount:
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


def app_from_env(store: Any) -> Stage0App:
    secret_key = os.environ.get("STRIPE_SECRET_KEY")
    success_url = os.environ.get("STAGE0_SUCCESS_URL")
    if not secret_key or not success_url:
        raise RuntimeError("STRIPE_SECRET_KEY and STAGE0_SUCCESS_URL are required")
    config = load_config()
    config["success_url"] = success_url
    stripe = StripeClient(secret_key, config["stripe_api_version"])
    return Stage0App(store, stripe, config)


def make_handler(app: Stage0App) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def __getattr__(self, name: str) -> Any:
            if name.startswith("do_"):
                return self._not_found
            raise AttributeError(name)

        def _not_found(self) -> None:
            self._send_json(404, {}, {"error": "not_found"})

        def _send_json(
            self,
            status: int,
            headers: dict[str, str],
            json_body: dict[str, Any],
        ) -> None:
            payload = verifier.canonical_json(json_body)
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            for name, value in headers.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(payload)

        def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
            self._send_json(code, {}, {"error": "http_error"})

        def do_POST(self) -> None:
            if self.path != "/checks":
                self._send_json(404, {}, {"error": "not_found"})
                return
            try:
                content_length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(
                    422,
                    {},
                    verifier._refusal("bad_envelope", "invalid Content-Length"),
                )
                return
            if content_length < 0:
                self._send_json(
                    422,
                    {},
                    verifier._refusal("bad_envelope", "invalid Content-Length"),
                )
                return
            read_size = min(content_length, app.config["max_body_bytes"] + 1)
            raw_body = self.rfile.read(read_size)
            status, headers, json_body = app.post_checks(raw_body, self.headers)
            self._send_json(status, headers, json_body)

        def do_GET(self) -> None:
            prefix = "/checks/"
            job_id = self.path[len(prefix) :] if self.path.startswith(prefix) else ""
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
