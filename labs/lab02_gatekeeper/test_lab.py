import importlib.util
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from fake_claude import (  # noqa: E402
    FakeClaude, final_response, reset_ids, tool_response, tool_use_block,
)
from mini_runtime import AgentRuntime, make_tools  # noqa: E402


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

EMAIL = "sam@example.nz"


def call(name, **tool_input):
    return tool_response(tool_use_block(name, tool_input))


def run_script(script, hooks=True):
    """Run the scripted model through the runtime with the learner's hooks."""
    reset_ids()
    model = FakeClaude(script)
    runtime = AgentRuntime(
        model, make_tools(),
        pre_hook=mod.pre_tool_use if hooks else None,
        post_hook=mod.post_tool_use if hooks else None,
    )
    runtime.run("Please refund my lost parcel.")
    return runtime


def names(runtime):
    return [n for n, _ in runtime.executed]


def last_results(runtime):
    """tool_result blocks in the latest user message the model received."""
    return [m for m in runtime.messages if m["role"] == "user"][-1]["content"]


class LabCase(unittest.TestCase):
    longMessage = False


class TestIdentityGate(LabCase):
    def test_01_lookup_blocked_before_verification(self):
        """lookup_order before get_customer is blocked"""
        rt = run_script([call("lookup_order", order_id="O-1"), final_response("ok")])
        self.assertNotIn("lookup_order", names(rt), "lookup_order ran before the customer was verified. A prompt can ask the model to verify first; a hook makes sure it does.")
        self.assertEqual(len(rt.blocked), 1, "The pre-tool-use hook should have blocked exactly one call.")

    def test_02_refund_blocked_before_verification(self):
        """process_refund before get_customer is blocked"""
        rt = run_script([call("process_refund", customer_id="C-1001", order_id="O-1", amount=50, reason="lost"), final_response("ok")])
        self.assertNotIn("process_refund", names(rt), "Money moved before identity was verified! Block process_refund until get_customer returned a verified id.")

    def test_03_block_message_helps_the_model_recover(self):
        """The block message must tell the model what to do next"""
        rt = run_script([call("lookup_order", order_id="O-1"), final_response("ok")])
        res = last_results(rt)[0]
        self.assertIs(res.get("is_error"), True, "A blocked call should come back to the model as an is_error tool_result.")
        self.assertIn("get_customer", res["content"], "Your block message should name the prerequisite tool (get_customer) so the model can recover instead of giving up.")

    def test_04_model_recovers_then_is_allowed(self):
        """Verify, then the same tools work"""
        rt = run_script([
            call("lookup_order", order_id="O-1"),
            call("get_customer", email=EMAIL),
            call("lookup_order", order_id="O-1"),
            call("process_refund", customer_id="C-1001", order_id="O-1", amount=120, reason="lost in transit"),
            final_response("Refunded."),
        ])
        self.assertEqual(names(rt), ["get_customer", "lookup_order", "process_refund"], "After get_customer returns a verified customer, the gate should open. Executed tools: %s" % names(rt))

    def test_05_unverified_customer_does_not_unlock(self):
        """get_customer ran but verified is False: stay locked"""
        rt = run_script([
            call("get_customer", email="nobody@example.nz"),
            call("lookup_order", order_id="O-1"),
            final_response("ok"),
        ])
        self.assertNotIn("lookup_order", names(rt), "get_customer returned verified: False. Only a VERIFIED customer id should unlock the gated tools.")

    def test_06_other_tools_pass_through(self):
        """The hook must not block tools it has no rule for"""
        self.assertIsNone(mod.pre_tool_use("get_customer", {"email": EMAIL}, {}), "get_customer must always be allowed, otherwise nobody can ever verify. Return None to allow.")


