"""Application-specific exceptions."""


class ObjectReadError(Exception):
    """Raised when the pipeline cannot read the landing file."""


class ValidationError(Exception):
    """Raised when a settlement row fails validation."""


class PersistenceError(Exception):
    """Raised when PostgreSQL persistence fails."""

