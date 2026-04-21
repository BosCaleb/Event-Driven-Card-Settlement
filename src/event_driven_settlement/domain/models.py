"""Domain models."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4


@dataclass(slots=True, frozen=True)
class SettlementTransaction:
    """Accepted settlement record ready for persistence."""

    source_record_id: str
    processor_reference: str
    merchant_id: str
    transaction_timestamp: datetime
    transaction_type: str
    gross_amount: Decimal
    fee_amount: Decimal
    net_amount: Decimal
    currency: str
    card_scheme: str
    settlement_status: str
    account_number_masked: str
    raw_payload: dict[str, object]
    idempotency_key: str
    settlement_id: UUID = field(default_factory=uuid4)


@dataclass(slots=True, frozen=True)
class RejectedSettlementRecord:
    """Rejected raw record stored for operational review."""

    raw_payload: dict[str, object]
    rejection_reason: str
    source_record_id: str | None = None
    rejection_id: UUID = field(default_factory=uuid4)


@dataclass(slots=True, frozen=True)
class IngestionSummary:
    """Final counts for a file ingestion run."""

    status: str
    records_received: int
    records_loaded: int
    records_rejected: int

