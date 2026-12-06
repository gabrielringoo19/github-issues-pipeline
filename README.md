# GitHub Issues Pipeline

An ELT pipeline that keeps an up-to-date history of GitHub issues and pull requests from open-source data engineering tools, so it can be modeled and analyzed.

**Status:** Phase 1 of 4 (ingestion) complete. dbt modeling, Airflow orchestration and CI come next.

## Architecture

```
GitHub REST API (apache/airflow, dbt-labs/dbt-core, duckdb/duckdb, pola-rs/polars)
   │  Python package src/ingestion/
   │  pagination · retry + backoff · rate limiting · watermark · upsert
   ▼
raw.github_issues        raw JSON payload + ingestion time   (PostgreSQL in Docker)
raw.ingestion_watermark  last updated_at loaded per repo
```

| Phase | Scope | Tooling |
|---|---|---|
| 1 ✅ | Extract + Load into the raw layer | Python, Docker Compose, PostgreSQL, pytest |
| 2 | Staging, SCD2 snapshots, star schema, data tests | dbt |
| 3 | Scheduling, per-repo tasks, audit log, failure alerts | Airflow (Docker) |
| 4 | Lint, tests and dbt validation on every PR | GitHub Actions |

## How ingestion works

For each repo in `config/repos.yaml`:

1. Read the repo's watermark. If none exists, start from `backfill_start` (backfill).
2. Request issues with `since=<watermark>&sort=updated&direction=asc`, following the `Link` header page by page.
3. For each page, in **one transaction**: upsert rows into `raw.github_issues` and advance the watermark.

Reliability:

- **Idempotent**: `ON CONFLICT (id) DO UPDATE`, guarded so older data never overwrites newer data. Re-running never duplicates rows.
- **Checkpointed**: the watermark moves per page, so a failed run resumes from the last committed page.
- **Retries** timeouts and 5xx errors with exponential backoff (1s, 2s, 4s, 8s). 4xx errors fail fast.
- **Rate limits**: waits for `Retry-After` or `X-RateLimit-Reset`; gives up with `RateLimitError` if the wait exceeds 1 hour.
- **Isolated failures**: one failing repo does not stop the others; the process exits with code 1.
- **Structured logs**: one JSON object per line on stdout.

The only change made to the raw payload is removing `\u0000` characters, which PostgreSQL cannot store.

## Quickstart

Requirements: Docker with Compose, Python 3.12+, a GitHub [fine-grained token](https://github.com/settings/personal-access-tokens/new) with read-only access to public repositories.

```bash
cp .env.example .env              # then fill in GITHUB_TOKEN and POSTGRES_PASSWORD
docker compose up -d              # PostgreSQL on localhost:5433, raw tables created automatically

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .

python -m ingestion.main                          # all repos in config/repos.yaml
python -m ingestion.main --repo duckdb/duckdb     # a single repo
```

The first run backfills from `backfill_start`; later runs only fetch issues updated since the watermark.

## Configuration

| Where | What | In Git |
|---|---|---|
| `.env` | `GITHUB_TOKEN`, `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | No (see `.env.example`) |
| `config/repos.yaml` | Repos to ingest and `backfill_start` (ISO 8601 with timezone) | Yes |

Port 5433 is used on the host so it does not clash with a local PostgreSQL on 5432.

## Tests

```bash
pytest
```

Tests run offline: the GitHub API is mocked, sleeps and clocks are injected, and network access is blocked in `tests/conftest.py`.

## Project layout

```
config/repos.yaml                 repos + backfill start date
sql/migrations/                   raw schema (run automatically on a fresh Postgres volume)
src/ingestion/
  config.py                       .env + repos.yaml → typed, validated dataclasses
  exceptions.py                   IngestionError hierarchy
  logging_setup.py                JSON log formatter
  github_client.py                pagination, retry, rate limiting
  db.py                           PostgreSQL connection
  loader.py                       idempotent upsert into raw
  watermark.py                    per-repo watermark
  main.py                         entrypoint
tests/                            pytest suite
PRD.md                            data decisions
```
