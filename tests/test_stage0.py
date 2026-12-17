from __future__ import annotations

import ast
import copy
import json
import sys
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ref import verifier
from stage0 import server, worker


VECTORS = json.loads(
    (ROOT / "vectors" / "cache-1" / "vectors.json").read_text(encoding="utf-8")
)
VECTOR_BY_NAME = {vector["name"]: vector for vector in VECTORS}
SESSION_ID = "cs_test_stage0check123"


def request_body(vector_name: str) -> dict:
    vector = VECTOR_BY_NAME[vector_name]
    body = {"mode": vector["mode"], "request": copy.deepcopy(vector["request"])}
    if "cache" in vector:
        body["cache"] = copy.deepcopy(vector["cache"])
    return body


def direct_result(body: dict) -> dict:
    mode = body["mode"]
    if mode == "gate_action":
        return verifier.gate_action(body["request"])
    if mode == "verify_artifact":
        return verifier.verify_artifact(body["request"], cache=body.get("cache"))
    return verifier.confirm_binding(body["request"])


def test_config(**overrides) -> dict:
    config = {
        "max_body_bytes": 1_048_576,
        "max_wall_seconds": 30,
        "max_rss_mb": 1024,
        "currency": "usd",
        "price_cents_per_delta_node": 7,
        "min_charge_cents": 50,
        "stripe_api_version": "2026-11-18.endive",
        "success_url": "https://example.invalid/complete",
    }
    config.update(overrides)
    return config


def paid_session(digest: str, amount: int, currency: str = "usd") -> dict:
    return {
        "payment_status": "paid",
        "status": "complete",
        "metadata": {"request_digest": digest},
        "client_reference_id": digest,
        "amount_total": amount,
        "currency": currency,
    }


class FakeStripe:
    def __init__(
        self,
        session: dict | None = None,
        *,
        create_error: Exception | None = None,
        retrieve_error: Exception | None = None,
    ):
        self.session = session or {}
        self.create_error = create_error
        self.retrieve_error = retrieve_error
        self.create_calls: list[dict] = []
        self.retrieve_calls: list[str] = []

    def create_session(
        self, digest: str, nodes: int, amount: int, currency: str, success_url: str
    ) -> tuple[str, str]:
        self.create_calls.append(
            {
                "metadata": {
                    "request_digest": digest,
                    "unmatched_delta_nodes": str(nodes),
                },
                "client_reference_id": digest,
                "nodes": nodes,
                "amount": amount,
                "currency": currency,
                "success_url": success_url,
            }
        )
        if self.create_error is not None:
            raise self.create_error
        return SESSION_ID, "https://checkout.example.invalid/session"

    def retrieve_session(self, session_id: str) -> dict:
        self.retrieve_calls.append(session_id)
        if self.retrieve_error is not None:
            raise self.retrieve_error
        return copy.deepcopy(self.session)


