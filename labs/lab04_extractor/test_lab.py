import copy
import importlib.util
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from fake_claude import (  # noqa: E402
    FakeClaude, reset_ids, tool_response, tool_use_block,
)
from schema_check import validate_against_schema  # noqa: E402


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

# A hand-written reference tool, so the loop tests do not depend on TODO 1.
REFERENCE_TOOL = {
    "name": "extract_invoice",
    "description": "Record one invoice.",
    "input_schema": {
        "type": "object",
        "properties": {
            "vendor": {"type": "string"},
            "invoice_date": {"type": ["string", "null"]},
            "currency": {"type": "string", "enum": ["NZD", "AUD", "USD", "other"]},
            "currency_detail": {"type": ["string", "null"]},
            "line_items": {"type": "array", "items": {
                "type": "object",
                "properties": {"description": {"type": "string"}, "amount": {"type": "number"}},
                "required": ["description", "amount"]}},
            "stated_total": {"type": ["number", "null"]},
            "calculated_total": {"type": "number"},
            "conflict_detected": {"type": "boolean"},
            "category": {"type": "string", "enum": ["freight", "packaging", "fuel", "maintenance", "other", "unclear"]},
        },
        "required": ["vendor", "currency", "line_items", "calculated_total", "conflict_detected", "category"],
    },
}

GOOD = {
    "vendor": "Kiwi Hardware Ltd", "invoice_date": "2025-03-04", "currency": "NZD",
    "currency_detail": None,
    "line_items": [{"description": "Pallet wrap", "amount": 60.0}, {"description": "Strapping", "amount": 40.0}],
    "stated_total": 100.0, "calculated_total": 100.0, "conflict_detected": False,
    "category": "packaging",
}

DOC = "INVOICE\nFrom: Kiwi Hardware Ltd\nDate: 4 March 2025\nCurrency: NZD\nPallet wrap 60.00\nStrapping 40.00\nTotal: 100.00\n"
DOC_MISMATCH = DOC.replace("Total: 100.00", "Total: 110.00")
DOC_NO_VENDOR = "INVOICE #4471\nRemit to: see Master Services Agreement MSA-2024-17 (not attached)\nDate: 2025-03-04\nFreight 100.00\nTotal: 100.00\n"
DOC_NO_DATE = "INVOICE\nFrom: Kiwi Hardware Ltd\nPallet wrap 60.00\nStrapping 40.00\nTotal: 100.00\n"


def variant(**changes):
    out = copy.deepcopy(GOOD)
    out.update(changes)
    return out


def respond(extraction):
    return tool_response(tool_use_block("extract_invoice", copy.deepcopy(extraction)))


def first_user_text(call):
    return call["messages"][-1]["content"]


class LabCase(unittest.TestCase):
    longMessage = False

    def setUp(self):
        reset_ids()


class TestSchema(LabCase):
    def setUp(self):
        super().setUp()
        self.tool = mod.build_invoice_tool()
        self.schema = self.tool["input_schema"]
        self.props = self.schema.get("properties", {})

    def test_01_tool_basics(self):
        """Tool has a name, description and object schema"""
        self.assertEqual(self.tool.get("name"), "extract_invoice", "The tool should be called extract_invoice.")
        self.assertEqual(self.schema.get("type"), "object", "input_schema.type should be 'object'.")

    def test_02_vendor_required_but_date_is_not(self):
        """Required vs optional"""
        req = self.schema.get("required", [])
        self.assertIn("vendor", req, "vendor must be required.")
        self.assertNotIn("invoice_date", req, "invoice_date must NOT be required. If the document has no date, a required field pushes the model to invent one.")
        self.assertNotIn("stated_total", req, "stated_total can legitimately be missing; do not require it.")

    def test_03_date_is_nullable(self):
        """invoice_date allows null"""
        errors = validate_against_schema(variant(invoice_date=None), self.schema)
        self.assertEqual(errors, [], "invoice_date should accept null (type ['string', 'null']). Errors: %s" % errors)

    def test_04_currency_enum_with_other_and_detail(self):
        """currency enum has 'other' and there is a currency_detail field"""
        enum = self.props.get("currency", {}).get("enum", [])
        self.assertIn("other", enum, "currency needs an 'other' value for currencies you did not list.")
        self.assertTrue({"NZD", "AUD", "USD"} <= set(enum), "currency enum should include NZD, AUD and USD.")
        self.assertIn("currency_detail", self.props, "Add currency_detail so 'other' can say which currency.")
        errors = validate_against_schema(variant(currency="other", currency_detail="FJD"), self.schema)
        self.assertEqual(errors, [], "currency 'other' with detail 'FJD' should validate. Errors: %s" % errors)
        bad = validate_against_schema(variant(currency="EUR"), self.schema)
        self.assertTrue(bad, "'EUR' is not in the enum, so the schema should reject it (use 'other' + currency_detail).")

    def test_05_category_has_unclear(self):
        """category enum has 'unclear' and 'other'"""
        enum = self.props.get("category", {}).get("enum", [])
        self.assertIn("unclear", enum, "Add 'unclear' so the model has an honest answer for ambiguous invoices instead of guessing.")
        self.assertIn("other", enum, "Include 'other' as well.")

    def test_06_good_extraction_validates(self):
        """A good extraction passes your schema"""
        errors = validate_against_schema(GOOD, self.schema)
        self.assertEqual(errors, [], "GOOD extraction should pass. Errors: %s" % errors)

    def test_07_required_list_is_complete(self):
        """Required list"""
        req = set(self.schema.get("required", []))
        want = {"vendor", "currency", "line_items", "calculated_total", "conflict_detected", "category"}
        self.assertEqual(req, want, "required should be exactly %s. You have %s." % (sorted(want), sorted(req)))


