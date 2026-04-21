"""AWS Lambda entrypoint."""

from __future__ import annotations

import logging
from typing import Any

from event_driven_settlement.application.ingestion_service import SettlementIngestionService
from event_driven_settlement.config import Settings
from event_driven_settlement.infrastructure.object_storage import S3ObjectStorageGateway
from event_driven_settlement.infrastructure.parsers import SettlementCsvParser
from event_driven_settlement.infrastructure.postgres import PostgresSettlementRepository
from event_driven_settlement.logging_utils import configure_logging

logger = logging.getLogger(__name__)


def handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Process S3 ObjectCreated events for settlement files."""
    settings = Settings.from_env()
    configure_logging(settings.log_level)

    repository = PostgresSettlementRepository(settings)
    service = SettlementIngestionService(
        storage_gateway=S3ObjectStorageGateway(settings),
        repository=repository,
        parser=SettlementCsvParser(),
    )

    results: list[dict[str, Any]] = []
    for record in event.get("Records", []):
        bucket = record["s3"]["bucket"]["name"]
        key = record["s3"]["object"]["key"]
        etag = record["s3"]["object"].get("eTag")
        summary = service.process_object(bucket=bucket, key=key, etag=etag)
        results.append(
            {
                "bucket": bucket,
                "key": key,
                "status": summary.status,
                "records_received": summary.records_received,
                "records_loaded": summary.records_loaded,
                "records_rejected": summary.records_rejected,
            }
        )

    logger.info("lambda_completed", extra={"record_count": len(results)})
    return {"results": results}

