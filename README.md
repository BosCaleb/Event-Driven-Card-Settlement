# Event-Driven Card Settlement Pipeline

Production-grade AWS Lambda pipeline that reacts to new settlement files arriving in S3, validates and ingests them into PostgreSQL, and records both accepted and rejected rows with structured logging and run-level audit history.

## Project Overview

### Name

Event-Driven Card Settlement Pipeline

### Problem It Solves

Fintech platforms frequently receive near-real-time settlement or processor drop files containing card payments, refunds, and adjustments. Manually polling for these files increases latency and operational risk. This project demonstrates an event-driven ingestion design where an S3 upload triggers AWS Lambda immediately, validates each settlement row, and writes the results into PostgreSQL for downstream reconciliation and reporting.

### Architecture

```text
Processor / Payment Gateway
          |
          | uploads CSV file
          v
+---------------------------+
| Amazon S3 landing bucket  |
| fintech-processor-landing |
+-------------+-------------+
              |
              | ObjectCreated event
              v
+---------------------------+
| AWS Lambda                |
| handler()                 |
| - structured logging      |
| - per-file audit run      |
| - validation + parsing    |
+-------------+-------------+
              |
              v
+---------------------------+
| PostgreSQL / Amazon RDS   |
| - ingestion_runs          |
| - settlement_transactions |
| - rejected_records        |
+---------------------------+
```

## Repository Structure

```text
event-driven-card-settlement-pipeline/
├── .env.example
├── .gitignore
├── README.md
├── docker-compose.yml
├── pyproject.toml
├── data/
│   └── processor-drop/
│       └── fintech-processor-landing/
│           └── settlements/
│               └── 2026/
│                   └── 04/
│                       └── 21/
│                           └── settlement_batch_2026-04-21T09-00-00Z.csv
├── events/
│   └── s3_put_event.json
├── sql/
│   └── 001_init_schema.sql
├── src/
│   └── event_driven_settlement/
│       ├── __init__.py
│       ├── cli.py
│       ├── config.py
│       ├── lambda_handler.py
│       ├── logging_utils.py
│       ├── application/
│       │   ├── __init__.py
│       │   └── ingestion_service.py
│       ├── domain/
│       │   ├── __init__.py
│       │   ├── exceptions.py
│       │   ├── interfaces.py
│       │   └── models.py
│       └── infrastructure/
│           ├── __init__.py
│           ├── object_storage.py
│           ├── parsers.py
│           └── postgres.py
└── tests/
    ├── fixtures/
    │   └── settlement_file_valid_and_invalid.csv
    ├── test_ingestion_service.py
    ├── test_lambda_handler.py
    └── test_parsers.py
```

## Full Working Code Highlights

- `lambda_handler.py` is the AWS Lambda entrypoint for S3 `ObjectCreated` events.
- `ingestion_service.py` coordinates file reads, row validation, persistence, and run completion.
- `parsers.py` validates transaction type, settlement status, card scheme, amount math, and masking rules.
- `postgres.py` persists accepted rows and rejected rows separately so bad records are visible without losing the whole file.
- `cli.py` allows local schema setup and local Lambda simulation using a checked-in S3 event payload.

## Database Design

### `ingestion_runs`

One audit row per processed file. Stores bucket, object key, status, counts, and terminal error message.

### `settlement_transactions`

Stores accepted payment processor rows with an idempotency key, processor reference, raw payload, and run lineage.

### `rejected_settlement_records`

Stores rows that failed validation so operations teams can review them without reprocessing the entire batch blindly.

Full schema: [sql/001_init_schema.sql](sql/001_init_schema.sql)

## AWS Components

### Lambda Function

Code entrypoint: [lambda_handler.py](src/event_driven_settlement/lambda_handler.py)

Responsibilities:

- parse S3 event records
- fetch the uploaded object from S3
- validate and transform settlement rows
- upsert valid rows into PostgreSQL
- store invalid rows in a rejection table
- emit structured JSON logs for CloudWatch

### S3 Usage

- bucket role: landing zone for processor settlement drops
- trigger type: `ObjectCreated:*`
- object key pattern: `settlements/YYYY/MM/DD/<file>.csv`
- local simulation mirrors the S3 path under `data/processor-drop/`

