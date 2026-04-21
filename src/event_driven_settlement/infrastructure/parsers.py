"""CSV parsing and row-level validation."""

from __future__ import annotations

import csv
import hashlib
import io
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation

from event_driven_settlement.domain.models import RejectedSettlementRecord, SettlementTransaction

ALLOWED_TRANSACTION_TYPES = {"card_payment", "refund", "chargeback", "fee"}
ALLOWED_SETTLEMENT_STATUSES = {"settled", "pending_adjustment", "reversed"}
ALLOWED_CARD_SCHEMES = {"VISA", "MASTERCARD", "AMEX"}
REQUIRED_COLUMNS = {
    "source_record_id",
    "merchant_id",
    "transaction_timestamp",
    "transaction_type",
    "gross_amount",
    "fee_amount",
    "net_amount",
    "currency",
    "card_scheme",
    "settlement_status",
    "account_number_masked",
    "processor_reference",
}


class SettlementCsvParser:
    """Parse processor settlement files into accepted and rejected records."""

    def parse(self, text: str) -> tuple[list[SettlementTransaction], list[RejectedSettlementRecord]]:
        """Return accepted and rejected records from CSV content."""
        reader = csv.DictReader(io.StringIO(text))
        if reader.fieldnames is None:
            raise ValueError("Settlement file does not contain a header row")

        missing_columns = sorted(REQUIRED_COLUMNS - set(reader.fieldnames))
        if missing_columns:
            raise ValueError(f"Settlement file is missing required columns: {', '.join(missing_columns)}")

        accepted: list[SettlementTransaction] = []
        rejected: list[RejectedSettlementRecord] = []
        for row in reader:
            try:
                accepted.append(self._build_transaction(row))
            except ValueError as exc:
                rejected.append(
                    RejectedSettlementRecord(
                        source_record_id=row.get("source_record_id") or None,
                        raw_payload=dict(row),
                        rejection_reason=str(exc),
                    )
                )
        return accepted, rejected

    def _build_transaction(self, row: dict[str, str]) -> SettlementTransaction:
        for column in REQUIRED_COLUMNS:
            value = row.get(column)
            if value is None or not value.strip():
                raise ValueError(f"Column {column} is required")

        transaction_type = row["transaction_type"].strip().lower()
        if transaction_type not in ALLOWED_TRANSACTION_TYPES:
            raise ValueError(f"Unsupported transaction_type: {transaction_type}")

        settlement_status = row["settlement_status"].strip().lower()
        if settlement_status not in ALLOWED_SETTLEMENT_STATUSES:
            raise ValueError(f"Unsupported settlement_status: {settlement_status}")

        card_scheme = row["card_scheme"].strip().upper()
        if card_scheme not in ALLOWED_CARD_SCHEMES:
            raise ValueError(f"Unsupported card_scheme: {card_scheme}")

        transaction_timestamp = self._parse_datetime(row["transaction_timestamp"])
        gross_amount = self._parse_amount(row["gross_amount"], "gross_amount")
        fee_amount = self._parse_amount(row["fee_amount"], "fee_amount")
        net_amount = self._parse_amount(row["net_amount"], "net_amount")
        currency = row["currency"].strip().upper()
        if len(currency) != 3:
            raise ValueError("currency must be a 3-letter ISO code")

        expected_net = (gross_amount - fee_amount).quantize(Decimal("0.01"))
        if net_amount != expected_net:
            raise ValueError(
                f"net_amount {net_amount} does not equal gross_amount - fee_amount ({expected_net})"
            )

        account_number_masked = row["account_number_masked"].strip()
        if not account_number_masked.startswith("****"):
            raise ValueError("account_number_masked must be masked")

        raw_payload = {
            "source_record_id": row["source_record_id"].strip(),
            "merchant_id": row["merchant_id"].strip(),
            "transaction_timestamp": transaction_timestamp.isoformat(),
            "transaction_type": transaction_type,
            "gross_amount": str(gross_amount),
            "fee_amount": str(fee_amount),
            "net_amount": str(net_amount),
            "currency": currency,
            "card_scheme": card_scheme,
            "settlement_status": settlement_status,
            "account_number_masked": account_number_masked,
            "processor_reference": row["processor_reference"].strip(),
        }

        idempotency_key = hashlib.sha256(
            "|".join(
                [
                    raw_payload["source_record_id"],
                    raw_payload["processor_reference"],
                    raw_payload["merchant_id"],
                    raw_payload["transaction_timestamp"],
                    raw_payload["net_amount"],
                ]
            ).encode("utf-8")
        ).hexdigest()

        return SettlementTransaction(
            source_record_id=raw_payload["source_record_id"],
            processor_reference=raw_payload["processor_reference"],
            merchant_id=raw_payload["merchant_id"],
            transaction_timestamp=transaction_timestamp,
            transaction_type=transaction_type,
            gross_amount=gross_amount,
            fee_amount=fee_amount,
            net_amount=net_amount,
            currency=currency,
            card_scheme=card_scheme,
            settlement_status=settlement_status,
            account_number_masked=account_number_masked,
            raw_payload=raw_payload,
            idempotency_key=idempotency_key,
        )

    @staticmethod
    def _parse_datetime(value: str) -> datetime:
        normalized = value.replace("Z", "+00:00")
        parsed = datetime.fromisoformat(normalized)
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)

    @staticmethod
    def _parse_amount(value: str, field_name: str) -> Decimal:
        try:
            return Decimal(value).quantize(Decimal("0.01"))
        except (InvalidOperation, ValueError) as exc:
            raise ValueError(f"{field_name} must be a valid decimal amount") from exc

