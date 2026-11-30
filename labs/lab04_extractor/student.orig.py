"""Lab 4 - Extractor (guide tasks F4.3, F4.4)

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

                # TODO 1a: invoice_date. A string OR null (invoices do not always have a date,
                #          and a required field pushes the model to invent one).
                #          HINT: "type": ["string", "null"]
                # "invoice_date": ???,

                # TODO 1b: currency is an enum: "NZD", "AUD", "USD", "other".
                #          Add currency_detail: string or null, for when currency is "other".
                # "currency": ???,
                # "currency_detail": ???,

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

                # TODO 1c: category is an enum made from the CATEGORIES list above
                #          (it already includes "other" and "unclear" for odd cases).
                # "category": ???,
            },
            # TODO 1d: which fields are REQUIRED? vendor, currency, line_items,
            #          calculated_total, conflict_detected, category.
            #          Leave out the ones that can legitimately be missing (invoice_date,
            #          stated_total, currency_detail).
            "required": [],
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
    # Write one small "if" per check above, appending a dict to errors.
    raise NotImplementedError("TODO 2: write validate_semantics")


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
    raise NotImplementedError("TODO 3: write should_retry")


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
    raise NotImplementedError("TODO 4: write build_retry_message")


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
    # Step a: messages = [{"role": "user", "content": build_first_message(document)}]; attempts = 0
    # Step b: loop:
    #           attempts += 1
    #           response = client.create(model=MODEL, max_tokens=MAX_TOKENS, tools=[tool],
    #                        tool_choice={"type": "tool", "name": tool["name"]}, messages=messages)
    #           extraction = get_extraction(response)
    #           errors = collect_errors(extraction, tool)
    # Step c: no errors -> return status "ok".
    # Step d: fixable = [e for e in errors if should_retry(e, document)]
    #         If there is nothing fixable, or attempts > max_retries: return status "needs_review"
    #         (with the remaining errors). Do NOT call the model again.
    # Step e: otherwise set  messages = [{"role": "user", "content":
    #             build_retry_message(document, extraction, fixable)}]  and loop.
    raise NotImplementedError("TODO 5: write extract_with_retry")
