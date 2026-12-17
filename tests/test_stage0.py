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


if __name__ == "__main__":
    unittest.main()
