import argparse
import logging
import sys
import time
from datetime import datetime

from ingestion.config import DatabaseConfig, Settings, load_settings
from ingestion.db import connect
from ingestion.exceptions import ConfigError, IngestionError
from ingestion.github_client import GitHubClient
from ingestion.loader import upsert_issues
from ingestion.logging_setup import setup_logging
from ingestion.watermark import max_updated_at, resolve_since, save_watermark

logger = logging.getLogger(__name__)


def ingest_repo(
    client: GitHubClient, db: DatabaseConfig, repo: str, backfill_start: datetime
) -> int:
    with connect(db) as conn:
        since = resolve_since(conn, repo, backfill_start)
    logger.info("repo started", extra={"repo": repo, "since": since.isoformat()})

    total = 0
    for page in client.iter_issue_pages(repo, since):
        if not page:
            continue
        with connect(db) as conn:
            total += upsert_issues(conn, repo, page)
            save_watermark(conn, repo, max_updated_at(page))
    return total


def run(settings: Settings, repos: tuple[str, ...]) -> bool:
    client = GitHubClient(settings.github_token)
    failed: list[str] = []

    for repo in repos:
        started = time.monotonic()
        try:
            rows = ingest_repo(client, settings.database, repo, settings.backfill_start)
        except IngestionError:
            logger.exception("repo failed", extra={"repo": repo})
            failed.append(repo)
            continue
        logger.info(
            "repo finished",
            extra={
                "repo": repo,
                "rows": rows,
                "duration_seconds": round(time.monotonic() - started, 1),
            },
        )

    if failed:
        logger.error("run finished with failures", extra={"failed_repos": failed})
        return False
    logger.info("run finished", extra={"repos": list(repos)})
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingest GitHub issues into raw.github_issues")
    parser.add_argument(
        "--repo",
        action="append",
        help="Only ingest this repo (owner/name). Repeatable. Default: all repos in config/repos.yaml",
    )
    args = parser.parse_args(argv)

    setup_logging()
    try:
        settings = load_settings()
    except ConfigError:
        logger.exception("invalid configuration")
        return 1

    repos = tuple(args.repo) if args.repo else settings.repos
    return 0 if run(settings, repos) else 1


if __name__ == "__main__":
    sys.exit(main())
