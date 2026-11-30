"""Kiwi Parcel Co payments ledger. PROTECTED: append-only accounting records.

Changes here need a finance review. Do not edit casually.
"""

ENTRIES = []


def record(parcel_id: str, cents: int, kind: str) -> dict:
    entry = {"parcel_id": parcel_id, "cents": cents, "kind": kind}
    ENTRIES.append(entry)
    return entry
