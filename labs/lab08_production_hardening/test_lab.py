"""Tests for Lab 08 - Production Hardening. Run: python3 -m unittest -v test_lab"""
import importlib
import os
import random
import unittest

import fakes

lab = importlib.import_module("solution" if os.environ.get("CAA_USE_SOLUTION") == "1" else "student")


class TestRetries(unittest.TestCase):
    def run_call(self, script, **kw):
        server = fakes.FakePaymentServer(script)
        sleeps = []
        kw.setdefault("rand", lambda: 0.5)
        result = lab.call_with_retries(server.charge, {"amount": 50}, sleep=sleeps.append, **kw)
        return server, sleeps, result

    def test_timeout_after_execute_no_double_charge(self):
        server, sleeps, result = self.run_call(["timeout_after_run"])
        self.assertEqual(server.charges, [50],
                         "The first call charged but the reply was lost. A retry with a NEW key would charge "
                         "twice. Reuse the same idempotency key so the server replays the original result.")
        self.assertEqual(result["status"], "charged")

    def test_one_key_for_all_attempts(self):
        server, _, _ = self.run_call(["rate_limit", "timeout_after_run"])
        self.assertEqual(len(server.keys_received), 3)
        self.assertEqual(len(set(server.keys_received)), 1,
                         "ONE idempotency key per logical operation, reused on every retry.")

    def test_new_operation_new_key(self):
        server = fakes.FakePaymentServer()
        lab.call_with_retries(server.charge, {"amount": 1}, sleep=lambda s: None)
        lab.call_with_retries(server.charge, {"amount": 2}, sleep=lambda s: None)
        self.assertEqual(len(set(server.keys_received)), 2, "Two different payments need two different keys.")
        self.assertEqual(server.charges, [1, 2])

    def test_honours_retry_after(self):
        _, sleeps, _ = self.run_call([("rate_limit", 7)])
        self.assertEqual(sleeps, [7], "A 429 with retry-after: wait exactly what the server asked, no jitter.")

    def test_exponential_backoff_with_jitter(self):
        _, sleeps, _ = self.run_call(["rate_limit", "rate_limit", "rate_limit"], base_delay=1.0)
        self.assertEqual(sleeps, [0.5, 1.0, 2.0],
                         "With rand=0.5 the delays should be rand * base * 2**attempt = 0.5, 1.0, 2.0.")

    def test_jitter_is_used(self):
        server = fakes.FakePaymentServer(["rate_limit"])
        sleeps = []
        lab.call_with_retries(server.charge, {"amount": 5}, sleep=sleeps.append, rand=lambda: 0.1)
        self.assertEqual(sleeps, [0.1], "Delay must be scaled by rand() (jitter) so clients do not retry in lockstep.")

    def test_delay_capped(self):
        _, sleeps, _ = self.run_call(["rate_limit"] * 4, base_delay=10, max_delay=15, max_attempts=6)
        self.assertTrue(all(s <= 15 for s in sleeps), "Backoff must never exceed max_delay.")

    def test_gives_up_after_max_attempts(self):
        server = fakes.FakePaymentServer(["rate_limit"] * 5)
        sleeps = []
        with self.assertRaises(fakes.RateLimitError):
            lab.call_with_retries(server.charge, {"amount": 5}, max_attempts=3, sleep=sleeps.append,
                                  rand=lambda: 1.0)
        self.assertEqual(len(server.keys_received), 3)
        self.assertEqual(len(sleeps), 2, "No point sleeping after the last failed attempt.")

    def test_other_errors_propagate(self):
        def boom(payload, key):
            raise KeyError("bug")
        with self.assertRaises(KeyError):
            lab.call_with_retries(boom, {}, sleep=lambda s: None)


