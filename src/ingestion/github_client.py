import logging
from collections.abc import Iterator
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

    def iter_issue_pages(self, repo: str, since: datetime) -> Iterator[list[dict[str, Any]]]:
        url: str | None = f"{API_URL}/repos/{repo}/issues"
        params: dict[str, Any] | None = {
            "state": "all",
            "per_page": 100,
            "since": since.isoformat(),
            "sort": "updated",
            "direction": "asc",
        }
        page = 0

        while url:
            response = self._get(url, params)
            issues = response.json()
            page += 1
            logger.info(
                "fetched page",
                extra={
                    "repo": repo,
                    "page": page,
                    "rows": len(issues),
                    "rate_limit_remaining": response.headers.get("X-RateLimit-Remaining"),
                },
            )
            yield issues

            url = response.links.get("next", {}).get("url")
            params = None

    def _get(self, url: str, params: dict[str, Any] | None) -> requests.Response:
        response = self.session.get(url, params=params, timeout=self.timeout)
        if response.status_code != 200:
            raise GitHubAPIError(
                f"GitHub returned {response.status_code} for {url}: {response.text[:200]}"
            )
        return response
