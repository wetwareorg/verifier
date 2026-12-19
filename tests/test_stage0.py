from __future__ import annotations

import ast
import copy
import io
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
from stage0 import discovery, mcp, server, worker, x402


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
        "price_cents_per_delta_node": 1,
        "min_charge_cents": 50,
        "confirm_binding_cents": 50,
        "below_stripe_minimum": "waive",
        "stripe_api_version": "2026-11-18.endive",
        "success_url": "https://example.invalid/complete",
    }
    config.update(overrides)
    return config


def paid_session(digest: str, amount: int, currency: str = "usd") -> dict:
    return {
        "payment_status": "paid",
        "status": "complete",
        "metadata": {
            "request_digest": digest,
            "amount_cents": str(amount),
        },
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
                    "amount_cents": str(amount),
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

    def test_caller_cache_is_rejected_before_worker_or_stripe(self) -> None:
        stripe = FakeStripe()
        app = server.Stage0App({}, stripe, test_config())
        body = request_body("verify_pharma_p1_p2_verified")
        body["cache"] = {}
        with mock.patch.object(server, "run_check") as run_check:
            status, _, result = app.post_checks(verifier.canonical_json(body), {})
        self.assertEqual(status, 422)
        self.assertEqual(result["refusal_code"], "bad_envelope")
        self.assertEqual(result["detail"], "stage0 supplies its own lemma cache")
        run_check.assert_not_called()
        self.assertEqual(stripe.create_calls, [])
        self.assertEqual(stripe.retrieve_calls, [])
        self.assertEqual(
            server.request_digest(body),
            server.request_digest(
                {"mode": body["mode"], "request": body["request"]}
            ),
        )
        unknown_mode = {"mode": "unknown", "cache": {}}
        status, _, result = app.post_checks(
            verifier.canonical_json(unknown_mode), {}
        )
        self.assertEqual(status, 422)
        self.assertEqual(result["detail"], "stage0 supplies its own lemma cache")

    def test_lemma_entries_recheck_with_verifier_key(self) -> None:
        body = request_body("verify_diamond_deduplicates_delta")
        entries = server.lemma_entries(body["request"])
        self.assertEqual(len(entries), 2)
        for cache_key, entry in entries.items():
            self.assertEqual(
                verifier.lemma_cache_key(
                    entry["pinned_law_sha"],
                    entry["toolchain"],
                    entry,
                    entry["dep_keys"],
                ),
                cache_key,
            )

    def test_invalid_dag_runs_with_empty_server_cache(self) -> None:
        body = request_body("verify_cycle_in_dag_refused")
        stripe = FakeStripe()
        app = server.Stage0App({}, stripe, test_config(), {})
        with mock.patch.object(
            server,
            "run_check",
            side_effect=lambda worker_body, **_: worker.dispatch(worker_body),
        ) as run_check:
            status, _, result = app.post_checks(verifier.canonical_json(body), {})
        self.assertEqual(status, 422)
        self.assertEqual(result["refusal_code"], "cycle_in_dag")
        self.assertEqual(run_check.call_args.args[0]["cache"], {})
        self.assertEqual(stripe.create_calls, [])

    def test_refusal_vector_is_free_and_preserves_its_code(self) -> None:
        vector = VECTOR_BY_NAME["verify_hardware_view_drift_refused"]
        lemmas = {}
        app = server.Stage0App(
            {}, stripe := FakeStripe(), test_config(), lemmas
        )
        status, _, result = app.post_checks(
            verifier.canonical_json(request_body(vector["name"])), {}
        )
        self.assertEqual(status, 422)
        self.assertEqual(result["refusal_code"], vector["expect"]["refusal_code"])
        self.assertEqual(stripe.create_calls, [])
        self.assertEqual(stripe.retrieve_calls, [])
        self.assertEqual(lemmas, {})

    def test_quote_creates_a_bound_session_without_returning_a_verdict(self) -> None:
        body = request_body("verify_pharma_p1_p2_verified")
        result = direct_result(body)
        stripe = FakeStripe()
        lemmas = {}
        app = server.Stage0App({}, stripe, test_config(), lemmas)
        with mock.patch.object(server, "run_check", return_value=result):
            status, _, quote = app.post_checks(verifier.canonical_json(body), {})
        digest = server.request_digest(body)
        nodes = result["unmatched_delta_nodes"]
        amount = max(nodes, 50)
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
        self.assertEqual(
            stripe.create_calls[0]["metadata"]["amount_cents"], str(amount)
        )
        self.assertEqual(stripe.create_calls[0]["client_reference_id"], digest)
        self.assertEqual(stripe.create_calls[0]["amount"], amount)
        self.assertEqual(lemmas, {})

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
        self.assertEqual(fields["metadata[amount_cents]"], ["50"])
        headers = {name.lower(): value for name, value in request.header_items()}
        self.assertEqual(headers["stripe-version"], "2026-11-18.endive")
        self.assertEqual(headers["idempotency-key"], "a" * 64)
        self.assertTrue(headers["authorization"].startswith("Basic "))
        with mock.patch.object(server.urllib.request, "urlopen") as urlopen:
            with self.assertRaises(ValueError):
                client.retrieve_session("bad")
            urlopen.assert_not_called()

    def test_stripe_request_maps_resource_missing_to_session_exception(self) -> None:
        client = server.StripeClient("sk_test_placeholder", "2026-11-18.endive")
        error = urllib.error.HTTPError(
            "https://api.stripe.com/v1/checkout/sessions/cs_live_notreal",
            404,
            "Not Found",
            {},
            io.BytesIO(b'{"error":{"code":"resource_missing"}}'),
        )
        with mock.patch.object(
            server.urllib.request, "urlopen", side_effect=error
        ):
            with self.assertRaises(server.StripeSessionMissing):
                client._request("/checkout/sessions/cs_live_notreal")

    def test_environment_configuration_fails_closed(self) -> None:
        with mock.patch.dict(server.os.environ, {}, clear=True):
            with self.assertRaises(RuntimeError):
                server.app_from_env({}, {})

    def test_paid_refuted_result_is_stored_and_retrievable(self) -> None:
        body = request_body("verify_pharma_tie_refuted_billable")
        expected = direct_result(body)
        digest = server.request_digest(body)
        amount = max(expected["unmatched_delta_nodes"], 50)
        stripe = FakeStripe(paid_session(digest, amount))
        lemmas = {}
        app = server.Stage0App({}, stripe, test_config(), lemmas)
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
        self.assertEqual(lemmas, {})

    def test_paid_verified_run_populates_cache_and_repeat_is_free(self) -> None:
        body = request_body("verify_pharma_p1_p2_verified")
        entries = server.lemma_entries(body["request"])
        digest = server.request_digest(body)
        store: dict = {}
        lemmas: dict = {}
        stripe = FakeStripe(paid_session(digest, 50))
        app = server.Stage0App(store, stripe, test_config(), lemmas)

        quote_status, _, quote = app.post_checks(verifier.canonical_json(body), {})
        self.assertEqual(quote_status, 402)
        self.assertEqual(quote["amount_cents"], 50)
        self.assertEqual(lemmas, {})
        self.assertEqual(app.get_metrics()[2]["collected_cents"], 0)
        self.assertEqual(app.get_metrics()[2]["paid_checks"], 0)

        retry_status, _, retry = app.post_checks(
            verifier.canonical_json(body),
            {"X-Stripe-Checkout-Session": SESSION_ID},
        )
        self.assertEqual(retry_status, 202)
        self.assertEqual(store[f"job:{retry['job_id']}"]["result"]["verdict"], "verified")
        self.assertEqual(lemmas, entries)
        self.assertEqual(app.get_metrics()[2]["collected_cents"], 50)
        self.assertEqual(app.get_metrics()[2]["paid_checks"], 1)

        repeat_status, repeat_headers, repeat = app.post_checks(
            verifier.canonical_json(body), {}
        )
        self.assertEqual(repeat_status, 202)
        self.assertEqual(
            repeat_headers["Location"], f"/checks/{repeat['job_id']}"
        )
        check_status, _, cached = app.get_check(repeat["job_id"])
        self.assertEqual(check_status, 200)
        self.assertGreater(cached["result"]["cache_hits"], 0)
        self.assertEqual(cached["result"]["unmatched_delta_nodes"], 0)
        self.assertEqual(len(stripe.create_calls), 1)

    def test_cache_growth_after_quote_uses_session_metadata_amount(self) -> None:
        body = request_body("verify_pharma_p1_p2_verified")
        entries = server.lemma_entries(body["request"])
        digest = server.request_digest(body)
        store: dict = {}
        lemmas: dict = {}
        app = server.Stage0App(
            store, FakeStripe(paid_session(digest, 50)), test_config(), lemmas
        )

        status, _, quote = app.post_checks(verifier.canonical_json(body), {})
        self.assertEqual(status, 402)
        self.assertEqual(quote["amount_cents"], 50)
        lemmas.update(entries)
        status, _, paid = app.post_checks(
            verifier.canonical_json(body),
            {"X-Stripe-Checkout-Session": SESSION_ID},
        )
        self.assertEqual(status, 202)
        stored = store[f"job:{paid['job_id']}"]["result"]
        self.assertGreater(stored["cache_hits"], 0)
        self.assertEqual(stored["unmatched_delta_nodes"], 0)

    def test_partial_hit_pricing_waives_floors_and_uses_raw_amount(self) -> None:
        body = request_body("verify_diamond_deduplicates_delta")
        entries = server.lemma_entries(body["request"])
        one_key, one_entry = next(iter(entries.items()))

        for policy, expected_status, expected_amount in (
            ("waive", 202, 0),
            ("floor", 402, 50),
        ):
            with self.subTest(policy=policy):
                store: dict = {}
                lemmas = {one_key: one_entry}
                stripe = FakeStripe()
                app = server.Stage0App(
                    store,
                    stripe,
                    test_config(below_stripe_minimum=policy),
                    lemmas,
                )
                status, _, response = app.post_checks(
                    verifier.canonical_json(body), {}
                )
                self.assertEqual(status, expected_status)
                if status == 402:
                    self.assertEqual(response["amount_cents"], expected_amount)
                    self.assertEqual(stripe.create_calls[0]["amount"], expected_amount)
                    self.assertEqual(store.get("metric:waived_cents", 0), 0)
                else:
                    check_status, _, check = app.get_check(response["job_id"])
                    self.assertEqual(check_status, 200)
                    self.assertEqual(check["result"]["cache_hits"], 2)
                    self.assertEqual(check["result"]["unmatched_delta_nodes"], 1)
                    self.assertEqual(stripe.create_calls, [])
                    self.assertEqual(store["metric:waived_cents"], 1)
                    self.assertEqual(store.get("metric:collected_cents", 0), 0)

        app = server.Stage0App(
            {},
            stripe := FakeStripe(),
            test_config(price_cents_per_delta_node=51),
            {one_key: one_entry},
        )
        status, _, response = app.post_checks(verifier.canonical_json(body), {})
        self.assertEqual(status, 402)
        self.assertEqual(response["amount_cents"], 51)
        self.assertEqual(stripe.create_calls[0]["amount"], 51)

    def test_confirm_binding_has_flat_paid_quote(self) -> None:
        body = request_body("confirm_binding_valid")
        result = direct_result(body)
        stripe = FakeStripe()
        app = server.Stage0App({}, stripe, test_config())
        with mock.patch.object(server, "run_check", return_value=result):
            status, _, quote = app.post_checks(verifier.canonical_json(body), {})
        self.assertEqual(status, 402)
        self.assertEqual(quote["amount_cents"], 50)
        self.assertEqual(quote["unmatched_delta_nodes"], 0)
        self.assertEqual(stripe.create_calls[0]["amount"], 50)
        self.assertNotIn("verdict", quote)

    def test_each_settlement_condition_is_checked(self) -> None:
        body = request_body("verify_pharma_p1_p2_verified")
        result = direct_result(body)
        digest = server.request_digest(body)
        amount = max(result["unmatched_delta_nodes"], 50)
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
            "metadata_amount": lambda session: session["metadata"].update(
                amount_cents=str(amount - 1)
            ),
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

    def test_unknown_session_is_not_accepted_or_counted(self) -> None:
        body = request_body("verify_pharma_p1_p2_verified")
        store: dict = {}
        app = server.Stage0App(
            store,
            FakeStripe(retrieve_error=server.StripeSessionMissing("missing")),
            test_config(),
        )
        with mock.patch.object(server, "run_check") as run_check:
            status, _, response = app.post_checks(
                verifier.canonical_json(body),
                {"X-Stripe-Checkout-Session": "cs_live_notreal"},
            )
        self.assertEqual(status, 402)
        self.assertEqual(
            response,
            {
                "error": "settlement_not_accepted",
                "reason": "unknown_session",
            },
        )
        self.assertEqual(store, {})
        self.assertEqual(
            app.get_metrics()[2],
            {
                "waived_cents": 0,
                "collected_cents": 0,
                "paid_checks": 0,
                "price_alarm": False,
            },
        )
        run_check.assert_not_called()

    def test_session_replay_is_idempotent_and_conflicting_body_is_rejected(self) -> None:
        body = request_body("verify_pharma_p1_p2_verified")
        result = direct_result(body)
        digest = server.request_digest(body)
        amount = max(result["unmatched_delta_nodes"], 50)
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
        first_metrics = app.get_metrics()[2]
        self.assertEqual(first_metrics["collected_cents"], amount)
        self.assertEqual(first_metrics["paid_checks"], 1)
        self.assertEqual(replay_status, 202)
        self.assertEqual(first_headers["Location"], replay_headers["Location"])
        self.assertEqual(first_body["job_id"], replay_body["job_id"])
        self.assertEqual(app.get_metrics()[2], first_metrics)
        self.assertEqual(conflict_status, 409)
        self.assertEqual(conflict["error"], "checkout_session_conflict")

    def test_fully_cached_verify_is_free(self) -> None:
        body = request_body("verify_warm_cache_reuse_verified")
        body.pop("cache")
        entries = server.lemma_entries(body["request"])
        stripe = FakeStripe()
        store: dict = {}
        app = server.Stage0App(store, stripe, test_config(), entries)
        status, headers, response = app.post_checks(
            verifier.canonical_json(body), {}
        )
        self.assertEqual(status, 202)
        self.assertEqual(headers["Location"], f"/checks/{response['job_id']}")
        stored_status, _, stored = app.get_check(response["job_id"])
        self.assertEqual(stored_status, 200)
        self.assertGreater(stored["result"]["cache_hits"], 0)
        self.assertEqual(stored["result"]["unmatched_delta_nodes"], 0)
        self.assertEqual(
            app.get_metrics()[2],
            {
                "waived_cents": 0,
                "collected_cents": 0,
                "paid_checks": 0,
                "price_alarm": False,
            },
        )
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
        self.assertEqual(ast.literal_eval(keywords["min_containers"]), 0)
        self.assertNotIn("retries", keywords)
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

    def test_modal_config_fallback_matches_image_target(self) -> None:
        modal_path = ROOT / "stage0" / "modal_app.py"
        tree = ast.parse(modal_path.read_text(encoding="utf-8"))
        add_local_file = next(
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "add_local_file"
        )
        image_config_path = ast.literal_eval(add_local_file.args[1])
        config_guard = next(
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.If)
            and ast.unparse(node.test) == "not CONFIG_PATH.exists()"
        )
        fallback = next(
            node
            for node in config_guard.body
            if isinstance(node, ast.Assign)
            and any(
                isinstance(target, ast.Name) and target.id == "CONFIG_PATH"
                for target in node.targets
            )
        )
        self.assertEqual(ast.literal_eval(fallback.value.args[0]), image_config_path)

    def test_paid_success_worker_validates_and_escapes_session_id(self) -> None:
        worker = (ROOT / "stage0" / "paid" / "worker.js").read_text(
            encoding="utf-8"
        )
        self.assertIn(r"/^cs_(test|live)_[A-Za-z0-9]+$/", worker)
        self.assertIn("function escapeHtml", worker)

    def test_http_happy_path_and_unknown_route(self) -> None:
        body = request_body("gate_action_valid_spend_cap")
        result = direct_result(body)
        digest = server.request_digest(body)
        amount = max(result["unmatched_delta_nodes"], 50)
        stripe = FakeStripe(paid_session(digest, amount))
        store = {"metric:waived_cents": 100}
        app = server.Stage0App(store, stripe, test_config())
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
            with urllib.request.urlopen(f"{base_url}/metrics", timeout=5) as response:
                self.assertEqual(response.status, 200)
                metrics = json.loads(response.read())
            self.assertEqual(
                metrics,
                {
                    "waived_cents": 100,
                    "collected_cents": amount,
                    "paid_checks": 1,
                    "price_alarm": True,
                },
            )
            with self.assertRaises(urllib.error.HTTPError) as missing:
                urllib.request.urlopen(f"{base_url}/missing", timeout=5)
            self.assertEqual(missing.exception.code, 404)
        finally:
            http_server.shutdown()
            http_server.server_close()
            thread.join(timeout=5)


