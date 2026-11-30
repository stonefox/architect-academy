"""PROVIDED helpers for Lab 07 (do not edit)."""
import re


def make_order(order_id, total, order_date, status):
    """A fat 40-field order record, like a real order lookup returns."""
    rec = {
        "order_id": order_id,
        "total": total,
        "order_date": order_date,
        "status": status,
        "return_eligible_until": "2026-12-31",
    }
    for i in range(35):
        rec["internal_field_%02d" % i] = "noise-%d" % i
    return rec


def naive_summarise(turns):
    """A lazy summariser: keeps the gist, loses every number and date.

    This is what progressive summarisation does to amounts and dates.
    """
    text = " ".join(turns)
    text = re.sub(r"\d[\d.,\-/]*", "some number", text)
    return "Earlier the customer discussed: " + text