class TestRefundLimit(LabCase):
    def verified_session(self):
        return {"verified_customer_id": "C-1001"}

    def test_07_over_limit_is_redirected(self):
        """A $750 refund goes to a human instead"""
        rt = run_script([
            call("get_customer", email=EMAIL),
            call("process_refund", customer_id="C-1001", order_id="O-1", amount=750, reason="parcel lost, depot scan missing"),
            final_response("A human will follow up."),
        ])
        self.assertNotIn("process_refund", names(rt), "A $750 refund was processed. Anything over $500 must be stopped before it runs.")
        self.assertIn("escalate_to_human", names(rt), "Redirect the over-limit refund to escalate_to_human.")

    def test_08_handoff_has_everything_a_human_needs(self):
        """Structured handoff: customer_id, root_cause, refund_amount, recommended_action"""
        rt = run_script([
            call("get_customer", email=EMAIL),
            call("process_refund", customer_id="C-1001", order_id="O-1", amount=750, reason="parcel lost, depot scan missing"),
            final_response("ok"),
        ])
        handoff = [i for n, i in rt.executed if n == "escalate_to_human"][0]
        self.assertEqual(sorted(handoff.keys()), ["customer_id", "recommended_action", "refund_amount", "root_cause"], "The handoff needs exactly: customer_id, root_cause, refund_amount, recommended_action. Got: %s" % sorted(handoff.keys()))
        self.assertEqual(handoff["customer_id"], "C-1001", "customer_id should be the VERIFIED id from the session.")
        self.assertEqual(handoff["refund_amount"], 750, "refund_amount should be the number 750.")
        self.assertIn("depot scan missing", handoff["root_cause"], "root_cause should carry the reason the model gave.")
        self.assertTrue(isinstance(handoff["recommended_action"], str) and len(handoff["recommended_action"]) > 10, "recommended_action should be a real sentence for the human agent.")

    def test_09_model_gets_an_answer_for_the_refund_call(self):
        """The original tool_use still gets a tool_result"""
        rt = run_script([
            call("get_customer", email=EMAIL),
            call("process_refund", customer_id="C-1001", order_id="O-1", amount=750, reason="lost"),
            final_response("ok"),
        ])
        res = last_results(rt)[0]
        self.assertIn("escalat", res["content"].lower(), "The model should be told the case was escalated, so it can explain this to the customer.")

    def test_10_exactly_500_is_allowed(self):
        """Boundary: the limit is 'over $500'"""
        out = mod.pre_tool_use("process_refund", {"amount": 500, "reason": "x", "order_id": "O-1"}, self.verified_session())
        self.assertIsNone(out, "A refund of exactly $500 is allowed. Block only amounts MORE than REFUND_LIMIT.")

    def test_11_just_over_500_is_redirected(self):
        """Boundary: 500.01 is over"""
        out = mod.pre_tool_use("process_refund", {"amount": 500.01, "reason": "x", "order_id": "O-1"}, self.verified_session())
        self.assertIsNotNone(out, "$500.01 is over the limit and must be redirected.")
        self.assertEqual(out.get("action"), "redirect", "Use redirect(...) so a human gets the case, not just block(...).")
        self.assertEqual(out.get("tool_name"), "escalate_to_human", "Redirect to escalate_to_human.")

    def test_12_build_handoff_directly(self):
        """build_handoff on its own"""
        h = mod.build_handoff({"verified_customer_id": "C-9"}, {"amount": 900, "reason": "damaged", "order_id": "O-5"})
        self.assertEqual((h["customer_id"], h["refund_amount"], h["root_cause"]), ("C-9", 900, "damaged"), "build_handoff should copy customer id from session, and amount and reason from tool_input.")


