"""PostgreSQL repository implementation."""

from __future__ import annotations

from pathlib import Path
from uuid import UUID, uuid4

from event_driven_settlement.config import Settings
from event_driven_settlement.domain.exceptions import PersistenceError
from event_driven_settlement.domain.models import (
    IngestionSummary,
    RejectedSettlementRecord,
    SettlementTransaction,
)


class PostgresSettlementRepository:
    """Persist accepted and rejected settlement records."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def initialise_schema(self, schema_path: str) -> None:
        """Apply the database schema to the configured PostgreSQL instance."""
        try:
            import psycopg

            sql = Path(schema_path).read_text(encoding="utf-8")
            with psycopg.connect(self._settings.database_dsn) as conn:
                with conn.cursor() as cur:
                    cur.execute(sql)
                conn.commit()
        except Exception as exc:
            raise PersistenceError(f"Failed to initialise schema: {exc}") from exc

    def create_run(self, bucket: str, key: str, etag: str | None) -> UUID:
        """Insert an audit row for the incoming S3 object event."""
        run_id = uuid4()
        try:
            import psycopg

            with psycopg.connect(self._settings.database_dsn) as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO ingestion_runs (
                            run_id,
                            bucket_name,
                            object_key,
                            object_etag,
                            status
                        )
                        VALUES (%s, %s, %s, %s, 'running')
                        """,
                        (run_id, bucket, key, etag),
                    )
                conn.commit()
        except Exception as exc:
            raise PersistenceError(f"Failed to create ingestion run: {exc}") from exc
        return run_id

    def persist_results(
        self,
        run_id: UUID,
        accepted: list[SettlementTransaction],
        rejected: list[RejectedSettlementRecord],
    ) -> None:
        """Persist accepted and rejected rows in a single transaction."""
        try:
            import psycopg
            from psycopg.types.json import Json

            with psycopg.connect(self._settings.database_dsn) as conn:
                with conn.transaction():
                    with conn.cursor() as cur:
                        for record in accepted:
                            cur.execute(
                                """
                                INSERT INTO settlement_transactions (
                                    settlement_id,
                                    source_record_id,
                                    processor_reference,
                                    merchant_id,
                                    transaction_timestamp,
                                    transaction_type,
                                    gross_amount,
                                    fee_amount,
                                    net_amount,
                                    currency,
                                    card_scheme,
                                    settlement_status,
                                    account_number_masked,
                                    raw_payload,
                                    idempotency_key,
                                    ingestion_run_id,
                                    updated_at
                                )
                                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
                                ON CONFLICT (source_record_id, processor_reference)
                                DO UPDATE SET
                                    merchant_id = EXCLUDED.merchant_id,
                                    transaction_timestamp = EXCLUDED.transaction_timestamp,
                                    transaction_type = EXCLUDED.transaction_type,
                                    gross_amount = EXCLUDED.gross_amount,
                                    fee_amount = EXCLUDED.fee_amount,
                                    net_amount = EXCLUDED.net_amount,
                                    currency = EXCLUDED.currency,
                                    card_scheme = EXCLUDED.card_scheme,
                                    settlement_status = EXCLUDED.settlement_status,
                                    account_number_masked = EXCLUDED.account_number_masked,
                                    raw_payload = EXCLUDED.raw_payload,
                                    idempotency_key = EXCLUDED.idempotency_key,
                                    ingestion_run_id = EXCLUDED.ingestion_run_id,
                                    updated_at = NOW()
                                """,
                                (
                                    record.settlement_id,
                                    record.source_record_id,
                                    record.processor_reference,
                                    record.merchant_id,
                                    record.transaction_timestamp,
                                    record.transaction_type,
                                    record.gross_amount,
                                    record.fee_amount,
                                    record.net_amount,
                                    record.currency,
                                    record.card_scheme,
                                    record.settlement_status,
                                    record.account_number_masked,
                                    Json(record.raw_payload),
                                    record.idempotency_key,
                                    run_id,
                                ),
                            )

                        for record in rejected:
                            cur.execute(
                                """
                                INSERT INTO rejected_settlement_records (
                                    rejection_id,
                                    ingestion_run_id,
                                    source_record_id,
                                    raw_payload,
                                    rejection_reason
                                )
                                VALUES (%s, %s, %s, %s, %s)
                                """,
                                (
                                    record.rejection_id,
                                    run_id,
                                    record.source_record_id,
                                    Json(record.raw_payload),
                                    record.rejection_reason,
                                ),
                            )
        except Exception as exc:
            raise PersistenceError(f"Failed to persist ingestion results: {exc}") from exc

    def complete_run(
        self,
        run_id: UUID,
        summary: IngestionSummary,
        error_message: str | None = None,
    ) -> None:
        """Finalize the audit row with counts and status."""
        try:
            import psycopg

            with psycopg.connect(self._settings.database_dsn) as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        UPDATE ingestion_runs
                        SET status = %s,
                            records_received = %s,
                            records_loaded = %s,
                            records_rejected = %s,
                            completed_at = NOW(),
                            error_message = %s
                        WHERE run_id = %s
                        """,
                        (
                            summary.status,
                            summary.records_received,
                            summary.records_loaded,
                            summary.records_rejected,
                            error_message,
                            run_id,
                        ),
                    )
                conn.commit()
        except Exception as exc:
            raise PersistenceError(f"Failed to complete ingestion run: {exc}") from exc

