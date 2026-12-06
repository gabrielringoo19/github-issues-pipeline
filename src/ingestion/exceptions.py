class IngestionError(Exception):
    """Base class for every error raised by the ingestion package."""


class ConfigError(IngestionError):
    """A required setting is missing or invalid."""
