"""Clean architecture interfaces."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from event_driven_settlement.domain.models import (
    IngestionSummary,
    RejectedSettlementRecord,
    SettlementTransaction,
)


class ObjectStorageGateway(Protocol):
    """Read raw file contents from object storage."""

    def read_text(self, bucket: str, key: str) -> str:
        """Return object content as text."""


class SettlementRepository(Protocol):
    """Persist audit, accepted, and rejected records."""

    def initialise_schema(self, schema_path: str) -> None:
        """Create database objects used by the pipeline."""

    def create_run(self, bucket: str, key: str, etag: str | None) -> UUID:
        """Insert a run audit row and return the run id."""

    def persist_results(
        self,
        run_id: UUID,
        accepted: list[SettlementTransaction],
        rejected: list[RejectedSettlementRecord],
    ) -> None:
        """Persist accepted and rejected records atomically."""

    def complete_run(
        self,
        run_id: UUID,
        summary: IngestionSummary,
        error_message: str | None = None,
    ) -> None:
        """Mark the run as completed or failed."""