### Event Trigger Flow

1. A payment processor uploads a settlement CSV into S3.
2. S3 emits an `ObjectCreated` event.
3. Lambda receives the event and reads the file.
4. Valid rows are inserted or updated in PostgreSQL.
5. Invalid rows are stored separately with rejection reasons.
6. CloudWatch receives structured logs for operations visibility.

## Setup

### 1. Start PostgreSQL

```bash
docker compose up -d
```

### 2. Create a virtual environment

```bash
python -m venv .venv
source .venv/bin/activate
```

On Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -e .[dev]
```

### 4. Configure environment

```bash
cp .env.example .env
```

For local S3 simulation, set:

```env
LOCAL_S3_ROOT=./data/processor-drop
```

## How To Run Locally

Initialize the schema:

```bash
settlement-pipeline init-db --schema sql/001_init_schema.sql
```

Invoke the Lambda flow locally with the checked-in S3 event:

```bash
settlement-pipeline invoke-local --event events/s3_put_event.json
```

Run tests:

```bash
pytest
```

## How To Deploy

1. Package the application for Lambda with its dependencies.
2. Create an S3 landing bucket such as `fintech-processor-landing`.
3. Deploy the Lambda function with environment variables for RDS connectivity.
4. Configure an `ObjectCreated` notification from the bucket to the Lambda function.
5. Grant IAM permissions:
   - `s3:GetObject` on the landing bucket
   - CloudWatch Logs write permissions
   - network access to the PostgreSQL or RDS instance

In production, the database would normally be Amazon RDS for PostgreSQL inside private subnets, with Lambda attached to the same VPC security boundary.

## Example Queries

Recent settlements by merchant:

```sql
SELECT
    merchant_id,
    transaction_timestamp,
    net_amount,
    currency,
    settlement_status
FROM settlement_transactions
WHERE merchant_id = 'MER-001'
ORDER BY transaction_timestamp DESC;
```

Rejected rows for a given file:

```sql
SELECT
    r.source_record_id,
    r.rejection_reason,
    r.raw_payload
FROM rejected_settlement_records r
JOIN ingestion_runs i
    ON i.run_id = r.ingestion_run_id
WHERE i.object_key = 'settlements/2026/04/21/settlement_batch_2026-04-21T09-00-00Z.csv';
```

## Design Decisions

- Event-driven first: S3 notifications remove polling and reduce ingestion latency.
- Idempotent upserts: duplicate event delivery does not create duplicate transaction rows.
- Partial success support: bad rows are isolated into a rejection table rather than failing the whole file.
- Structured logging: the same JSON logs work locally and in CloudWatch.
- Clean architecture: storage, parsing, and persistence are swappable behind clear boundaries.

## Production Considerations

### Scaling

- Reserve Lambda concurrency based on expected file arrival rates.
- For large files, split parsing and loading with S3 -> SQS -> Lambda fan-out or Step Functions.
- Move high-volume loads to staged COPY operations or AWS Glue for very large processor batches.

### Monitoring

- Track file processing latency, records loaded, records rejected, and repeated object retries.
- Add CloudWatch alarms on Lambda errors, high rejection rates, and database connectivity failures.
- Emit a correlation id using `bucket + key + etag` for tracing across logs and alerts.

### Cost Optimization

- Keep Lambda memory tuned to the smallest value that still gives acceptable parse time.
- Store only necessary raw payload fields for rejected rows if retention costs become material.
- Retain landing files in S3 with lifecycle policies that move older files to cheaper storage classes.

### Security

- Use IAM least privilege for Lambda and bucket access.
- Store database credentials in AWS Secrets Manager, not plaintext environment variables, in production.
- Keep the RDS instance in private subnets and restrict ingress to the Lambda security group.
- Ensure settlement files contain masked PAN values only and never full card numbers.

## Future Improvements

- Add dead-letter queues for irrecoverable Lambda failures.
- Publish ingestion outcomes to EventBridge for downstream reconciliation workflows.
- Add schema versioning and processor-specific adapters for multiple payment gateways.
- Introduce contract tests against sample processor files from Visa, Mastercard, and PSP partners.
