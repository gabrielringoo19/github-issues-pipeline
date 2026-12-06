from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest
import requests

from ingestion.exceptions import GitHubAPIError, RateLimitError
from ingestion.github_client import GitHubClient

NOW = 1_000_000.0
SINCE = datetime(2024, 1, 1, tzinfo=timezone.utc)


@pytest.fixture
def client_with(make_response):
    def _build(responses):
        waits: list[float] = []
        client = GitHubClient("fake-token", sleep=waits.append, clock=lambda: NOW)
        client.session.get = MagicMock(side_effect=responses)
        return client, waits

    return _build


def test_pagination_follows_next_links_until_last_page(client_with, make_response, make_issue):
    client, _ = client_with(
        [
            make_response(json_data=[make_issue(issue_id=1)], next_url="https://next/2"),
            make_response(json_data=[make_issue(issue_id=2)], next_url="https://next/3"),
            make_response(json_data=[make_issue(issue_id=3)]),
        ]
    )

    pages = list(client.iter_issue_pages("duckdb/duckdb", SINCE))

    assert [[issue["id"] for issue in page] for page in pages] == [[1], [2], [3]]
    calls = client.session.get.call_args_list
    assert calls[0].args[0].endswith("/repos/duckdb/duckdb/issues")
    assert calls[0].kwargs["params"]["since"] == "2024-01-01T00:00:00+00:00"
    assert calls[1].args[0] == "https://next/2"
    assert calls[1].kwargs["params"] is None


def test_retries_transient_errors_with_exponential_backoff(client_with, make_response):
    client, waits = client_with(
        [requests.Timeout("timed out"), make_response(status=503), make_response(status=200)]
    )

    response = client._get("https://api.github.com/x", None)

    assert response.status_code == 200
    assert waits == [1.0, 2.0]


def test_does_not_retry_client_errors(client_with, make_response):
    client, waits = client_with([make_response(status=404, text="Not Found")])

    with pytest.raises(GitHubAPIError, match="404"):
        client._get("https://api.github.com/x", None)
    assert waits == []
    assert client.session.get.call_count == 1


def test_gives_up_after_max_attempts(client_with):
    client, waits = client_with([requests.ConnectionError("down")] * 5)

    with pytest.raises(GitHubAPIError, match="after 5 attempts"):
        client._get("https://api.github.com/x", None)
    assert waits == [1.0, 2.0, 4.0, 8.0]


def test_waits_until_rate_limit_reset(client_with, make_response):
    client, waits = client_with(
        [
            make_response(
                status=403,
                headers={"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": str(int(NOW + 30))},
            ),
            make_response(status=200),
        ]
    )

    assert client._get("https://api.github.com/x", None).status_code == 200
    assert waits == [31.0]


def test_respects_retry_after_header(client_with, make_response):
    client, waits = client_with(
        [make_response(status=429, headers={"Retry-After": "60"}), make_response(status=200)]
    )

    assert client._get("https://api.github.com/x", None).status_code == 200
    assert waits == [60.0]


def test_forbidden_without_rate_limit_headers_fails_fast(client_with, make_response):
    client, waits = client_with(
        [make_response(status=403, headers={"X-RateLimit-Remaining": "4000"}, text="Forbidden")]
    )

    with pytest.raises(GitHubAPIError, match="403") as exc_info:
        client._get("https://api.github.com/x", None)
    assert not isinstance(exc_info.value, RateLimitError)
    assert waits == []


def test_raises_rate_limit_error_when_reset_is_too_far(client_with, make_response):
    client, waits = client_with(
        [
            make_response(
                status=403,
                headers={"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": str(int(NOW + 7200))},
            )
        ]
    )

    with pytest.raises(RateLimitError):
        client._get("https://api.github.com/x", None)
    assert waits == []
