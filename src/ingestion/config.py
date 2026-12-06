import os
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import yaml
from dotenv import load_dotenv

from ingestion.exceptions import ConfigError

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_REPOS_FILE = PROJECT_ROOT / "config" / "repos.yaml"


@dataclass(frozen=True)
class DatabaseConfig:
    host: str
    port: int
    name: str
    user: str
    password: str = field(repr=False)


@dataclass(frozen=True)
class Settings:
    github_token: str = field(repr=False)
    database: DatabaseConfig
    repos: tuple[str, ...]
    backfill_start: datetime


def _require_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise ConfigError(f"Environment variable {name} is missing or empty")
    return value


def _load_repos_file(path: Path) -> tuple[tuple[str, ...], datetime]:
    if not path.exists():
        raise ConfigError(f"Repos file not found: {path}")

    data = yaml.safe_load(path.read_text()) or {}

    repos = data.get("repos")
    if not repos:
        raise ConfigError(f"No repos listed in {path}")
    for repo in repos:
        if not isinstance(repo, str) or repo.count("/") != 1:
            raise ConfigError(f"Repo must look like 'owner/name', got: {repo!r}")

    try:
        backfill_start = datetime.fromisoformat(str(data["backfill_start"]))
    except (KeyError, ValueError) as exc:
        raise ConfigError(f"backfill_start in {path} must be an ISO 8601 timestamp") from exc
    if backfill_start.tzinfo is None:
        raise ConfigError("backfill_start must include a timezone, e.g. 2024-01-01T00:00:00Z")

    return tuple(repos), backfill_start


def load_settings(repos_file: Path = DEFAULT_REPOS_FILE) -> Settings:
    load_dotenv(PROJECT_ROOT / ".env")

    try:
        port = int(_require_env("POSTGRES_PORT"))
    except ValueError as exc:
        raise ConfigError("POSTGRES_PORT must be a number") from exc

    database = DatabaseConfig(
        host=_require_env("POSTGRES_HOST"),
        port=port,
        name=_require_env("POSTGRES_DB"),
        user=_require_env("POSTGRES_USER"),
        password=_require_env("POSTGRES_PASSWORD"),
    )
    repos, backfill_start = _load_repos_file(repos_file)

    return Settings(
        github_token=_require_env("GITHUB_TOKEN"),
        database=database,
        repos=repos,
        backfill_start=backfill_start,
    )
