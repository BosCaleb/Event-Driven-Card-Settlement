"""CLI for local setup and event simulation."""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

from event_driven_settlement.config import Settings
from event_driven_settlement.infrastructure.postgres import PostgresSettlementRepository
from event_driven_settlement.lambda_handler import handler
from event_driven_settlement.logging_utils import configure_logging


def build_parser() -> argparse.ArgumentParser:
    """Build CLI argument parsing."""
    parser = argparse.ArgumentParser(description="Event-driven card settlement pipeline")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init-db", help="Apply the PostgreSQL schema")
    init_parser.add_argument("--schema", default="sql/001_init_schema.sql", help="Path to schema SQL")

    simulate_parser = subparsers.add_parser(
        "invoke-local",
        help="Simulate an S3 ObjectCreated Lambda invocation from a local event payload",
    )
    simulate_parser.add_argument("--event", default="events/s3_put_event.json", help="Path to JSON event")
    simulate_parser.add_argument(
        "--schema",
        default="sql/001_init_schema.sql",
        help="Optional schema path to initialize before invocation",
    )
    simulate_parser.add_argument(
        "--skip-init-db",
        action="store_true",
        help="Do not apply the schema before running the local invocation",
    )
    return parser


def main() -> None:
    """CLI entrypoint for local development."""
    args = build_parser().parse_args()
    settings = Settings.from_env()
    configure_logging(settings.log_level)
    logger = logging.getLogger(__name__)

    repository = PostgresSettlementRepository(settings)

    if args.command == "init-db":
        repository.initialise_schema(args.schema)
        logger.info("schema_initialized", extra={"schema_path": args.schema})
        return

    if not args.skip_init_db:
        repository.initialise_schema(args.schema)
        logger.info("schema_initialized", extra={"schema_path": args.schema})

    event_payload = json.loads(Path(args.event).read_text(encoding="utf-8"))
    result = handler(event_payload, context=None)
    logger.info("local_invocation_completed", extra={"result": result})
