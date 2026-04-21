CREATE TABLE IF NOT EXISTS ingestion_runs (
    run_id UUID PRIMARY KEY,
    bucket_name TEXT NOT NULL,
    object_key TEXT NOT NULL,
    object_etag TEXT,
    status TEXT NOT NULL CHECK (status IN ('running', 'completed', 'completed_with_rejections', 'failed')),
    records_received INTEGER NOT NULL DEFAULT 0,
    records_loaded INTEGER NOT NULL DEFAULT 0,
    records_rejected INTEGER NOT NULL DEFAULT 0,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ,
    error_message TEXT
);

CREATE INDEX IF NOT EXISTS idx_ingestion_runs_object ON ingestion_runs (bucket_name, object_key);

CREATE TABLE IF NOT EXISTS settlement_transactions (
    settlement_id UUID PRIMARY KEY,
    source_record_id TEXT NOT NULL,
    processor_reference TEXT NOT NULL,
    merchant_id TEXT NOT NULL,
    transaction_timestamp TIMESTAMPTZ NOT NULL,
    transaction_type TEXT NOT NULL CHECK (transaction_type IN ('card_payment', 'refund', 'chargeback', 'fee')),
    gross_amount NUMERIC(18, 2) NOT NULL,
    fee_amount NUMERIC(18, 2) NOT NULL,
    net_amount NUMERIC(18, 2) NOT NULL,
    currency CHAR(3) NOT NULL,
    card_scheme TEXT NOT NULL,
    settlement_status TEXT NOT NULL,
    account_number_masked TEXT NOT NULL,
    raw_payload JSONB NOT NULL,
    idempotency_key CHAR(64) NOT NULL,
    ingestion_run_id UUID NOT NULL REFERENCES ingestion_runs(run_id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (source_record_id, processor_reference)
);

CREATE INDEX IF NOT EXISTS idx_settlement_transactions_timestamp
    ON settlement_transactions (transaction_timestamp DESC);

CREATE INDEX IF NOT EXISTS idx_settlement_transactions_merchant
    ON settlement_transactions (merchant_id);

CREATE INDEX IF NOT EXISTS idx_settlement_transactions_idempotency
    ON settlement_transactions (idempotency_key);

CREATE TABLE IF NOT EXISTS rejected_settlement_records (
    rejection_id UUID PRIMARY KEY,
    ingestion_run_id UUID NOT NULL REFERENCES ingestion_runs(run_id) ON DELETE CASCADE,
    source_record_id TEXT,
    raw_payload JSONB NOT NULL,
    rejection_reason TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_rejected_settlement_records_run
    ON rejected_settlement_records (ingestion_run_id);

