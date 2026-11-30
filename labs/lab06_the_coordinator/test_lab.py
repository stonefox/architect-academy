"""Tests for Lab 06 - The Coordinator. Run: python3 -m unittest -v test_lab"""
import importlib
import json
import os
import unittest

import research_runtime as rt

lab = importlib.import_module("solution" if os.environ.get("CAA_USE_SOLUTION") == "1" else "student")


def finding(claim, url, date, metric=None, value=None):
    f = {"claim": claim, "evidence": "evidence for " + claim, "source_url": url,
         "published_date": date, "topic": "x"}
    if metric:
        f["metric"] = metric
        f["value"] = value
    return f


class TestPrompt(unittest.TestCase):
    def test_all_fields_present(self):
        prior = [rt.FREIGHT, rt.TRUCK]
        p = lab.build_subagent_prompt("Synthesis agent", "How did freight costs move?", prior)
        self.assertIn("How did freight costs move?", p)
        for f in prior:
            for key in ("claim", "evidence", "source_url", "published_date"):
                self.assertIn(f[key], p,
                              "Subagents inherit NOTHING. The prompt must carry the complete finding, "
                              "including '%s', or the synthesis cannot cite it." % key)


class TestParallelDispatch(unittest.TestCase):
    def test_one_turn_many_task_calls(self):
        msg = lab.coordinator_turn(["rail", "trucking", "air"], "Compare freight options")
        blocks = [b for b in msg["content"] if b["type"] == "tool_use"]
        self.assertEqual(len(blocks), 3,
                         "Parallel subagents = several Task tool_use blocks in ONE coordinator response.")
        self.assertTrue(all(b["name"] == "Task" for b in blocks))
        self.assertEqual(len(set(b["id"] for b in blocks)), 3, "tool_use ids must be unique.")
        self.assertEqual([b["input"]["subagent_type"] for b in blocks], ["rail", "trucking", "air"])
        for b in blocks:
            self.assertIn("Compare freight options", b["input"]["prompt"])

    def test_run_tasks_one_result_message(self):
        msg = lab.coordinator_turn(["rail", "air"], "q")
        runner = rt.FakeRunner()
        reply = lab.run_tasks(msg, runner)
        self.assertEqual(reply["role"], "user")
        self.assertEqual(len(reply["content"]), 2, "All tool results go back together in one user message.")
        ids = [b["id"] for b in msg["content"]]
        self.assertEqual([r["tool_use_id"] for r in reply["content"]], ids)
        self.assertFalse(reply["content"][0]["is_error"])
        self.assertTrue(reply["content"][1]["is_error"], "The air subagent returned an error; flag it.")
        self.assertEqual(len(runner.prompts), 2)


class TestMerge(unittest.TestCase):
    def test_same_claim_keeps_both_sources(self):
        a = finding("Rail is cheaper", "https://a.test", "2025-01-01")
        b = finding("rail is cheaper ", "https://b.test", "2025-02-01")
        out = lab.merge_findings([a, b])
        self.assertEqual(len(out), 1)
        urls = [s["source_url"] for s in out[0]["sources"]]
        self.assertEqual(sorted(urls), ["https://a.test", "https://b.test"],
                         "Merging must keep every claim-to-source mapping. Dropping a source loses attribution.")

    def test_exact_duplicate_not_repeated(self):
        a = finding("Rail is cheaper", "https://a.test", "2025-01-01")
        out = lab.merge_findings([a, dict(a)])
        self.assertEqual(len(out[0]["sources"]), 1)

    def test_distinct_claims_stay_separate_with_fields(self):
        out = lab.merge_findings([rt.FREIGHT, rt.TRUCK])
        self.assertEqual(len(out), 2)
        s = out[0]["sources"][0]
        self.assertEqual(s["source_url"], rt.FREIGHT["source_url"])
        self.assertEqual(s["published_date"], rt.FREIGHT["published_date"])
        self.assertEqual(s["evidence"], rt.FREIGHT["evidence"])


class TestConflicts(unittest.TestCase):
    def test_same_date_is_conflict_with_both_values(self):
        fs = [finding("c1", "https://a.test", "2025-05-01", "air_share_pct", 12),
              finding("c2", "https://b.test", "2025-05-01", "air_share_pct", 18)]
        out = lab.annotate_conflicts(fs)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["type"], "conflict")
        vals = {v["value"]: v["source_url"] for v in out[0]["values"]}
        self.assertEqual(vals, {12: "https://a.test", 18: "https://b.test"},
                         "Keep BOTH numbers with attribution. Do not choose one for the reader.")

    def test_different_dates_are_temporal(self):
        fs = [finding("c2", "https://b.test", "2025-09-01", "air_share_pct", 18),
              finding("c1", "https://a.test", "2024-05-01", "air_share_pct", 12)]
        out = lab.annotate_conflicts(fs)
        self.assertEqual(out[0]["type"], "temporal_difference",
                         "Different publication dates usually mean the number changed over time, "
                         "not that the sources contradict each other.")
        self.assertEqual([v["value"] for v in out[0]["values"]], [12, 18], "Oldest first.")

    def test_agreement_no_annotation(self):
        fs = [finding("c1", "https://a.test", "2025-05-01", "m", 5),
              finding("c2", "https://b.test", "2025-06-01", "m", 5),
              finding("plain claim", "https://c.test", "2025-06-01")]
        self.assertEqual(lab.annotate_conflicts(fs), [])


class TestCoverage(unittest.TestCase):
    def test_gap_carries_structured_error(self):
        res = {"rail": rt.rail_agent(""), "air": rt.air_agent("")}
        gaps = lab.coverage_annotations(res)
        self.assertEqual(len(gaps), 1, "Only failed topics are gaps.")
        g = gaps[0]
        self.assertEqual(g["topic"], "air")
        self.assertEqual(g["status"], "gap")
        self.assertEqual(g["failure_type"], "timeout")
        self.assertEqual(g["attempted_query"], "air freight capacity NZ 2025")
        self.assertTrue(g["alternatives"])
        self.assertIn("air", g["note"])

    def test_no_failures_no_gaps(self):
        self.assertEqual(lab.coverage_annotations({"rail": rt.rail_agent("")}), [])


if __name__ == "__main__":
    unittest.main()
