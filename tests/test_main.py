from datetime import datetime, timezone
from unittest.mock import MagicMock

import ingestion.main as main_module
from ingestion.config import DatabaseConfig, Settings
from ingestion.exceptions import ConfigError, GitHubAPIError

SETTINGS = Settings(
    github_token="test-token",
    database=DatabaseConfig("localhost", 5433, "db", "user", "pw"),
    repos=("a/one", "b/two", "c/three"),
    backfill_start=datetime(2024, 1, 1, tzinfo=timezone.utc),
)


def test_run_continues_after_one_repo_fails(monkeypatch):
    def fake_ingest(client, db, repo, backfill_start):
        if repo == "b/two":
            raise GitHubAPIError("boom")
        return 10

    ingest = MagicMock(side_effect=fake_ingest)
    monkeypatch.setattr(main_module, "ingest_repo", ingest)

    assert main_module.run(SETTINGS, SETTINGS.repos) is False
    assert [call.args[2] for call in ingest.call_args_list] == ["a/one", "b/two", "c/three"]


def test_run_returns_true_when_all_repos_succeed(monkeypatch):
    monkeypatch.setattr(main_module, "ingest_repo", MagicMock(return_value=5))

    assert main_module.run(SETTINGS, SETTINGS.repos) is True


def test_main_uses_repo_argument(monkeypatch):
    monkeypatch.setattr(main_module, "load_settings", lambda: SETTINGS)
    run = MagicMock(return_value=True)
    monkeypatch.setattr(main_module, "run", run)

    assert main_module.main(["--repo", "x/only"]) == 0
    assert run.call_args.args[1] == ("x/only",)


def test_main_returns_1_on_config_error(monkeypatch):
    def broken():
        raise ConfigError("missing")

    monkeypatch.setattr(main_module, "load_settings", broken)

    assert main_module.main([]) == 1
