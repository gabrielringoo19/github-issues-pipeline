from datetime import datetime
from typing import Any

import psycopg

GET_SQL = "SELECT last_updated_at FROM raw.ingestion_watermark WHERE repo = %s"

SAVE_SQL = """
    INSERT INTO raw.ingestion_watermark (repo, last_updated_at, last_run_at)
    VALUES (%s, %s, now())
    ON CONFLICT (repo) DO UPDATE SET
        last_updated_at = GREATEST(raw.ingestion_watermark.last_updated_at, EXCLUDED.last_updated_at),
        last_run_at     = now()
"""


def get_watermark(conn: psycopg.Connection, repo: str) -> datetime | None:
    row = conn.execute(GET_SQL, (repo,)).fetchone()
    return row[0] if row else None


def resolve_since(conn: psycopg.Connection, repo: str, backfill_start: datetime) -> datetime:
    return get_watermark(conn, repo) or backfill_start


def max_updated_at(issues: list[dict[str, Any]]) -> datetime:
    return max(datetime.fromisoformat(issue["updated_at"]) for issue in issues)


def save_watermark(conn: psycopg.Connection, repo: str, last_updated_at: datetime) -> None:
    conn.execute(SAVE_SQL, (repo, last_updated_at))