class FakeFacilitator:
    def __init__(
        self,
        *,
        is_valid: bool = True,
        invalid_reason: str | None = None,
        settle_success: bool = True,
        settle_error: str | None = None,
        tx: str = "0x" + "ab" * 32,
        fee_payer: str | None = "CjNFTjvBhbJJd2B5ePPMHRLx1ELZpa8dwQgGL727eKww",
        verify_exc: Exception | None = None,
        settle_exc: Exception | None = None,
    ):
        self.is_valid = is_valid
        self.invalid_reason = invalid_reason
        self.settle_success = settle_success
        self.settle_error = settle_error
        self.tx = tx
        self.fee_payer = fee_payer
        self.verify_exc = verify_exc
        self.settle_exc = settle_exc
        self.verify_calls: list[tuple[dict, dict]] = []
        self.settle_calls: list[tuple[dict, dict]] = []

    def fee_payer_for(self, network: str) -> str | None:
        if network.startswith("solana:"):
            return self.fee_payer
        return None

    def verify(self, payment_payload: dict, payment_requirements: dict) -> dict:
        self.verify_calls.append((payment_payload, payment_requirements))
        if self.verify_exc is not None:
            raise self.verify_exc
        out: dict = {"isValid": self.is_valid}
        if self.invalid_reason:
            out["invalidReason"] = self.invalid_reason
        return out

    def settle(self, payment_payload: dict, payment_requirements: dict) -> dict:
        self.settle_calls.append((payment_payload, payment_requirements))
        if self.settle_exc is not None:
            raise self.settle_exc
        out: dict = {
            "success": self.settle_success,
            "transaction": self.tx if self.settle_success else "",
            "network": payment_requirements["network"],
        }
        if self.settle_error:
            out["errorReason"] = self.settle_error
        return out


