import socket
from typing import Any
from unittest.mock import MagicMock

import pytest


@pytest.fixture(autouse=True)
def block_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def guard(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("Tests must not use the network")

    monkeypatch.setattr(socket.socket, "connect", guard)


@pytest.fixture
def make_issue():
    def _make(
        issue_id: int = 1,
        number: int = 10,
        updated_at: str = "2024-05-01T12:00:00Z",
        is_pr: bool = False,
        **extra: Any,
    ) -> dict[str, Any]:
        issue = {
            "id": issue_id,
            "number": number,
            "title": f"Issue {number}",
            "state": "open",
            "updated_at": updated_at,
            **extra,
        }
        if is_pr:
            issue["pull_request"] = {"url": "https://api.github.com/pulls/1"}
        return issue

    return _make


@pytest.fixture
def make_response():
    def _make(
        status: int = 200,
        json_data: Any = None,
        headers: dict[str, str] | None = None,
        next_url: str | None = None,
        text: str = "",
    ) -> MagicMock:
        response = MagicMock()
        response.status_code = status
        response.headers = headers or {}
        response.links = {"next": {"url": next_url}} if next_url else {}
        response.text = text
        response.json.return_value = json_data if json_data is not None else []
        return response

    return _make
