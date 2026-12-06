import logging
from datetime import datetime
from typing import Any

import psycopg
from psycopg.types.json import Jsonb

logger = logging.getLogger(__name__)

UPSERT_SQL = """
    INSERT INTO raw.github_issues (id, repo, number, is_pull_request, updated_at, payload)
    VALUES (%s, %s, %s, %s, %s, %s)
    ON CONFLICT (id) DO UPDATE SET
        repo            = EXCLUDED.repo,
        number          = EXCLUDED.number,
        is_pull_request = EXCLUDED.is_pull_request,
        updated_at      = EXCLUDED.updated_at,
        payload         = EXCLUDED.payload,
        ingested_at     = now()
    WHERE raw.github_issues.updated_at <= EXCLUDED.updated_at
"""


def to_row(repo: str, issue: dict[str, Any]) -> tuple[Any, ...]:
    return (
        issue["id"],
        repo,
        issue["number"],
        "pull_request" in issue,
        datetime.fromisoformat(issue["updated_at"]),
        Jsonb(issue),
    )


def upsert_issues(conn: psycopg.Connection, repo: str, issues: list[dict[str, Any]]) -> int:
    if not issues:
        return 0
    rows = [to_row(repo, issue) for issue in issues]
    with conn.cursor() as cur:
        cur.executemany(UPSERT_SQL, rows)
    logger.info("upserted rows", extra={"repo": repo, "rows": len(rows)})
    return len(rows)