class TestSemantics(LabCase):
    def msgs(self, extraction):
        return [e["message"] for e in mod.validate_semantics(extraction)]

    def test_08_clean_extraction_has_no_errors(self):
        """Nothing to report on a good extraction"""
        self.assertEqual(mod.validate_semantics(GOOD), [], "GOOD should produce no semantic errors.")

    def test_09_unflagged_conflict_is_reported(self):
        """Line items sum 100 but stated 110 and conflict_detected is False"""
        ex = variant(stated_total=110.0)
        errors = mod.validate_semantics(ex)
        self.assertEqual(len(errors), 1, "Expected exactly one error (the unflagged conflict). Got: %s" % errors)
        e = errors[0]
        self.assertEqual((e["field"], e["kind"]), ("conflict_detected", "semantic"), "Field should be 'conflict_detected', kind 'semantic'. Got %s" % e)
        for needle in ("110.00", "100.00", "conflict_detected"):
            self.assertIn(needle, e["message"], "The message should be specific. It should mention %r. Got: %s" % (needle, e["message"]))

    def test_10_flagged_conflict_is_fine(self):
        """Honest flag: totals differ AND conflict_detected is True"""
        ex = variant(stated_total=110.0, conflict_detected=True)
        self.assertEqual(mod.validate_semantics(ex), [], "When the source document is inconsistent, conflict_detected True is the CORRECT answer. No error, and no retry.")

    def test_11_does_not_fix_silently(self):
        """Never edit the extraction"""
        ex = variant(stated_total=110.0)
        before = copy.deepcopy(ex)
        mod.validate_semantics(ex)
        self.assertEqual(ex, before, "validate_semantics changed the extraction. Report problems; never quietly 'fix' the data (that hides a real discrepancy).")

    def test_12_calculated_total_wrong(self):
        """The model's own arithmetic is wrong"""
        msgs = self.msgs(variant(calculated_total=90.0, stated_total=None))
        self.assertTrue(any("calculated_total" in m and "90.00" in m and "100.00" in m for m in msgs), "Report calculated_total (90.00) vs line item sum (100.00). Got: %s" % msgs)

    def test_13_null_stated_total_is_fine(self):
        """No stated total on the invoice: nothing to compare"""
        self.assertEqual(mod.validate_semantics(variant(stated_total=None)), [], "A null stated_total is legitimate; it should not cause an error.")

    def test_14_currency_other_without_detail(self):
        """currency other needs currency_detail"""
        msgs = self.msgs(variant(currency="other", currency_detail=None))
        self.assertTrue(any("currency_detail" in m for m in msgs), "currency 'other' with no currency_detail should be reported. Got: %s" % msgs)

    def test_15_bad_date_format(self):
        """Dates must be YYYY-MM-DD"""
        msgs = self.msgs(variant(invoice_date="4 March 2025"))
        self.assertTrue(any("invoice_date" in m and "YYYY-MM-DD" in m for m in msgs), "Report non-ISO dates and say the expected format. Got: %s" % msgs)

    def test_16_null_date_is_fine(self):
        """A null date is allowed (do not make the model invent one)"""
        self.assertEqual(mod.validate_semantics(variant(invoice_date=None)), [], "null invoice_date must not be an error.")

    def test_17_blank_vendor(self):
        """Blank vendor is a missing-value error"""
        errors = mod.validate_semantics(variant(vendor="  "))
        self.assertTrue(any(e["field"] == "vendor" and e["kind"] == "missing" for e in errors), "A blank vendor should give kind 'missing', field 'vendor'. Got: %s" % errors)


