import logging
from datetime import datetime
from typing import Any

import psycopg
from psycopg.types.json import Jsonb

from ingestion.exceptions import LoadError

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


def strip_null_chars(value: Any) -> Any:
    if isinstance(value, str):
        return value.replace("\x00", "")
    if isinstance(value, dict):
        return {key: strip_null_chars(item) for key, item in value.items()}
    if isinstance(value, list):
        return [strip_null_chars(item) for item in value]
    return value


def to_row(repo: str, issue: dict[str, Any]) -> tuple[Any, ...]:
    return (
        issue["id"],
        repo,
        issue["number"],
        "pull_request" in issue,
        datetime.fromisoformat(issue["updated_at"]),
        Jsonb(strip_null_chars(issue)),
    )


def upsert_issues(conn: psycopg.Connection, repo: str, issues: list[dict[str, Any]]) -> int:
    if not issues:
        return 0
    rows = [to_row(repo, issue) for issue in issues]
    try:
        with conn.cursor() as cur:
            cur.executemany(UPSERT_SQL, rows)
    except psycopg.Error as exc:
        ids = [issue["id"] for issue in issues]
        raise LoadError(
            f"Upsert failed for {repo} (issue ids {ids[0]}..{ids[-1]}): {exc}"
        ) from exc
    logger.info("upserted rows", extra={"repo": repo, "rows": len(rows)})
    return len(rows)
