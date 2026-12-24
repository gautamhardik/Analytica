"""Exception types raised by the ETL package."""


class ETLError(Exception):
    """Base class for every ETL failure."""


class ExtractionError(ETLError):
    """A raw source file is missing or unreadable."""


class TransformationError(ETLError):
    """A join, cast or derived measure failed."""


class ValidationError(ETLError):
    """A data-quality, schema or referential-integrity check failed."""


class LoadError(ETLError):
    """Writing to the database failed (the transaction is rolled back)."""