class TestShouldRetry(LabCase):
    def test_18_format_and_semantic_errors_are_worth_retrying(self):
        """Format and arithmetic mistakes can be fixed by the model"""
        for kind in ("format", "semantic"):
            self.assertTrue(mod.should_retry({"field": "invoice_date", "kind": kind, "message": "m"}, DOC), "A %s error is fixable. should_retry should be True." % kind)

    def test_19_missing_but_present_in_document(self):
        """Missing vendor, but the document names one: retry"""
        self.assertTrue(mod.should_retry({"field": "vendor", "kind": "missing", "message": "m"}, DOC), "The document has 'From: Kiwi Hardware Ltd', so the model can find it on a retry.")

    def test_20_missing_and_absent_from_document(self):
        """Missing vendor, and the document never names one: futile"""
        self.assertFalse(mod.should_retry({"field": "vendor", "kind": "missing", "message": "m"}, DOC_NO_VENDOR), "The vendor only exists in an external document (the MSA). Retrying cannot create information that is not there. Return False.")

    def test_21_unknown_field_defaults_to_retry(self):
        """No hint for the field: assume fixable"""
        self.assertTrue(mod.should_retry({"field": "conflict_detected", "kind": "missing", "message": "m"}, DOC), "Fields with no entry in FIELD_HINTS default to True.")


class TestRetryMessage(LabCase):
    def test_22_message_contains_document_extraction_and_errors(self):
        """Retry message: original document + failed extraction + specific errors"""
        ex = variant(stated_total=110.0)
        errors = [{"field": "conflict_detected", "kind": "semantic", "message": "stated_total (110.00) differs from the line item sum (100.00) but conflict_detected is false."},
                  {"field": "invoice_date", "kind": "format", "message": "invoice_date 'x' is not in YYYY-MM-DD format."}]
        text = mod.build_retry_message(DOC_MISMATCH, ex, errors)
        self.assertIsInstance(text, str, "build_retry_message should return a string.")
        self.assertIn("From: Kiwi Hardware Ltd", text, "Include the ORIGINAL document so the model can re-read the source.")
        self.assertIn('"stated_total": 110.0', text, "Include the failed extraction as JSON (json.dumps(extraction, indent=2)).")
        for e in errors:
            self.assertIn("- " + e["message"], text, "Every specific error should appear as a line starting with '- '. Missing: %s" % e["message"])


