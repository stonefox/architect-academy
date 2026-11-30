from .ledger import record


def refund(parcel_id: str, cents: int) -> dict:
    return record(parcel_id, -cents, "refund")
