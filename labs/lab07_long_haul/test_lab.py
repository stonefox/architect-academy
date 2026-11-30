"""Tests for Lab 07 - Long Haul. Run: python3 -m unittest -v test_lab"""
import importlib
import os
import shutil
import tempfile
import unittest

from fakes import make_order, naive_summarise

lab = importlib.import_module("solution" if os.environ.get("CAA_USE_SOLUTION") == "1" else "student")


class TestFacts(unittest.TestCase):
    def test_extract(self):
        facts = lab.extract_case_facts([make_order("A100", 129.95, "2026-11-02", "shipped")])
        self.assertEqual(facts, {"A100": {"total": 129.95, "order_date": "2026-11-02", "status": "shipped"}},
                         "Keep only amount, date and status per order id.")

    def test_newer_record_wins_and_existing_not_mutated(self):
        existing = {"A100": {"total": 129.95, "order_date": "2026-11-02", "status": "shipped"}}
        snapshot = {"A100": dict(existing["A100"])}
        facts = lab.extract_case_facts([make_order("A100", 129.95, "2026-11-02", "delivered"),
                                        make_order("B200", 40.0, "2026-11-05", "processing")], existing)
        self.assertEqual(facts["A100"]["status"], "delivered", "A later lookup is fresher; it must replace the old status.")
        self.assertIn("B200", facts)
        self.assertEqual(existing, snapshot, "Do not modify the caller's dict; copy it first.")


class TestTrim(unittest.TestCase):
    def test_forty_to_five(self):
        rec = make_order("A100", 129.95, "2026-11-02", "shipped")
        self.assertEqual(len(rec), 40)
        out = lab.trim_tool_output(rec)
        self.assertEqual(len(out), 5, "Tool output piles up in context. Keep only the 5 fields the task needs.")
        self.assertEqual(set(out), set(lab.RETURN_FIELDS))
        self.assertEqual(out["total"], 129.95)

    def test_missing_field_is_skipped(self):
        self.assertEqual(lab.trim_tool_output({"order_id": "A1", "x": 1}), {"order_id": "A1"})


class TestPrompt(unittest.TestCase):
    def setUp(self):
        self.facts = lab.extract_case_facts([make_order("A100", 129.95, "2026-11-02", "shipped")])
        turns = ["Customer: order A100 cost 129.95 on 2026-11-02, I want a refund by 2026-12-01"]
        self.summary = naive_summarise(turns)
        self.prompt = lab.build_prompt(self.facts, ["Customer wants a refund"], self.summary,
                                       ["Customer: any update?"])

    def test_summary_really_loses_numbers(self):
        self.assertNotIn("129.95", self.summary)

    def test_facts_survive_outside_summary(self):
        for needle in ("A100", "129.95", "2026-11-02", "shipped"):
            self.assertIn(needle, self.prompt,
                          "'%s' is gone. Summaries blur numbers and dates, so transactional facts must live "
                          "in their own block that is never summarised." % needle)

    def test_section_order(self):
        p = self.prompt
        heads = ["## CASE FACTS", "## KEY FINDINGS", "## EARLIER CONVERSATION (SUMMARY)", "## RECENT TURNS"]
        for h in heads:
            self.assertIn(h, p, "Missing header %s. Explicit headers help the model locate each section." % h)
        pos = [p.index(h) for h in heads]
        self.assertEqual(pos, sorted(pos),
                         "Order matters: facts and key findings first (start of input is read most reliably), "
                         "then the summary, then the latest turns.")

    def test_facts_before_summary_text(self):
        self.assertLess(self.prompt.index("129.95"), self.prompt.index("Earlier the customer discussed"))


class TestScratchpad(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.d)

    def test_survives_reset(self):
        p = os.path.join(self.d, "scratch.json")
        self.assertEqual(lab.read_findings(p), [])
        lab.append_finding(p, "Order A100 delivered late")
        lab.append_finding(p, "Customer prefers store credit")
        # simulate a context reset: nothing in memory, only the file
        self.assertEqual(lab.read_findings(p), ["Order A100 delivered late", "Customer prefers store credit"],
                         "The scratchpad file is the memory. Appending must keep earlier findings.")


class TestManifest(unittest.TestCase):
    def setUp(self):
        self.d = os.path.join(tempfile.mkdtemp(), "state")

    def tearDown(self):
        shutil.rmtree(os.path.dirname(self.d))

    def test_resume(self):
        lab.export_agent_state(self.d, "billing", {"step": 3})
        lab.export_agent_state(self.d, "shipping", {"step": 1})
        lab.write_manifest(self.d, ["billing", "shipping"])
        out = lab.resume_from_manifest(self.d)
        self.assertEqual(out["states"], {"billing": {"step": 3}, "shipping": {"step": 1}})
        self.assertEqual(out["missing"], [])

    def test_crashed_agent_is_reported(self):
        lab.export_agent_state(self.d, "billing", {"step": 3})
        lab.write_manifest(self.d, ["billing", "shipping", "refunds"])
        out = lab.resume_from_manifest(self.d)
        self.assertEqual(out["missing"], ["shipping", "refunds"],
                         "An agent with no state file crashed before exporting. Report it so only that "
                         "agent is re-run on resume.")
        self.assertEqual(list(out["states"]), ["billing"])


if __name__ == "__main__":
    unittest.main()