class Stage0Tests(unittest.TestCase):
    def test_worker_rejects_non_object_and_unknown_mode(self) -> None:
        self.assertEqual(worker.dispatch([])["refusal_code"], "bad_envelope")
        self.assertEqual(
            worker.dispatch({"mode": "unknown", "request": {}})["refusal_code"],
            "bad_envelope",
        )

    def test_malformed_unknown_mode_and_oversized_bodies_are_free(self) -> None:
        stripe = FakeStripe()
        app = server.Stage0App({}, stripe, test_config(max_body_bytes=32))
        for raw_body in (
            b"{",
            verifier.canonical_json({"mode": "unknown", "request": {}}),
            verifier.canonical_json([]),
        ):
            with self.subTest(raw_body=raw_body):
                status, _, result = app.post_checks(raw_body, {})
                self.assertEqual(status, 422)
                self.assertEqual(result["refusal_code"], "bad_envelope")
        status, _, body = app.post_checks(b" " * 33, {})
        self.assertEqual(status, 413)
        self.assertEqual(body["error"], "request_too_large")
        self.assertEqual(stripe.create_calls, [])
        self.assertEqual(stripe.retrieve_calls, [])

    def test_refusal_vector_is_free_and_preserves_its_code(self) -> None:
        vector = VECTOR_BY_NAME["verify_hardware_view_drift_refused"]
        app = server.Stage0App({}, stripe := FakeStripe(), test_config())
        status, _, result = app.post_checks(
            verifier.canonical_json(request_body(vector["name"])), {}
        )
        self.assertEqual(status, 422)
        self.assertEqual(result["refusal_code"], vector["expect"]["refusal_code"])
        self.assertEqual(stripe.create_calls, [])
        self.assertEqual(stripe.retrieve_calls, [])

    def test_quote_creates_a_bound_session_without_returning_a_verdict(self) -> None:
        body = request_body("verify_pharma_p1_p2_verified")
        result = direct_result(body)
        stripe = FakeStripe()
        app = server.Stage0App({}, stripe, test_config())
        with mock.patch.object(server, "run_check", return_value=result):
            status, _, quote = app.post_checks(verifier.canonical_json(body), {})
        digest = server.request_digest(body)
        nodes = result["unmatched_delta_nodes"]
        amount = max(nodes * 7, 50)
        self.assertEqual(status, 402)
        self.assertEqual(quote["request_digest"], digest)
        self.assertEqual(quote["unmatched_delta_nodes"], nodes)
        self.assertEqual(quote["amount_cents"], amount)
        self.assertEqual(quote["checkout_session_id"], SESSION_ID)
        self.assertEqual(
            quote["checkout_url"], "https://checkout.example.invalid/session"
        )
        self.assertNotIn("verdict", quote)
        self.assertNotIn("status", quote)
        self.assertEqual(len(stripe.create_calls), 1)
        self.assertEqual(stripe.create_calls[0]["metadata"]["request_digest"], digest)
        self.assertEqual(stripe.create_calls[0]["client_reference_id"], digest)
        self.assertEqual(stripe.create_calls[0]["amount"], amount)

    def test_null_pricing_fails_closed(self) -> None:
        body = request_body("verify_pharma_p1_p2_verified")
        stripe = FakeStripe()
        app = server.Stage0App(
            {}, stripe, test_config(price_cents_per_delta_node=None)
        )
        with mock.patch.object(server, "run_check", return_value=direct_result(body)):
            status, _, body_out = app.post_checks(verifier.canonical_json(body), {})
        self.assertEqual(status, 503)
        self.assertEqual(body_out, {"error": "pricing_not_configured"})
        self.assertEqual(stripe.create_calls, [])

    def test_stripe_client_encodes_checkout_fields_and_headers(self) -> None:
        response = mock.MagicMock()
        response.__enter__.return_value = response
        response.read.return_value = json.dumps(
            {
                "id": SESSION_ID,
                "url": "https://checkout.example.invalid/session",
            }
        ).encode("utf-8")
        client = server.StripeClient("sk_test_placeholder", "2026-11-18.endive")
        with mock.patch.object(server.urllib.request, "urlopen", return_value=response) as urlopen:
            created = client.create_session(
                "a" * 64, 2, 50, "usd", "https://example.invalid/complete"
            )
        self.assertEqual(
            created,
            (SESSION_ID, "https://checkout.example.invalid/session"),
        )
        request = urlopen.call_args.args[0]
        fields = urllib.parse.parse_qs(request.data.decode("ascii"))
        self.assertEqual(fields["mode"], ["payment"])
        self.assertEqual(fields["line_items[0][quantity]"], ["1"])
        self.assertEqual(fields["line_items[0][price_data][currency]"], ["usd"])
        self.assertEqual(fields["line_items[0][price_data][unit_amount]"], ["50"])
        self.assertEqual(
            fields["line_items[0][price_data][product_data][name]"],
            ["verifier check"],
        )
        self.assertEqual(fields["client_reference_id"], ["a" * 64])
        self.assertEqual(fields["metadata[request_digest]"], ["a" * 64])
        self.assertEqual(fields["metadata[unmatched_delta_nodes]"], ["2"])
        headers = {name.lower(): value for name, value in request.header_items()}
        self.assertEqual(headers["stripe-version"], "2026-11-18.endive")
        self.assertEqual(headers["idempotency-key"], "a" * 64)
        self.assertTrue(headers["authorization"].startswith("Basic "))
        with mock.patch.object(server.urllib.request, "urlopen") as urlopen:
            with self.assertRaises(ValueError):
                client.retrieve_session("bad")
            urlopen.assert_not_called()

    def test_environment_configuration_fails_closed(self) -> None:
        with mock.patch.dict(server.os.environ, {}, clear=True):
            with self.assertRaises(RuntimeError):
                server.app_from_env({})

    def test_paid_refuted_result_is_stored_and_retrievable(self) -> None:
        body = request_body("verify_pharma_tie_refuted_billable")
        expected = direct_result(body)
        digest = server.request_digest(body)
        amount = max(expected["unmatched_delta_nodes"] * 7, 50)
        stripe = FakeStripe(paid_session(digest, amount))
        app = server.Stage0App({}, stripe, test_config())
        status, headers, response = app.post_checks(
            verifier.canonical_json(body),
            {"x-stripe-checkout-session": SESSION_ID},
        )
        self.assertEqual(status, 202)
        self.assertEqual(headers["Location"], f"/checks/{response['job_id']}")
        check_status, _, check = app.get_check(response["job_id"])
        self.assertEqual(check_status, 200)
        self.assertEqual(check["result"], expected)
        self.assertEqual(check["result"]["verdict"], "refuted")

    def test_each_settlement_condition_is_checked(self) -> None:
        body = request_body("verify_pharma_p1_p2_verified")
        result = direct_result(body)
        digest = server.request_digest(body)
        amount = max(result["unmatched_delta_nodes"] * 7, 50)
        cases = {
            "unpaid": lambda session: session.update(payment_status="unpaid"),
            "open": lambda session: session.update(status="open"),
            "metadata": lambda session: session["metadata"].update(
                request_digest="wrong"
            ),
            "client_reference_id": lambda session: session.update(
                client_reference_id="wrong"
            ),
            "amount": lambda session: session.update(amount_total=amount + 1),
            "currency": lambda session: session.update(currency="eur"),
        }
        for name, mutate in cases.items():
            with self.subTest(condition=name):
                session = paid_session(digest, amount)
                mutate(session)
                stripe = FakeStripe(session)
                store: dict = {}
                app = server.Stage0App(store, stripe, test_config())
                with mock.patch.object(server, "run_check", return_value=result):
                    status, _, response = app.post_checks(
                        verifier.canonical_json(body),
                        {"X-Stripe-Checkout-Session": SESSION_ID},
                    )
                self.assertEqual(status, 402)
                self.assertEqual(response["error"], "settlement_not_accepted")
                self.assertEqual(store, {})

        stripe = FakeStripe(paid_session(digest, amount))
        store = {}
        app = server.Stage0App(store, stripe, test_config())
        with mock.patch.object(server, "run_check", return_value=result):
            status, _, response = app.post_checks(
                verifier.canonical_json(body),
                {"X-Stripe-Checkout-Session": "invalid"},
            )
        self.assertEqual(status, 402)
        self.assertEqual(response["reason"], "bad_session_id")
        self.assertEqual(stripe.retrieve_calls, [])
        self.assertEqual(store, {})

    def test_stripe_errors_return_502_without_storing_jobs(self) -> None:
        body = request_body("verify_pharma_p1_p2_verified")
        result = direct_result(body)
        for headers, stripe in (
            ({}, FakeStripe(create_error=RuntimeError("offline"))),
            (
                {"X-Stripe-Checkout-Session": SESSION_ID},
                FakeStripe(retrieve_error=RuntimeError("offline")),
            ),
        ):
            store: dict = {}
            app = server.Stage0App(store, stripe, test_config())
            with mock.patch.object(server, "run_check", return_value=result):
                status, _, response = app.post_checks(
                    verifier.canonical_json(body), headers
                )
            self.assertEqual(status, 502)
            self.assertEqual(response["error"], "stripe_unavailable")
            self.assertEqual(store, {})

    def test_session_replay_is_idempotent_and_conflicting_body_is_rejected(self) -> None:
        body = request_body("verify_pharma_p1_p2_verified")
        result = direct_result(body)
        digest = server.request_digest(body)
        amount = max(result["unmatched_delta_nodes"] * 7, 50)
        stripe = FakeStripe(paid_session(digest, amount))
        store: dict = {}
        app = server.Stage0App(store, stripe, test_config())
        headers = {"X-Stripe-Checkout-Session": SESSION_ID}
        with mock.patch.object(server, "run_check", return_value=result):
            first_status, first_headers, first_body = app.post_checks(
                verifier.canonical_json(body), headers
            )
            replay_status, replay_headers, replay_body = app.post_checks(
                verifier.canonical_json(body), headers
            )
            different = copy.deepcopy(body)
            different["request"]["toolchain"] = "leanprover/lean4:v4.34.0"
            conflict_status, _, conflict = app.post_checks(
                verifier.canonical_json(different), headers
            )
        self.assertEqual(first_status, 202)
        self.assertEqual(replay_status, 202)
        self.assertEqual(first_headers["Location"], replay_headers["Location"])
        self.assertEqual(first_body["job_id"], replay_body["job_id"])
        self.assertEqual(conflict_status, 409)
        self.assertEqual(conflict["error"], "checkout_session_conflict")

    def test_zero_node_and_binding_checks_are_free(self) -> None:
        stripe = FakeStripe()
        app = server.Stage0App({}, stripe, test_config())
        for name in ("confirm_binding_valid", "verify_warm_cache_reuse_verified"):
            with self.subTest(vector=name):
                body = request_body(name)
                status, headers, response = app.post_checks(
                    verifier.canonical_json(body), {}
                )
                self.assertEqual(status, 202)
                self.assertEqual(
                    headers["Location"], f"/checks/{response['job_id']}"
                )
                stored_status, _, stored = app.get_check(response["job_id"])
                self.assertEqual(stored_status, 200)
                self.assertEqual(stored["result"], direct_result(body))
        self.assertEqual(stripe.create_calls, [])
        self.assertEqual(stripe.retrieve_calls, [])

    def test_resource_limits_fail_as_non_billable_resource_refusal(self) -> None:
        body = request_body("gate_action_valid_spend_cap")
        result = server.run_check(body, wall_seconds=5, rss_mb=8)
        self.assertEqual(result["status"], "refusal")
        self.assertEqual(result["refusal_code"], "resource_limit")
        self.assertFalse(result["billable"])
        self.assertNotEqual(result.get("verdict"), "refuted")

    def test_cpu_only_and_import_boundaries(self) -> None:
        stage0_files = list((ROOT / "stage0").glob("*.py"))
        for path in stage0_files:
            with self.subTest(path=path.name):
                self.assertNotIn("gpu", path.read_text(encoding="utf-8").lower())

        config = json.loads((ROOT / "verifier.json").read_text(encoding="utf-8"))
        self.assertEqual(config["stage0"]["gpu"], "none")
        modal_path = ROOT / "stage0" / "modal_app.py"
        tree = ast.parse(modal_path.read_text(encoding="utf-8"))
        serve_def = next(
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "serve"
        )
        function_decorator = next(
            decorator
            for decorator in serve_def.decorator_list
            if isinstance(decorator, ast.Call)
            and isinstance(decorator.func, ast.Attribute)
            and isinstance(decorator.func.value, ast.Name)
            and decorator.func.value.id == "app"
            and decorator.func.attr == "function"
        )
        keywords = {keyword.arg: keyword.value for keyword in function_decorator.keywords}
        self.assertEqual(ast.literal_eval(keywords["cpu"]), 1.0)
        self.assertEqual(ast.literal_eval(keywords["retries"]), 0)
        self.assertEqual(ast.literal_eval(keywords["min_containers"]), 0)
        self.assertNotIn("gpu", keywords)

        modal_imports = []
        python_files = (
            path
            for path in ROOT.rglob("*.py")
            if ".git" not in path.parts and ".lake" not in path.parts
        )
        for path in python_files:
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Import):
                    if any(
                        alias.name == "modal" or alias.name.startswith("modal.")
                        for alias in node.names
                    ):
                        modal_imports.append(path)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    if node.module == "modal" or node.module.startswith("modal."):
                        modal_imports.append(path)
        self.assertEqual(modal_imports, [modal_path])

        allowed = set(sys.stdlib_module_names) | {"__future__", "ref", "stage0"}
        for path in stage0_files:
            if path == modal_path:
                continue
            stage_tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(stage_tree):
                if isinstance(node, ast.Import):
                    modules = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    modules = [node.module or "__future__"]
                else:
                    continue
                for module in modules:
                    with self.subTest(path=path.name, module=module):
                        self.assertIn(module.split(".")[0], allowed)

    def test_http_happy_path_and_unknown_route(self) -> None:
        body = request_body("gate_action_valid_spend_cap")
        result = direct_result(body)
        digest = server.request_digest(body)
        amount = max(result["unmatched_delta_nodes"] * 7, 50)
        stripe = FakeStripe(paid_session(digest, amount))
        app = server.Stage0App({}, stripe, test_config())
        ready = threading.Event()
        server_holder = {}

        def on_ready(http_server) -> None:
            server_holder["server"] = http_server
            ready.set()

        thread = threading.Thread(
            target=server.serve,
            args=(0, app),
            kwargs={"on_ready": on_ready},
            daemon=True,
        )
        thread.start()
        self.assertTrue(ready.wait(5))
        http_server = server_holder["server"]
        base_url = f"http://127.0.0.1:{http_server.server_address[1]}"
        try:
            request = urllib.request.Request(
                f"{base_url}/checks",
                data=verifier.canonical_json(body),
                headers={"X-Stripe-Checkout-Session": SESSION_ID},
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=5) as response:
                self.assertEqual(response.status, 202)
                accepted = json.loads(response.read())
                location = response.headers["Location"]
            with urllib.request.urlopen(f"{base_url}{location}", timeout=5) as response:
                self.assertEqual(response.status, 200)
                check = json.loads(response.read())
            self.assertEqual(check["result"], result)
            with self.assertRaises(urllib.error.HTTPError) as missing:
                urllib.request.urlopen(f"{base_url}/missing", timeout=5)
            self.assertEqual(missing.exception.code, 404)
        finally:
            http_server.shutdown()
            http_server.server_close()
            thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
