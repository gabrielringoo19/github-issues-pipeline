CREATE SCHEMA IF NOT EXISTS raw;

CREATE TABLE IF NOT EXISTS raw.github_issues (
    id              BIGINT       PRIMARY KEY,
    repo            TEXT         NOT NULL,
    number          INTEGER      NOT NULL,
    is_pull_request BOOLEAN      NOT NULL,
    updated_at      TIMESTAMPTZ  NOT NULL,
    payload         JSONB        NOT NULL,
    ingested_at     TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_github_issues_repo_updated_at
    ON raw.github_issues (repo, updated_at);

CREATE TABLE IF NOT EXISTS raw.ingestion_watermark (
    repo            TEXT         PRIMARY KEY,
    last_updated_at TIMESTAMPTZ  NOT NULL,
    last_run_at     TIMESTAMPTZ  NOT NULL DEFAULT now()
);
