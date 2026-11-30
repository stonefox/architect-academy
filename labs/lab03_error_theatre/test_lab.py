import importlib.util
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from fake_tools import (  # noqa: E402
    ScriptedTool, SleepRecorder, fake_empty, fake_error, fake_success,
)


def _load():
    if os.environ.get("CAA_USE_SOLUTION") == "1":
        name = "solution.py"
    elif os.environ.get("CAA_USE_ORIG") == "1":
        name = "student.orig.py"
    else:
        name = "student.py"
    spec = importlib.util.spec_from_file_location("lab_under_test", os.path.join(HERE, name))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


mod = _load()

PARCELS = [{"parcel_id": "KP1", "status": "delayed"}]
TRANSIENT = fake_error("transient", "Depot API timed out after 10s", True)


def body(result):
    return json.loads(result["content"][0]["text"])


class LabCase(unittest.TestCase):
    longMessage = False


class TestBuilders(LabCase):
    def test_01_success_shape(self):
        """success_result: isError False, results and count"""
        r = mod.success_result(PARCELS)
        self.assertIs(r.get("isError"), False, "A successful result has isError False.")
        self.assertEqual(r["content"][0]["type"], "text", "MCP content is a list of blocks; the first is {'type': 'text', 'text': ...}.")
        self.assertEqual(body(r), {"results": PARCELS, "count": 1}, "Payload should be {'results': [...], 'count': n}. Got: %s" % body(r))

    def test_02_empty_is_not_an_error(self):
        """An empty search is a SUCCESS"""
        r = mod.empty_result("KP999")
        self.assertIs(r.get("isError"), False, "No matches is a valid answer, not a failure. isError must be False, or the agent will retry or panic for nothing.")
        b = body(r)
        self.assertEqual((b.get("results"), b.get("count")), ([], 0), "Empty payload should have results [] and count 0.")
        self.assertEqual(b.get("query"), "KP999", "Echo the query so the agent knows what was searched.")

    def test_03_transient_error(self):
        """transient: isError True, retryable"""
        r = mod.error_result("transient", "Depot API timed out")
        self.assertIs(r.get("isError"), True, "Errors must set isError True.")
        b = body(r)
        self.assertEqual(b.get("errorCategory"), "transient", "errorCategory should be 'transient'.")
        self.assertIs(b.get("isRetryable"), True, "Transient errors (timeouts, service blips) are worth retrying: isRetryable True.")
        self.assertEqual(b.get("message"), "Depot API timed out", "Keep the technical message for the agent.")

    def test_04_validation_and_permission_not_retryable(self):
        """validation / permission: do not retry"""
        for cat in ("validation", "permission"):
            b = body(mod.error_result(cat, "details"))
            self.assertEqual(b.get("errorCategory"), cat, "errorCategory should be %r." % cat)
            self.assertIs(b.get("isRetryable"), False, "%s errors will fail the same way again: isRetryable False." % cat)

    def test_05_business_error_has_customer_message(self):
        """business: not retryable, with a friendly customer_message"""
        r = mod.error_result("business", "Refund window of 30 days exceeded", customer_message="Sorry, this order is past our 30-day refund window.")
        b = body(r)
        self.assertIs(b.get("isRetryable"), False, "A policy violation will not change on retry: isRetryable False.")
        self.assertEqual(b.get("customer_message"), "Sorry, this order is past our 30-day refund window.", "Business errors carry a customer_message the agent can say out loud.")

    def test_06_business_error_requires_customer_message(self):
        """A business error without customer_message is a bug"""
        with self.assertRaises(ValueError, msg="A business error without a customer_message should raise ValueError."):
            mod.error_result("business", "Over limit")

    def test_07_unknown_category_rejected(self):
        """Only the 4 categories are allowed"""
        with self.assertRaises(ValueError, msg="An unknown errorCategory should raise ValueError. Use: transient, validation, business, permission."):
            mod.error_result("oops", "something")

    def test_08_non_business_has_no_customer_message(self):
        """customer_message belongs to business errors only"""
        b = body(mod.error_result("transient", "timeout"))
        self.assertNotIn("customer_message", b, "Only business errors get a customer_message.")


class TestParse(LabCase):
    def test_09_parse_success(self):
        """parse: success"""
        self.assertEqual(mod.parse_tool_result(fake_success(PARCELS))["kind"], "success", "A result with items is 'success'.")

    def test_10_parse_empty(self):
        """parse: empty is not error"""
        parsed = mod.parse_tool_result(fake_empty())
        self.assertEqual(parsed["kind"], "empty", "isError False with results [] is 'empty': a valid answer, not an error.")

    def test_11_parse_error(self):
        """parse: error is not empty"""
        parsed = mod.parse_tool_result(TRANSIENT)
        self.assertEqual(parsed["kind"], "error", "isError True means 'error'. Check isError FIRST, before looking at results.")
        self.assertEqual(parsed["data"]["errorCategory"], "transient", "data should hold the parsed error JSON.")


