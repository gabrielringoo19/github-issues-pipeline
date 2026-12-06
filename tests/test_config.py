from datetime import datetime, timezone

import pytest

import ingestion.config as config
from ingestion.exceptions import ConfigError

VALID_ENV = {
    "GITHUB_TOKEN": "test-token",
    "POSTGRES_HOST": "localhost",
    "POSTGRES_PORT": "5433",
    "POSTGRES_DB": "test_db",
    "POSTGRES_USER": "test_user",
    "POSTGRES_PASSWORD": "test-password",
}


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setattr(config, "load_dotenv", lambda *args, **kwargs: None)
    for key, value in VALID_ENV.items():
        monkeypatch.setenv(key, value)
    return monkeypatch


@pytest.fixture
def repos_file(tmp_path):
    def _write(content: str):
        path = tmp_path / "repos.yaml"
        path.write_text(content)
        return path

    return _write


VALID_YAML = """
backfill_start: "2024-01-01T00:00:00Z"
repos:
  - apache/airflow
  - duckdb/duckdb
"""


def test_load_settings_reads_env_and_yaml(env, repos_file):
    settings = config.load_settings(repos_file(VALID_YAML))

    assert settings.repos == ("apache/airflow", "duckdb/duckdb")
    assert settings.backfill_start == datetime(2024, 1, 1, tzinfo=timezone.utc)
    assert settings.database.port == 5433
    assert settings.github_token == "test-token"


def test_secrets_are_hidden_from_repr(env, repos_file):
    settings = config.load_settings(repos_file(VALID_YAML))

    assert "test-token" not in repr(settings)
    assert "test-password" not in repr(settings)


def test_missing_env_var_raises_config_error(env, repos_file):
    env.delenv("GITHUB_TOKEN")

    with pytest.raises(ConfigError, match="GITHUB_TOKEN"):
        config.load_settings(repos_file(VALID_YAML))


def test_non_numeric_port_raises_config_error(env, repos_file):
    env.setenv("POSTGRES_PORT", "abc")

    with pytest.raises(ConfigError, match="POSTGRES_PORT"):
        config.load_settings(repos_file(VALID_YAML))


def test_bad_repo_format_raises_config_error(env, repos_file):
    path = repos_file('backfill_start: "2024-01-01T00:00:00Z"\nrepos:\n  - apache-airflow\n')

    with pytest.raises(ConfigError, match="owner/name"):
        config.load_settings(path)


def test_backfill_start_without_timezone_raises_config_error(env, repos_file):
    path = repos_file('backfill_start: "2024-01-01T00:00:00"\nrepos:\n  - a/b\n')

    with pytest.raises(ConfigError, match="timezone"):
        config.load_settings(path)


def test_missing_repos_file_raises_config_error(env, tmp_path):
    with pytest.raises(ConfigError, match="not found"):
        config.load_settings(tmp_path / "nope.yaml")
