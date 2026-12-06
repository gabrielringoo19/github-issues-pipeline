import logging
import time
from collections.abc import Callable, Iterator
from datetime import datetime
from typing import Any

import requests

from ingestion.exceptions import GitHubAPIError, RateLimitError

logger = logging.getLogger(__name__)

API_URL = "https://api.github.com"
RETRYABLE_STATUS = {500, 502, 503, 504}
RATE_LIMIT_STATUS = {403, 429}


class GitHubClient:
    def __init__(
        self,
        token: str,
        timeout: float = 30.0,
        max_attempts: int = 5,
        backoff_base: float = 1.0,
        max_rate_limit_wait: float = 3600.0,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.timeout = timeout
        self.max_attempts = max_attempts
        self.backoff_base = backoff_base
        self.max_rate_limit_wait = max_rate_limit_wait
        self._sleep = sleep
        self._clock = clock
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
        for attempt in range(1, self.max_attempts + 1):
            try:
                response = self.session.get(url, params=params, timeout=self.timeout)
            except (requests.Timeout, requests.ConnectionError) as exc:
                error = f"{type(exc).__name__}: {exc}"
            else:
                if response.status_code == 200:
                    return response
                if response.status_code in RATE_LIMIT_STATUS:
                    wait = self._rate_limit_wait(response)
                    if wait is not None:
                        if wait > self.max_rate_limit_wait:
                            raise RateLimitError(
                                f"Rate limit resets in {wait:.0f}s, "
                                f"longer than max {self.max_rate_limit_wait:.0f}s"
                            )
                        logger.warning(
                            "rate limited, waiting",
                            extra={"url": url, "attempt": attempt, "wait_seconds": round(wait)},
                        )
                        self._sleep(wait)
                        error = f"rate limited (HTTP {response.status_code})"
                        continue
                if response.status_code not in RETRYABLE_STATUS:
                    raise GitHubAPIError(
                        f"GitHub returned {response.status_code} for {url}: {response.text[:200]}"
                    )
                error = f"HTTP {response.status_code}"

            if attempt == self.max_attempts:
                break
            delay = self.backoff_base * 2 ** (attempt - 1)
            logger.warning(
                "request failed, retrying",
                extra={
                    "url": url,
                    "attempt": attempt,
                    "max_attempts": self.max_attempts,
                    "delay_seconds": delay,
                    "error": error,
                },
            )
            self._sleep(delay)

        raise GitHubAPIError(f"Giving up on {url} after {self.max_attempts} attempts: {error}")

    def _rate_limit_wait(self, response: requests.Response) -> float | None:
        retry_after = response.headers.get("Retry-After")
        if retry_after is not None:
            return float(retry_after)
        if response.headers.get("X-RateLimit-Remaining") == "0":
            reset_at = float(response.headers.get("X-RateLimit-Reset", 0))
            return max(reset_at - self._clock(), 0) + 1
        return None