class TestRecovery(LabCase):
    def run_it(self, results, **kw):
        tool = ScriptedTool(results)
        sleeps = SleepRecorder()
        out = mod.run_with_recovery(tool, "KP1", sleeps, **kw)
        return out, tool, sleeps

    def test_12_success_first_try(self):
        """No retry when it works"""
        out, tool, sleeps = self.run_it([fake_success(PARCELS)])
        self.assertEqual((out["status"], out["attempts"]), ("ok", 1), "First-try success should return status 'ok' with attempts 1. Got %s" % out)
        self.assertEqual(sleeps.delays, [], "No sleeping when nothing failed.")

    def test_13_transient_then_success(self):
        """Retry transient errors locally, with backoff"""
        out, tool, sleeps = self.run_it([TRANSIENT, TRANSIENT, fake_success(PARCELS)])
        self.assertEqual(out["status"], "ok", "Two timeouts then success: the subagent should recover by itself. Got %s" % out)
        self.assertEqual(out["attempts"], 3, "attempts should count every call (3).")
        self.assertEqual(sleeps.delays, [1, 2], "Call sleep(2 ** (attempt - 1)) between attempts: expected delays [1, 2], got %s" % sleeps.delays)

    def test_14_gives_up_with_structured_context(self):
        """Transient forever: give up with context for the coordinator"""
        out, tool, sleeps = self.run_it([TRANSIENT] * 3, partial_results=[{"parcel_id": "KP0"}])
        self.assertEqual(tool.call_count, 3, "max_attempts is 3 by default: expected 3 calls, got %d." % tool.call_count)
        self.assertEqual(out["status"], "failed", "After giving up, status is 'failed'.")
        self.assertEqual(out["failure_type"], "transient", "failure_type should be the errorCategory.")
        self.assertEqual(out["attempted_query"], "KP1", "Tell the coordinator what you tried: attempted_query.")
        self.assertEqual(out["partial_results"], [{"parcel_id": "KP0"}], "Pass partial_results through so the coordinator keeps what was found.")
        self.assertTrue(out["alternatives"], "Give the coordinator alternatives to try (use the ALTERNATIVES table).")
        self.assertEqual(out["attempts"], 3, "attempts should be 3.")
        self.assertEqual(sleeps.delays, [1, 2], "Sleep only BETWEEN attempts (no sleep after the last failure).")

    def test_15_validation_not_retried(self):
        """validation error: one attempt only"""
        out, tool, sleeps = self.run_it([fake_error("validation", "parcel_id must start with KP", False)])
        self.assertEqual(tool.call_count, 1, "Retrying a validation error just fails again. Called %d times." % tool.call_count)
        self.assertEqual(out["failure_type"], "validation", "failure_type should be 'validation'.")
        self.assertEqual(sleeps.delays, [], "No sleeping before giving up on a non-retryable error.")

    def test_16_permission_not_retried(self):
        """permission error: one attempt only"""
        out, tool, _ = self.run_it([fake_error("permission", "No access to depot data", False)])
        self.assertEqual((tool.call_count, out["failure_type"]), (1, "permission"), "Permission errors are not retryable. Got %s" % out)

    def test_17_business_not_retried_and_keeps_customer_message(self):
        """business error: one attempt, customer_message kept"""
        out, tool, _ = self.run_it([fake_error("business", "Refund window exceeded", False, "Sorry, this order is past the refund window.")])
        self.assertEqual(tool.call_count, 1, "Policy errors are not retryable.")
        self.assertEqual(out.get("customer_message"), "Sorry, this order is past the refund window.", "Pass customer_message up so the agent can explain it kindly.")

    def test_18_empty_is_not_reported_as_error(self):
        """Trap: valid empty result reported as a failure (or retried)"""
        out, tool, sleeps = self.run_it([fake_empty()])
        self.assertEqual(out["status"], "empty", "No matches is status 'empty', a successful query with nothing found. Got %s" % out)
        self.assertNotIn("failure_type", out, "An empty result is not a failure; do not attach failure_type.")
        self.assertEqual(tool.call_count, 1, "Do not retry an empty result.")

    def test_19_error_is_not_reported_as_empty_success(self):
        """Trap: swallowing an error as 'no results'"""
        out, _, _ = self.run_it([TRANSIENT] * 3)
        self.assertNotIn(out["status"], ("ok", "empty"), "A failed search must never look like success or 'no results'. That hides the outage from the coordinator.")
        self.assertIn("failure_type", out, "Failures need failure_type so the coordinator can decide what to do.")

    def test_20_max_attempts_is_respected(self):
        """max_attempts parameter"""
        out, tool, _ = self.run_it([TRANSIENT] * 5, max_attempts=2)
        self.assertEqual(tool.call_count, 2, "max_attempts=2 means 2 calls, not %d." % tool.call_count)


if __name__ == "__main__":
    unittest.main()
