"""Tests for Lab 05 - Night Shift. Run: python3 -m unittest -v test_lab"""
import importlib
import os
import unittest

lab = importlib.import_module("solution" if os.environ.get("CAA_USE_SOLUTION") == "1" else "student")

DOCS = [
    {"id": "A1", "text": "Parcel manifest for Auckland depot."},
    {"id": "B2", "text": "x" * 250},  # a very long manifest
    {"id": "C3", "text": "Parcel manifest for Dunedin depot."},
    {"id": "D4", "text": "Parcel manifest for Napier depot."},
]


def ok(cid, text):
    return {"custom_id": cid, "result": {"type": "succeeded",
            "message": {"content": [{"type": "text", "text": text}]}}}


def err(cid, msg):
    return {"custom_id": cid, "result": {"type": "errored",
            "error": {"type": "error", "error": {"type": "invalid_request_error", "message": msg}}}}


def expired(cid):
    return {"custom_id": cid, "result": {"type": "expired"}}


class TestBuildRequests(unittest.TestCase):
    def test_shape(self):
        reqs = lab.build_batch_requests(DOCS[:1])
        self.assertEqual(len(reqs), 1)
        r = reqs[0]
        self.assertEqual(r["custom_id"], "doc-A1")
        self.assertEqual(r["params"]["messages"], [{"role": "user", "content": DOCS[0]["text"]}])
        self.assertIn("model", r["params"])
        self.assertIn("max_tokens", r["params"])

    def test_unique_ids(self):
        reqs = lab.build_batch_requests(DOCS)
        ids = [r["custom_id"] for r in reqs]
        self.assertEqual(len(ids), len(set(ids)), "custom_ids must be unique so results can be matched.")

    def test_duplicate_ids_rejected(self):
        with self.assertRaises(ValueError, msg=(
                "Two requests with the same custom_id make results ambiguous. "
                "custom_id is the ONLY link between a request and its result, so reject duplicates.")):
            lab.build_batch_requests([DOCS[0], DOCS[0]])


class TestSla(unittest.TestCase):
    def test_guide_example(self):
        self.assertEqual(lab.submission_interval_hours(30, 24), 6,
                         "Worst case = wait for next submission + 24h processing. 30 - 24 = 6.")

    def test_safety_margin(self):
        self.assertEqual(lab.submission_interval_hours(30, 24, safety_margin_hours=2), 4,
                         "With a 2h safety margin the guide's '4-hour windows' example appears.")

    def test_impossible_sla(self):
        with self.assertRaises(ValueError, msg=(
                "If SLA <= max processing time, no submission schedule can guarantee it. "
                "Batches have a 24h ceiling and no latency guarantee.")):
            lab.submission_interval_hours(24, 24)


class TestSuitability(unittest.TestCase):
    def test_pre_merge_check_is_not_batch(self):
        w = {"name": "pre-merge check", "blocking": True, "needs_multi_turn_tools": False}
        self.assertFalse(lab.is_batch_suitable(w),
                         "A blocking workflow (a developer is waiting) cannot tolerate a no-SLA batch.")

    def test_nightly_report_is_batch(self):
        w = {"name": "nightly report", "blocking": False, "needs_multi_turn_tools": False}
        self.assertTrue(lab.is_batch_suitable(w),
                        "Overnight, latency-tolerant work is the sweet spot (50% cheaper).")

    def test_multi_turn_tools_is_not_batch(self):
        w = {"name": "agentic triage", "blocking": False, "needs_multi_turn_tools": True}
        self.assertFalse(lab.is_batch_suitable(w),
                         "A batch request cannot run a tool mid-request and send the result back to the model.")


class TestProcessResults(unittest.TestCase):
    def test_out_of_order_matching(self):
        # results deliberately shuffled relative to the request order
        results = [ok("doc-C3", "third"), ok("doc-A1", "first"), ok("doc-D4", "fourth")]
        out = lab.process_results(results, ["doc-A1", "doc-C3", "doc-D4"])
        self.assertEqual(out["succeeded"]["doc-A1"], "first",
                         "Match by custom_id, not by list position: results come back in any order.")
        self.assertEqual(out["succeeded"]["doc-C3"], "third")
        self.assertEqual(out["succeeded"]["doc-D4"], "fourth")
        self.assertEqual(out["failed"], {})

    def test_failure_kinds(self):
        results = [err("doc-B2", "prompt is too long"), expired("doc-C3"), ok("doc-A1", "fine")]
        out = lab.process_results(results, ["doc-A1", "doc-B2", "doc-C3", "doc-D4"])
        self.assertEqual(out["failed"]["doc-B2"]["type"], "errored")
        self.assertIn("too long", out["failed"]["doc-B2"]["message"])
        self.assertEqual(out["failed"]["doc-C3"]["type"], "expired")
        self.assertEqual(out["failed"]["doc-D4"]["type"], "missing",
                         "A requested id with no result at all must be reported, never silently dropped.")
        self.assertEqual(list(out["succeeded"]), ["doc-A1"])


class TestResubmission(unittest.TestCase):
    def setUp(self):
        self.failed = {
            "doc-B2": {"type": "errored", "message": "prompt is too long"},
            "doc-C3": {"type": "expired", "message": "expired before processing"},
        }

    def test_only_failures(self):
        reqs = lab.build_resubmission(DOCS, self.failed, chunk_chars=100)
        ids = [r["custom_id"] for r in reqs]
        self.assertNotIn("doc-A1", ids, "Succeeded documents must not be resubmitted: you would pay twice.")
        self.assertNotIn("doc-D4", ids)

    def test_expired_resent_unchanged(self):
        reqs = lab.build_resubmission(DOCS, self.failed, chunk_chars=100)
        by_id = {r["custom_id"]: r for r in reqs}
        self.assertIn("doc-C3", by_id, "Expired requests are retried with their ORIGINAL custom_id.")
        self.assertEqual(by_id["doc-C3"]["params"]["messages"][0]["content"], DOCS[2]["text"])

    def test_too_long_is_chunked_with_derived_ids(self):
        reqs = lab.build_resubmission(DOCS, self.failed, chunk_chars=100)
        ids = [r["custom_id"] for r in reqs]
        self.assertEqual([i for i in ids if i.startswith("doc-B2")],
                         ["doc-B2-part1", "doc-B2-part2", "doc-B2-part3"],
                         "A 250 char document in 100 char chunks gives 3 parts, numbered from 1. "
                         "Resending it whole would fail with the same 'too long' error.")
        self.assertNotIn("doc-B2", ids)
        parts = "".join(r["params"]["messages"][0]["content"] for r in reqs if r["custom_id"].startswith("doc-B2"))
        self.assertEqual(parts, DOCS[1]["text"], "Chunks must cover the whole document with nothing lost.")

    def test_chunk_text(self):
        self.assertEqual(lab.chunk_text("abcdefg", 3), ["abc", "def", "g"])

    def test_unique_ids_in_resubmission(self):
        reqs = lab.build_resubmission(DOCS, self.failed, chunk_chars=100)
        ids = [r["custom_id"] for r in reqs]
        self.assertEqual(len(ids), len(set(ids)))


if __name__ == "__main__":
    unittest.main()
