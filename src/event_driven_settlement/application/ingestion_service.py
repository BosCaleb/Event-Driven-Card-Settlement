"""Application service for processing S3 settlement files."""

from __future__ import annotations

import logging

from event_driven_settlement.domain.interfaces import ObjectStorageGateway, SettlementRepository
from event_driven_settlement.domain.models import IngestionSummary
from event_driven_settlement.infrastructure.parsers import SettlementCsvParser

logger = logging.getLogger(__name__)


class SettlementIngestionService:
    """Coordinates object reads, parsing, validation, and PostgreSQL persistence."""

    def __init__(
        self,
        storage_gateway: ObjectStorageGateway,
        repository: SettlementRepository,
        parser: SettlementCsvParser,
    ) -> None:
        self._storage_gateway = storage_gateway
        self._repository = repository
        self._parser = parser

    def process_object(self, bucket: str, key: str, etag: str | None = None) -> IngestionSummary:
        """Read one settlement file from S3 and persist accepted and rejected records."""
        logger.info("processing_object", extra={"bucket": bucket, "key": key, "etag": etag})
        run_id = self._repository.create_run(bucket, key, etag)
        error_message: str | None = None

        try:
            payload = self._storage_gateway.read_text(bucket, key)
            accepted, rejected = self._parser.parse(payload)
            summary = IngestionSummary(
                status="completed_with_rejections" if rejected else "completed",
                records_received=len(accepted) + len(rejected),
                records_loaded=len(accepted),
                records_rejected=len(rejected),
            )
            self._repository.persist_results(run_id, accepted, rejected)
            logger.info(
                "object_processed",
                extra={
                    "run_id": run_id,
                    "bucket": bucket,
                    "key": key,
                    "records_received": summary.records_received,
                    "records_loaded": summary.records_loaded,
                    "records_rejected": summary.records_rejected,
                },
            )
        except Exception as exc:  # pragma: no cover - terminal error path
            error_message = str(exc)
            logger.exception("object_processing_failed", extra={"run_id": run_id, "bucket": bucket, "key": key})
            summary = IngestionSummary(
                status="failed",
                records_received=0,
                records_loaded=0,
                records_rejected=0,
            )
        finally:
            self._repository.complete_run(run_id, summary, error_message=error_message)

        return summary

