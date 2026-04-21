from __future__ import annotations

from uuid import uuid4

from event_driven_settlement.application.ingestion_service import SettlementIngestionService
from event_driven_settlement.domain.models import IngestionSummary
from event_driven_settlement.infrastructure.parsers import SettlementCsvParser


class StubStorageGateway:
    def __init__(self, payload: str) -> None:
        self.payload = payload

    def read_text(self, bucket: str, key: str) -> str:
        return self.payload


class InMemoryRepository:
    def __init__(self) -> None:
        self.accepted = []
        self.rejected = []
        self.summary = None

    def initialise_schema(self, schema_path: str) -> None:
        return None

    def create_run(self, bucket: str, key: str, etag: str | None):
        return uuid4()

    def persist_results(self, run_id, accepted, rejected) -> None:
        self.accepted = accepted
        self.rejected = rejected

    def complete_run(self, run_id, summary: IngestionSummary, error_message: str | None = None) -> None:
        self.summary = summary


def test_service_marks_completed_with_rejections() -> None:
    payload = "\n".join(
        [
            "source_record_id,merchant_id,transaction_timestamp,transaction_type,gross_amount,fee_amount,net_amount,currency,card_scheme,settlement_status,account_number_masked,processor_reference",
            "SETTLE-1,MER-001,2026-04-21T08:58:00Z,card_payment,100.00,1.00,99.00,ZAR,VISA,settled,****9910,PROC-1",
            "SETTLE-2,MER-002,2026-04-21T09:00:00Z,card_payment,100.00,1.00,98.00,ZAR,VISA,settled,****9910,PROC-2",
        ]
    )
    repository = InMemoryRepository()
    service = SettlementIngestionService(
        storage_gateway=StubStorageGateway(payload),
        repository=repository,
        parser=SettlementCsvParser(),
    )

    summary = service.process_object("bucket", "key.csv", "etag")

    assert summary.status == "completed_with_rejections"
    assert summary.records_loaded == 1
    assert summary.records_rejected == 1
    assert repository.summary is not None

