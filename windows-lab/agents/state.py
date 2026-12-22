from typing import TypedDict


class InvestigationState(TypedDict, total=False):

    transaction_id: str
    cutoff_seconds: int

    transaction: dict
    payment_events: list

    already_credited: bool
    mismatch: bool
    settled_count: int

    telemetry: dict
    ml_prediction: dict

    decision: str
    reason: str
    requires_approval: bool

    investigation_trace: list[str]