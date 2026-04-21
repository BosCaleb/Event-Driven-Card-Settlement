from __future__ import annotations

from unittest.mock import patch

from event_driven_settlement.domain.models import IngestionSummary
from event_driven_settlement.lambda_handler import handler


def test_lambda_handler_returns_per_record_summaries() -> None:
    event = {
        "Records": [
            {
                "s3": {
                    "bucket": {"name": "fintech-processor-landing"},
                    "object": {"key": "settlements/sample.csv", "eTag": "abc123"},
                }
            }
        ]
    }

    with patch("event_driven_settlement.lambda_handler.Settings.from_env") as mock_settings, patch(
        "event_driven_settlement.lambda_handler.PostgresSettlementRepository"
    ) as mock_repository_cls, patch(
        "event_driven_settlement.lambda_handler.S3ObjectStorageGateway"
    ) as mock_storage_cls, patch(
        "event_driven_settlement.lambda_handler.SettlementIngestionService"
    ) as mock_service_cls:
        mock_settings.return_value = type("SettingsStub", (), {"log_level": "INFO"})()
        mock_repository = mock_repository_cls.return_value
        mock_storage = mock_storage_cls.return_value
        mock_service = mock_service_cls.return_value
        mock_service.process_object.return_value = IngestionSummary(
            status="completed",
            records_received=3,
            records_loaded=3,
            records_rejected=0,
        )

        result = handler(event, context=None)

    assert result["results"][0]["status"] == "completed"
    assert result["results"][0]["records_loaded"] == 3
    mock_service.process_object.assert_called_once_with(
        bucket="fintech-processor-landing",
        key="settlements/sample.csv",
        etag="abc123",
    )