def x402_test_config(**overrides) -> dict:
    cfg = server.load_config()
    cfg["success_url"] = "https://example.invalid/complete"
    cfg.update(overrides)
    return cfg


def signed_x402_header(requirement: dict) -> str:
    return x402.encode_b64_json(
        {
            "x402Version": 2,
            "accepted": requirement,
            "payload": {"signature": "0x" + "11" * 65},
        }
    )


class Stage0X402AndDiscoveryTests(unittest.TestCase):
    def test_unpaid_402_emits_x402_v2_payment_required_and_bazaar(self) -> None:
        body = request_body("verify_pharma_p1_p2_verified")
        stripe = FakeStripe()
        facilitator = FakeFacilitator()
        app = server.Stage0App({}, stripe, x402_test_config(), {}, facilitator=facilitator)
        status, headers, quote = app.post_checks(verifier.canonical_json(body), {})
        self.assertEqual(status, 402)
        self.assertIn("PAYMENT-REQUIRED", headers)
        required = x402.decode_b64_json(headers["PAYMENT-REQUIRED"])
        self.assertIsNotNone(required)
        assert required is not None
        self.assertEqual(required["x402Version"], 2)
        self.assertEqual(required["resource"]["url"], "https://getwetware.xyz/checks")
        accepts = [(a["network"], a["payTo"], a["amount"], a["asset"]) for a in required["accepts"]]
        self.assertEqual(
            accepts,
            [
                (
                    "eip155:8453",
                    "0x88A177F34a005B25Cd52D76b1Cc1440E66069F9c",
                    "500000",
                    "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
                ),
                (
                    "solana:5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp",
                    "CMh6Hc5koFPgoqh9zPqw9svfYKqyU1enyATdNXG4gbj5",
                    "500000",
                    "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
                ),
            ],
        )
        self.assertEqual(
            required["accepts"][1]["extra"]["feePayer"],
            "CjNFTjvBhbJJd2B5ePPMHRLx1ELZpa8dwQgGL727eKww",
        )
        bazaar = required["extensions"]["bazaar"]
        self.assertEqual(bazaar["info"]["input"]["method"], "POST")
        self.assertEqual(bazaar["info"]["input"]["bodyType"], "json")
        self.assertIn("schema", bazaar)
        self.assertIn("x402", quote)

    def test_x402_paid_check_settles_caches_and_replays_idempotently(self) -> None:
        body = request_body("verify_pharma_p1_p2_verified")
        raw = verifier.canonical_json(body)
        store: dict = {}
        lemmas: dict = {}
        stripe = FakeStripe()
        facilitator = FakeFacilitator()
        app = server.Stage0App(store, stripe, x402_test_config(), lemmas, facilitator=facilitator)

        status, headers, _ = app.post_checks(raw, {})
        self.assertEqual(status, 402)
        required = x402.decode_b64_json(headers["PAYMENT-REQUIRED"])
        assert required is not None
        evm_req = required["accepts"][0]
        sig = signed_x402_header(evm_req)

        status, paid_headers, accepted = app.post_checks(raw, {"PAYMENT-SIGNATURE": sig})
        self.assertEqual(status, 202)
        self.assertIn("PAYMENT-RESPONSE", paid_headers)
        settled = x402.decode_b64_json(paid_headers["PAYMENT-RESPONSE"])
        assert settled is not None
        self.assertTrue(settled["success"])
        self.assertEqual(len(facilitator.verify_calls), 1)
        self.assertEqual(len(facilitator.settle_calls), 1)
        self.assertEqual(store["metric:collected_cents"], 50)
        self.assertEqual(store["metric:paid_checks"], 1)
        self.assertGreater(len(lemmas), 0)

        # Replay with same PAYMENT-SIGNATURE and same body is idempotent without re-settling
        replay_status, replay_headers, replay_body = app.post_checks(raw, {"PAYMENT-SIGNATURE": sig})
        self.assertEqual(replay_status, 202)
        self.assertEqual(replay_body["job_id"], accepted["job_id"])
        self.assertIn("PAYMENT-RESPONSE", replay_headers)
        self.assertEqual(len(facilitator.settle_calls), 1)

        # Reusing same PAYMENT-SIGNATURE for a different body returns 409
        other = verifier.canonical_json(request_body("gate_action_valid_spend_cap"))
        conflict_status, _, conflict_body = app.post_checks(other, {"PAYMENT-SIGNATURE": sig})
        self.assertEqual(conflict_status, 409)
        self.assertEqual(conflict_body["error"], "payment_replay_conflict")

        # Repeat unpaid call on now-cached artifact is free (flywheel)
        free_status, _, _ = app.post_checks(raw, {})
        self.assertEqual(free_status, 202)

    def test_x402_refusal_never_settles_and_mismatch_is_rejected(self) -> None:
        bad_body = verifier.canonical_json(request_body("verify_hardware_view_drift_refused"))
        facilitator = FakeFacilitator()
        app = server.Stage0App({}, FakeStripe(), x402_test_config(), {}, facilitator=facilitator)
        dummy_sig = x402.encode_b64_json({"x402Version": 2, "accepted": {}, "payload": {}})
        status, _, body_out = app.post_checks(bad_body, {"PAYMENT-SIGNATURE": dummy_sig})
        self.assertEqual(status, 422)
        self.assertEqual(body_out["refusal_code"], "view_drift")
        self.assertEqual(facilitator.verify_calls, [])
        self.assertEqual(facilitator.settle_calls, [])

        # Wrong amount fails closed before verify/settle
        good_raw = verifier.canonical_json(request_body("gate_action_valid_spend_cap"))
        wrong_sig = signed_x402_header(
            {
                "scheme": "exact",
                "network": "eip155:8453",
                "amount": "10000",
                "asset": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
                "payTo": "0x88A177F34a005B25Cd52D76b1Cc1440E66069F9c",
            }
        )
        status, headers, out = app.post_checks(good_raw, {"PAYMENT-SIGNATURE": wrong_sig})
        self.assertEqual(status, 402)
        self.assertEqual(out["reason"], "requirement_mismatch")
        self.assertIn("PAYMENT-REQUIRED", headers)
        self.assertEqual(facilitator.verify_calls, [])

        # Facilitator rejection returns 402 without storing job
        reject_fac = FakeFacilitator(is_valid=False, invalid_reason="bad_signature")
        app2 = server.Stage0App({}, FakeStripe(), x402_test_config(), {}, facilitator=reject_fac)
        _, h402, _ = app2.post_checks(good_raw, {})
        req = x402.decode_b64_json(h402["PAYMENT-REQUIRED"])
        assert req is not None
        status, _, out = app2.post_checks(
            good_raw, {"PAYMENT-SIGNATURE": signed_x402_header(req["accepts"][0])}
        )
        self.assertEqual(status, 402)
        self.assertEqual(out["reason"], "bad_signature")
        self.assertEqual(reject_fac.settle_calls, [])

    def test_discovery_endpoints_and_mcp_streamable_http(self) -> None:
        store: dict = {}
        facilitator = FakeFacilitator()
        app = server.Stage0App(store, FakeStripe(), x402_test_config(), {}, facilitator=facilitator)
        ready = threading.Event()
        holder: dict = {}

        def on_ready(http_server) -> None:
            holder["server"] = http_server
            ready.set()

        thread = threading.Thread(
            target=server.serve,
            args=(0, app),
            kwargs={"on_ready": on_ready},
            daemon=True,
        )
        thread.start()
        self.assertTrue(ready.wait(5))
        http_server = holder["server"]
        base = f"http://127.0.0.1:{http_server.server_address[1]}"
        try:
            # GET /checks JSON offer
            with urllib.request.urlopen(f"{base}/checks", timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                self.assertIn("openapi.json", resp.headers["Link"])
                offer_json = json.loads(resp.read())
            self.assertEqual(offer_json["service"], "wetware verifier")
            self.assertEqual(offer_json["payment"]["x402"]["version"], 2)

            # GET /checks Markdown negotiation
            md_req = urllib.request.Request(f"{base}/checks", headers={"Accept": "text/markdown"})
            with urllib.request.urlopen(md_req, timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                self.assertIn("text/markdown", resp.headers["Content-Type"])
                self.assertIn("PAYMENT-SIGNATURE", resp.read().decode("utf-8"))

            # GET /checks/openapi.json, /checks/bot.txt, /.well-known/x402
            with urllib.request.urlopen(f"{base}/checks/openapi.json", timeout=5) as resp:
                spec = json.loads(resp.read())
            self.assertEqual(spec["openapi"], "3.1.0")
            self.assertIn("/checks", spec["paths"])
            with urllib.request.urlopen(f"{base}/checks/bot.txt", timeout=5) as resp:
                self.assertIn("wetware verifier", resp.read().decode("utf-8"))
            with urllib.request.urlopen(f"{base}/.well-known/x402", timeout=5) as resp:
                wk = json.loads(resp.read())
            self.assertEqual(wk["x402Version"], 2)

            # OPTIONS /checks/mcp CORS
            opt = urllib.request.Request(f"{base}/checks/mcp", method="OPTIONS")
            with urllib.request.urlopen(opt, timeout=5) as resp:
                self.assertEqual(resp.status, 204)
                self.assertEqual(resp.headers["Access-Control-Allow-Origin"], "*")

            # HEAD liveness probes & OPTIONS on /checks and discovery endpoints
            for path in ("/checks", "/checks/openapi.json", "/checks/bot.txt", "/.well-known/x402"):
                head_req = urllib.request.Request(f"{base}{path}", method="HEAD")
                with urllib.request.urlopen(head_req, timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertEqual(resp.read(), b"")
            opt_checks = urllib.request.Request(f"{base}/checks", method="OPTIONS")
            with urllib.request.urlopen(opt_checks, timeout=5) as resp:
                self.assertEqual(resp.status, 204)
                self.assertEqual(resp.headers["Access-Control-Allow-Origin"], "*")

            # GET and HEAD on /checks/mcp return 405 Method Not Allowed (Streamable HTTP MCP)
            for method in ("GET", "HEAD"):
                mcp_bad = urllib.request.Request(f"{base}/checks/mcp", method=method)
                with self.assertRaises(urllib.error.HTTPError) as exc:
                    urllib.request.urlopen(mcp_bad, timeout=5)
                self.assertEqual(exc.exception.code, 405)
                self.assertEqual(exc.exception.headers["Allow"], "POST, OPTIONS")
                exc.exception.close()

            def mcp_call(payload: dict) -> dict:
                req = urllib.request.Request(
                    f"{base}/checks/mcp",
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    return json.loads(resp.read())

            init = mcp_call({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
            self.assertEqual(init["result"]["serverInfo"]["name"], "wetware-verifier")

            listed = mcp_call({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
            tool_names = [t["name"] for t in listed["result"]["tools"]]
            self.assertEqual(
                tool_names,
                ["get_verifier_offer", "gate_action", "verify_artifact", "confirm_binding", "get_check_result"],
            )

            # Unpaid gate_action via MCP returns _meta["x402/payment-required"]
            gate_req = request_body("gate_action_valid_spend_cap")["request"]
            unpaid = mcp_call(
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {"name": "gate_action", "arguments": {"request": gate_req}},
                }
            )
            self.assertTrue(unpaid["result"]["isError"])
            pay_req = unpaid["result"]["_meta"]["x402/payment-required"]
            self.assertEqual(pay_req["x402Version"], 2)

            # Paid retry via MCP _meta["x402/payment"] returns verdict + payment-response
            paid = mcp_call(
                {
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "tools/call",
                    "params": {
                        "name": "gate_action",
                        "arguments": {"request": gate_req},
                        "_meta": {
                            "x402/payment": {
                                "x402Version": 2,
                                "accepted": pay_req["accepts"][0],
                                "payload": {"signature": "0x" + "22" * 65},
                            }
                        },
                    },
                }
            )
            self.assertFalse(paid["result"].get("isError", False))
            self.assertEqual(paid["result"]["structuredContent"]["result"]["verdict"], "verified")
            self.assertTrue(paid["result"]["_meta"]["x402/payment-response"]["success"])
        finally:
            http_server.shutdown()
            http_server.server_close()
            thread.join(timeout=5)

    def test_empty_probe_returns_402_discovery_challenge_without_stripe(self) -> None:
        stripe = FakeStripe()
        app = server.Stage0App({}, stripe, x402_test_config(), {}, facilitator=FakeFacilitator())
        status, headers, _body = app.post_checks(b"", {})
        self.assertEqual(status, 402)
        self.assertIn("PAYMENT-REQUIRED", headers)
        decoded = x402.decode_b64_json(headers["PAYMENT-REQUIRED"])
        assert decoded is not None
        self.assertEqual(decoded["x402Version"], 2)
        self.assertIn("bazaar", decoded["extensions"])
        self.assertEqual(len(stripe.create_calls), 0)
        # Non-empty invalid JSON or empty object still refuses with 422
        st2, _, _ = app.post_checks(b"{}", {})
        self.assertEqual(st2, 422)

    def test_server_json_mcp_registry_manifest(self) -> None:
        manifest = json.loads((ROOT / "server.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["name"], "xyz.getwetware/verifier")
        self.assertEqual(manifest["remotes"][0]["type"], "streamable-http")
        self.assertEqual(manifest["remotes"][0]["url"], "https://getwetware.xyz/checks/mcp")


if __name__ == "__main__":
    unittest.main()
