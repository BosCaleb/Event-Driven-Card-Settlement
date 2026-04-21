from __future__ import annotations

from pathlib import Path

from event_driven_settlement.infrastructure.parsers import SettlementCsvParser


def test_parser_splits_valid_and_invalid_records() -> None:
    payload = (
        Path(__file__).parent / "fixtures" / "settlement_file_valid_and_invalid.csv"
    ).read_text(encoding="utf-8")

    accepted, rejected = SettlementCsvParser().parse(payload)

    assert len(accepted) == 1
    assert len(rejected) == 1
    assert accepted[0].source_record_id == "SETTLE-1001"
    assert "net_amount" in rejected[0].rejection_reason