class TestNormaliser(LabCase):
    def test_13_unix_seconds(self):
        """Unix seconds to ISO 8601 UTC"""
        self.assertEqual(mod.to_iso_utc(1741032000), "2025-03-03T20:00:00Z", "Unix 1741032000 is 2025-03-03T20:00:00Z.")

    def test_14_unix_milliseconds(self):
        """Unix milliseconds to ISO 8601 UTC"""
        self.assertEqual(mod.to_iso_utc(1741032000000), "2025-03-03T20:00:00Z", "A 13-digit number is milliseconds. Divide by 1000 first.")

    def test_15_iso_with_offset(self):
        """ISO with +13:00 offset converts to UTC"""
        self.assertEqual(mod.to_iso_utc("2025-03-04T09:15:00+13:00"), "2025-03-03T20:15:00Z", "9:15am at +13:00 is 8:15pm the previous day in UTC. Use astimezone(timezone.utc).")

    def test_16_iso_with_z_and_naive(self):
        """ISO with Z, and ISO without any offset (assume UTC)"""
        self.assertEqual(mod.to_iso_utc("2025-03-03T20:00:00Z"), "2025-03-03T20:00:00Z", "A trailing Z means UTC. Python 3.9 needs Z replaced with +00:00 before fromisoformat.")
        self.assertEqual(mod.to_iso_utc("2025-03-03T20:00:00"), "2025-03-03T20:00:00Z", "No offset: treat as UTC.")

    def test_17_status_codes_per_tool(self):
        """Numeric status becomes a word, using the right tool's table"""
        a = mod.normalise_result("lookup_order", {"order_id": "O-1", "status": 2})
        b = mod.normalise_result("process_refund", {"refund_id": "R-1", "status": 1})
        self.assertEqual(a["status"], "shipped", "lookup_order status 2 means shipped.")
        self.assertEqual(b["status"], "approved", "process_refund status 1 means approved. Each tool has its own table.")

    def test_18_unknown_status(self):
        """Unknown codes are labelled, not crashed on"""
        out = mod.normalise_result("lookup_order", {"status": 99})
        self.assertEqual(out["status"], "unknown(99)", "Use 'unknown(<code>)' for codes missing from the table.")

    def test_19_nested_and_other_fields_untouched(self):
        """Walks nested dicts and lists; leaves other fields alone"""
        raw = {"order_id": "O-1", "verified": True, "count": 3, "shipped_at": "2025-03-04T09:15:00+13:00",
               "events": [{"event": "scanned", "at": 1741032000}]}
        out = mod.normalise_result("lookup_order", raw)
        self.assertEqual(out["events"][0]["at"], "2025-03-03T20:00:00Z", "Time fields inside a list of dicts must be normalised too.")
        self.assertEqual(out["shipped_at"], "2025-03-03T20:15:00Z", "shipped_at should be converted.")
        self.assertEqual((out["order_id"], out["verified"], out["count"]), ("O-1", True, 3), "Fields that are not times or status codes must stay exactly as they were (booleans too).")

    def test_20_original_is_not_modified(self):
        """Return a copy"""
        raw = {"status": 2, "shipped_at": 1741032000}
        mod.normalise_result("lookup_order", raw)
        self.assertEqual(raw, {"status": 2, "shipped_at": 1741032000}, "normalise_result changed the input dict. Build and return a new one.")

    def test_21_model_sees_normalised_data(self):
        """End to end: the tool_result the model reads is tidy"""
        rt = run_script([
            call("get_customer", email=EMAIL),
            call("lookup_order", order_id="O-1"),
            final_response("ok"),
        ])
        content = json.loads(last_results(rt)[0]["content"])
        self.assertEqual(content["status"], "shipped", "The model should see 'shipped', not the number 2. Did post_tool_use return the normalised result?")
        self.assertEqual(content["shipped_at"], "2025-03-03T20:15:00Z", "The model should see one time format everywhere.")

    def test_22_post_hook_records_verification(self):
        """post_tool_use saves the verified id in the session"""
        session = {}
        mod.post_tool_use("get_customer", {"email": EMAIL},
                          {"customer_id": "C-1001", "verified": True, "created_at": 1577836800}, session)
        self.assertEqual(session.get("verified_customer_id"), "C-1001", "After a verified get_customer, store session['verified_customer_id'].")
        s2 = {}
        mod.post_tool_use("get_customer", {"email": "x"}, {"customer_id": None, "verified": False}, s2)
        self.assertNotIn("verified_customer_id", s2, "An unverified customer must not be stored.")


if __name__ == "__main__":
    unittest.main()
