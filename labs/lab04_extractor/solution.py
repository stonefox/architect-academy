"""Lab 4 - Extractor: reference solution (guide tasks F4.3, F4.4)

Tool use gives you JSON that always fits the schema. It does NOT promise the
numbers add up or that the model did not invent a value. You will:
  1. design the invoice schema,
  2. check meaning (semantics) after the schema check,
  3. retry with SPECIFIC error feedback, but only when a retry can help.

Check your work with:   python3 labs/run.py check 4
"""
import json
import re

from schema_check import validate_against_schema   # given: checks types, enums, required

MODEL = "claude-sonnet-4-5"
MAX_TOKENS = 1024
CATEGORIES = ["freight", "packaging", "fuel", "maintenance", "other", "unclear"]

# Given: how to tell whether a missing field could be found in the document at all.
FIELD_HINTS = {
    "vendor": r"(?im)^\s*(from|vendor|supplier|billed by)\s*:\s*\S+",
    "invoice_date": r"\d{4}-\d{2}-\d{2}|\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}|\d{1,2}/\d{1,2}/\d{2,4}",
    "stated_total": r"(?i)total\s*[:\-]?\s*\$?\d",
}


# ---------------------------------------------------------------------------
# TODO 1 - design the extraction tool
# ---------------------------------------------------------------------------
def build_invoice_tool():
    """Return the tool definition the model will fill in. Four blanks to fill."""
    return {
        "name": "extract_invoice",
        "description": "Record the details of one supplier invoice. Use null when the document does not say.",
        "input_schema": {
            "type": "object",
            "properties": {
                "vendor": {"type": "string"},

                "invoice_date": {"type": ["string", "null"]},
                "currency": {"type": "string", "enum": ["NZD", "AUD", "USD", "other"]},
                "currency_detail": {"type": ["string", "null"]},

                "line_items": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {"description": {"type": "string"}, "amount": {"type": "number"}},
                        "required": ["description", "amount"],
                    },
                },
                "stated_total": {"type": ["number", "null"]},
                "calculated_total": {"type": "number"},
                "conflict_detected": {"type": "boolean"},

                "category": {"type": "string", "enum": list(CATEGORIES)},
            },
            "required": ["vendor", "currency", "line_items", "calculated_total",
                         "conflict_detected", "category"],
        },
    }


# ---------------------------------------------------------------------------
# TODO 2 - check what the schema cannot
# ---------------------------------------------------------------------------
def line_item_sum(extraction):
    """Given: the sum of the line item amounts (None if line_items is malformed)."""
    try:
        return round(sum(item["amount"] for item in extraction["line_items"]), 2)
    except (KeyError, TypeError):
        return None


def validate_semantics(extraction):
    """Return a list of error dicts: {"field": ..., "kind": ..., "message": ...}. [] means fine.
    Never change the extraction. Report problems; do not quietly fix them.

    Checks (use "%.2f" to format money in messages):
      a) vendor is a string that is blank
            kind "missing", field "vendor", message "vendor is empty. Extract the vendor name from the document."
      b) currency == "other" and currency_detail is empty
            kind "format", field "currency_detail",
            message "currency is 'other' but currency_detail is empty. Name the currency in currency_detail."
      c) invoice_date is not None and does not look like YYYY-MM-DD   (re.match(r"^\\d{4}-\\d{2}-\\d{2}$", ...))
            kind "format", field "invoice_date",
            message "invoice_date '<value>' is not in YYYY-MM-DD format. Convert it."
      d) calculated_total does not match line_item_sum (allow a difference up to 0.01)
            kind "semantic", field "calculated_total",
            message "calculated_total (<x>) does not equal the sum of line_items (<y>). Recalculate."
      e) stated_total is not None, differs from line_item_sum by more than 0.01,
         AND conflict_detected is not True
            kind "semantic", field "conflict_detected",
            message "stated_total (<s>) differs from the line item sum (<y>) but conflict_detected is false. Set conflict_detected to true. Do not change stated_total to make them match."
      NOTE: if the totals differ and conflict_detected IS True, that is correct behaviour. No error.
    Use .get() so a missing field does not crash you.
    """
    errors = []
    vendor = extraction.get("vendor")
    if isinstance(vendor, str) and not vendor.strip():
        errors.append({"field": "vendor", "kind": "missing",
                       "message": "vendor is empty. Extract the vendor name from the document."})
    if extraction.get("currency") == "other" and not extraction.get("currency_detail"):
        errors.append({"field": "currency_detail", "kind": "format",
                       "message": "currency is 'other' but currency_detail is empty. Name the currency in currency_detail."})
    date = extraction.get("invoice_date")
    if date is not None and not re.match(r"^\d{4}-\d{2}-\d{2}$", str(date)):
        errors.append({"field": "invoice_date", "kind": "format",
                       "message": "invoice_date '%s' is not in YYYY-MM-DD format. Convert it." % date})
    total = line_item_sum(extraction)
    calculated = extraction.get("calculated_total")
    stated = extraction.get("stated_total")
    if total is not None and isinstance(calculated, (int, float)) and abs(calculated - total) > 0.01:
        errors.append({"field": "calculated_total", "kind": "semantic",
                       "message": "calculated_total (%.2f) does not equal the sum of line_items (%.2f). Recalculate." % (calculated, total)})
    if (total is not None and isinstance(stated, (int, float)) and abs(stated - total) > 0.01
            and extraction.get("conflict_detected") is not True):
        errors.append({"field": "conflict_detected", "kind": "semantic",
                       "message": "stated_total (%.2f) differs from the line item sum (%.2f) but conflict_detected is false. Set conflict_detected to true. Do not change stated_total to make them match." % (stated, total)})
    return errors


