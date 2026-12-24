"""Loading: replace the warehouse contents in a single transaction."""

import polars as pl
from sqlalchemy import Connection, Engine, text

from ETL.config import get_logger
from ETL.exceptions import ETLError, LoadError
from ETL.validation import validate_loaded_counts

logger = get_logger("Load")

BATCH_SIZE = 5_000


def _insert(conn: Connection, table: str, df: pl.DataFrame) -> None:
    columns = ", ".join(f"`{c}`" for c in df.columns)
    placeholders = ", ".join(["%s"] * df.width)
    statement = f"INSERT INTO `{table}` ({columns}) VALUES ({placeholders})"
    for batch in df.iter_slices(BATCH_SIZE):
        conn.exec_driver_sql(statement, batch.rows())


def load_warehouse(engine: Engine, tables: dict[str, pl.DataFrame]) -> None:
    """Delete and reload every table atomically.

    ``tables`` is ordered dimensions first. Readers keep seeing the old data until the
    commit; any failure rolls back and leaves the previous warehouse intact.
    """
    try:
        with engine.begin() as conn:
            for table in reversed(tables):
                conn.execute(text(f"DELETE FROM `{table}`"))
            for table, df in tables.items():
                _insert(conn, table, df)
                logger.info("Loaded %s: %s rows", table, f"{df.height:,}")
            validate_loaded_counts(conn, tables)
    except ETLError:
        raise
    except Exception as e:
        raise LoadError(f"Load failed and was rolled back: {e}") from e