class TestCaching(unittest.TestCase):
    TOOLS = [{"name": "lookup_parcel", "description": "d", "input_schema": {"type": "object"}}]
    SYSTEM = "You are the Kiwi Parcel support agent."
    REF = "REFERENCE: " + "tariff table " * 50

    def build(self, fn, i):
        return fn(self.TOOLS, self.SYSTEM, self.REF, "2026-11-30T10:%02d:00Z" % i, "Where is parcel %d?" % i)

    def test_hit_rate_over_20_calls(self):
        sim = fakes.CacheSimulator()
        for i in range(20):
            sim.call(self.build(lab.build_cached_request, i))
        self.assertGreater(sim.hit_rate(), 0.9,
                           "Stable content (tools, system, reference) must come first and be identical every "
                           "call; the changing timestamp and question go after the breakpoint.")

    def test_bad_version_gets_zero(self):
        sim = fakes.CacheSimulator()
        for i in range(20):
            sim.call(self.build(fakes.bad_cached_request, i))
        self.assertEqual(sim.hit_rate(), 0.0)  # sanity check of the simulator, not your code

    def test_breakpoint_only_on_last_stable_block(self):
        req = self.build(lab.build_cached_request, 1)
        marked = [i for i, b in enumerate(req["system"]) if "cache_control" in b]
        self.assertEqual(marked, [len(req["system"]) - 1],
                         "Put the breakpoint on the LAST stable block so the whole stable prefix is cached.")
        self.assertEqual(req["system"][-1]["cache_control"], {"type": "ephemeral"})
        self.assertEqual(req["system"][-1]["text"], self.REF)

    def test_dynamic_content_after_breakpoint(self):
        req = self.build(lab.build_cached_request, 7)
        stable = repr(req["tools"]) + repr(req["system"])
        self.assertNotIn("2026-11-30T10:07", stable, "A timestamp in tools/system changes the prefix every call.")
        self.assertNotIn("parcel 7", stable)
        user = req["messages"][0]["content"]
        self.assertIn("2026-11-30T10:07", user)
        self.assertIn("Where is parcel 7?", user)
        self.assertEqual(req["tools"], self.TOOLS)


class TestJudge(unittest.TestCase):
    def setUp(self):
        self.judge = fakes.PositionBiasedJudge({"good": 0.9, "okay": 0.5, "close1": 0.60, "close2": 0.65})

    def test_clear_winner_either_order(self):
        self.assertEqual(lab.judge_pairwise(self.judge, "q", "good", "okay"), "A")
        self.assertEqual(lab.judge_pairwise(self.judge, "q", "okay", "good"), "B",
                         "A clear winner must win whichever slot it sits in.")

    def test_close_answers_are_tie(self):
        self.assertEqual(lab.judge_pairwise(self.judge, "q", "close1", "close2"), "tie",
                         "This judge just picks the first answer when they are close. The two orderings "
                         "disagree, so the honest result is a tie, not a win for A.")

    def test_calls_judge_both_ways(self):
        calls = []

        def spy(q, first, second):
            calls.append((first, second))
            return "first"
        lab.judge_pairwise(spy, "q", "x", "y")
        self.assertEqual(sorted(calls), [("x", "y"), ("y", "x")], "Run (A,B) and the swapped (B,A).")


class TestComparison(unittest.TestCase):
    def test_trials_needed(self):
        self.assertEqual(lab.trials_needed(0.1, 0.1), 16)
        self.assertGreater(lab.trials_needed(0.1, 0.05), lab.trials_needed(0.1, 0.1),
                           "Smaller differences need more trials to separate from noise.")
        self.assertEqual(lab.trials_needed(0.0, 0.1), 2, "Always at least 2 trials.")

    def test_small_difference_is_inconclusive(self):
        a = [0.70, 0.80, 0.75, 0.65, 0.85]
        b = [0.72, 0.82, 0.77, 0.67, 0.87]
        out = lab.compare_configs(a, b)
        self.assertAlmostEqual(out["diff"], 0.02)
        self.assertEqual(out["verdict"], "inconclusive",
                         "Config B scored 0.02 higher, but run-to-run spread is ~0.08. That gain could be luck.")

    def test_clear_difference(self):
        a = [0.70, 0.71, 0.70, 0.69, 0.70]
        b = [0.85, 0.86, 0.85, 0.84, 0.85]
        self.assertEqual(lab.compare_configs(a, b)["verdict"], "b_better")
        self.assertEqual(lab.compare_configs(b, a)["verdict"], "a_better")

    def test_reports_mean_and_spread(self):
        out = lab.compare_configs([1.0, 3.0], [2.0, 2.0])
        self.assertAlmostEqual(out["mean_a"], 2.0)
        self.assertAlmostEqual(out["sd_a"], 1.4142135, places=5)
        self.assertEqual(out["sd_b"], 0.0)

    def test_needs_two_trials(self):
        with self.assertRaises(ValueError):
            lab.compare_configs([0.5], [0.6, 0.7])

    def test_with_noisy_fake_runner(self):
        rng = random.Random(1)
        cases = list(range(10))
        a = lab.run_trials(lambda c: 0.70 + rng.gauss(0, 0.1), cases, 8)
        b = lab.run_trials(lambda c: 0.71 + rng.gauss(0, 0.1), cases, 8)
        self.assertEqual(lab.compare_configs(a, b)["verdict"], "inconclusive",
                         "A 0.01 gain under this much noise cannot be told apart from chance.")


if __name__ == "__main__":
    unittest.main()