# ---------------------------------------------------------------------------
# TODO 3 - will a retry help?
# ---------------------------------------------------------------------------
def should_retry(error, document):
    """True if asking the model again could fix this error. False if it is futile.

      kind "format" or "semantic" -> True   (the model can fix format and arithmetic)
      kind "missing":
          look up FIELD_HINTS.get(error["field"]).
          No hint known                      -> True
          hint known: True ONLY if re.search(hint, document) finds something,
          because if the document never mentions it, asking again just invites a made-up answer.
    """
    if error["kind"] != "missing":
        return True
    hint = FIELD_HINTS.get(error["field"])
    if hint is None:
        return True
    return re.search(hint, document) is not None


# ---------------------------------------------------------------------------
# TODO 4 - the retry message
# ---------------------------------------------------------------------------
def build_retry_message(document, extraction, errors):
    """Return ONE string for the follow-up request. It must contain:
      * the ORIGINAL document text
      * the FAILED extraction (json.dumps(extraction, indent=2))
      * every error's "message", one per line starting with "- "
      * a closing line: use null instead of guessing when the document does not say
    A vague "try again" teaches the model nothing; the specific errors do.
    """
    lines = [
        "Your previous extraction had problems. Call extract_invoice again and fix them.",
        "",
        "ORIGINAL DOCUMENT:",
        document,
        "",
        "YOUR PREVIOUS EXTRACTION:",
        json.dumps(extraction, indent=2),
        "",
        "PROBLEMS TO FIX:",
    ]
    lines.extend("- " + e["message"] for e in errors)
    lines.append("")
    lines.append("If the document does not say, use null instead of guessing.")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Given helpers
# ---------------------------------------------------------------------------
def build_first_message(document):
    return "Extract this invoice using the extract_invoice tool.\n\n" + document


def get_extraction(response):
    for block in response["content"]:
        if block["type"] == "tool_use":
            return block["input"]
    raise ValueError("The model did not call the extraction tool")


def collect_errors(extraction, tool):
    return validate_against_schema(extraction, tool["input_schema"]) + validate_semantics(extraction)


# ---------------------------------------------------------------------------
# TODO 5 - the retry loop
# ---------------------------------------------------------------------------
def extract_with_retry(client, document, tool, max_retries=2):
    """Extract, validate, and retry with feedback when a retry can help.

    Return a dict: {"status": "ok" | "needs_review", "extraction": <dict>,
                    "errors": <remaining error dicts>, "attempts": <number of model calls>}
    """
    messages = [{"role": "user", "content": build_first_message(document)}]
    attempts = 0
    while True:
        attempts += 1
        response = client.create(
            model=MODEL, max_tokens=MAX_TOKENS, tools=[tool],
            tool_choice={"type": "tool", "name": tool["name"]}, messages=messages,
        )
        extraction = get_extraction(response)
        errors = collect_errors(extraction, tool)
        if not errors:
            return {"status": "ok", "extraction": extraction, "errors": [], "attempts": attempts}
        fixable = [e for e in errors if should_retry(e, document)]
        if not fixable or attempts > max_retries:
            return {"status": "needs_review", "extraction": extraction, "errors": errors, "attempts": attempts}
        messages = [{"role": "user", "content": build_retry_message(document, extraction, fixable)}]