class TestLoop(LabCase):
    def run_loop(self, script, document=DOC, **kw):
        client = FakeClaude(script)
        result = mod.extract_with_retry(client, document, REFERENCE_TOOL, **kw)
        return result, client

    def test_23_clean_first_try(self):
        """One call, no retry, forced tool"""
        result, client = self.run_loop([respond(GOOD)])
        self.assertEqual((result["status"], result["attempts"], client.call_count), ("ok", 1, 1), "A valid first extraction needs no retry. Got %s" % {k: result[k] for k in ("status", "attempts")})
        call = client.calls[0]
        self.assertEqual(call.get("tool_choice"), {"type": "tool", "name": "extract_invoice"}, "Force the extraction tool: tool_choice={'type': 'tool', 'name': 'extract_invoice'}.")
        self.assertEqual([t["name"] for t in call.get("tools", [])], ["extract_invoice"], "Pass the tool in tools=[...].")
        self.assertIn("From: Kiwi Hardware Ltd", first_user_text(call), "The first message should contain the document.")

    def test_24_retry_contains_specific_errors(self):
        """Unflagged conflict: retry with the document, the failed extraction and the exact error"""
        bad = variant(stated_total=110.0, conflict_detected=False)
        fixed = variant(stated_total=110.0, conflict_detected=True)
        result, client = self.run_loop([respond(bad), respond(fixed)], document=DOC_MISMATCH)
        self.assertEqual(client.call_count, 2, "Expected one retry (2 calls). Got %d." % client.call_count)
        text = first_user_text(client.calls[1])
        self.assertIn("Total: 110.00", text, "The retry must include the ORIGINAL document.")
        self.assertIn('"stated_total": 110.0', text, "The retry must include the failed extraction.")
        self.assertIn("conflict_detected is false", text, "The retry must quote the SPECIFIC validation error, not just say 'please try again'.")
        self.assertEqual(result["status"], "ok", "After the fix the result is ok. Got %s" % result["status"])
        self.assertEqual(result["extraction"]["stated_total"], 110.0, "Flag the conflict; do not silently change stated_total to make things add up.")
        self.assertIs(result["extraction"]["conflict_detected"], True, "conflict_detected should be True in the final extraction.")

    def test_25_correctly_flagged_conflict_needs_no_retry(self):
        """The model flagged the inconsistent source: accept it"""
        result, client = self.run_loop([respond(variant(stated_total=110.0, conflict_detected=True))], document=DOC_MISMATCH)
        self.assertEqual((result["status"], client.call_count), ("ok", 1), "A correctly flagged conflict is a good result. No retry.")

    def test_26_currency_other_retry_names_the_field(self):
        """Specific feedback for currency_detail"""
        result, client = self.run_loop([respond(variant(currency="other", currency_detail=None)),
                                        respond(variant(currency="other", currency_detail="FJD"))])
        self.assertIn("currency_detail", first_user_text(client.calls[1]), "The retry should name the field that needs fixing (currency_detail).")
        self.assertEqual(result["status"], "ok", "Second attempt is valid, so status 'ok'.")

    def test_27_futile_retry_is_not_attempted(self):
        """Vendor only exists in an external document: do not ask again"""
        no_vendor = variant(vendor="")
        result, client = self.run_loop([respond(no_vendor), respond(variant(vendor="Made Up Ltd"))], document=DOC_NO_VENDOR)
        self.assertEqual(client.call_count, 1, "The vendor is not in this document (it lives in an external MSA). A retry would only invite a made-up vendor. Called the model %d times; expected 1." % client.call_count)
        self.assertEqual(result["status"], "needs_review", "Futile retries end as status 'needs_review' so a human can supply the missing info.")
        self.assertTrue(any(e["field"] == "vendor" for e in result["errors"]), "Return the remaining error for 'vendor'.")

    def test_28_missing_but_findable_is_retried(self):
        """Vendor blank but the document names one: retry works"""
        result, client = self.run_loop([respond(variant(vendor="")), respond(GOOD)])
        self.assertEqual((client.call_count, result["status"]), (2, "ok"), "The document says 'From: Kiwi Hardware Ltd', so a retry can succeed. Got %s calls." % client.call_count)

    def test_29_retry_limit(self):
        """Stop after max_retries even if the model keeps failing"""
        bad = variant(calculated_total=1.0)
        result, client = self.run_loop([respond(bad)] * 6, max_retries=2)
        self.assertEqual(client.call_count, 3, "max_retries=2 means 1 first try + 2 retries = 3 calls. Got %d." % client.call_count)
        self.assertEqual(result["status"], "needs_review", "Out of retries: status 'needs_review'.")
        self.assertTrue(result["errors"], "Return the remaining errors.")

    def test_30_null_date_is_not_a_problem(self):
        """Document has no date: null is the honest answer, no retry"""
        result, client = self.run_loop([respond(variant(invoice_date=None))], document=DOC_NO_DATE)
        self.assertEqual((result["status"], client.call_count), ("ok", 1), "A null invoice_date on a document with no date is correct. Do not retry or invent a date.")

    def test_31_mixed_errors_retry_only_what_is_fixable(self):
        """Fixable date error plus futile vendor error"""
        first = variant(vendor="", invoice_date="4 March 2025")
        second = variant(vendor="", invoice_date="2025-03-04")
        result, client = self.run_loop([respond(first), respond(second), respond(GOOD)], document=DOC_NO_VENDOR)
        self.assertEqual(client.call_count, 2, "Retry once for the fixable date error, then stop because only the futile vendor error remains. Called %d times." % client.call_count)
        text = first_user_text(client.calls[1])
        self.assertIn("invoice_date", text, "The retry should mention the date problem.")
        self.assertNotIn("vendor is empty", text, "Do not ask the model to fix the vendor: the information is not in the document.")
        self.assertEqual(result["status"], "needs_review", "Vendor is still unresolved, so 'needs_review'.")


if __name__ == "__main__":
    unittest.main()
