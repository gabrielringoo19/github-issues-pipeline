import logging
from datetime import datetime
from typing import Any

import requests

from ingestion.exceptions import GitHubAPIError

logger = logging.getLogger(__name__)

API_URL = "https://api.github.com"


class GitHubClient:
    def __init__(self, token: str, timeout: float = 30.0) -> None:
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            }
        )

    def fetch_issues_page(self, repo: str, since: datetime) -> list[dict[str, Any]]:
        url = f"{API_URL}/repos/{repo}/issues"
        params = {
            "state": "all",
            "per_page": 100,
            "since": since.isoformat(),
            "sort": "updated",
            "direction": "asc",
        }

        response = self.session.get(url, params=params, timeout=self.timeout)
        if response.status_code != 200:
            raise GitHubAPIError(
                f"GitHub returned {response.status_code} for {repo}: {response.text[:200]}"
            )

        issues = response.json()
        logger.info(
            "fetched page",
            extra={
                "repo": repo,
                "rows": len(issues),
                "rate_limit_remaining": response.headers.get("X-RateLimit-Remaining"),
            },
        )
        return issues
