"""Loading: create the schema if needed and replace the warehouse contents in one transaction."""

import polars as pl
from sqlalchemy import Connection, Engine, text

from ETL.config import SQL_DIR, get_logger
from ETL.exceptions import ETLError, LoadError
from ETL.validation import validate_loaded_counts

logger = get_logger("Load")

SCHEMA_FILES = ("create_dimensions.sql", "create_fact.sql", "views.sql")


def create_schema(conn: Connection) -> None:
    with conn.connection.cursor() as cursor:
        for name in SCHEMA_FILES:
            cursor.execute((SQL_DIR / name).read_text(encoding="utf-8"))


def _copy(conn: Connection, table: str, df: pl.DataFrame) -> None:
    with conn.connection.cursor() as cursor, cursor.copy(f"COPY {table} ({', '.join(df.columns)}) FROM STDIN") as copy:
        for row in df.iter_rows():
            copy.write_row(row)


def load_warehouse(engine: Engine, tables: dict[str, pl.DataFrame]) -> None:
    """Truncate and reload every table atomically.

    ``tables`` is ordered dimensions first. Any failure rolls back and leaves the previous
    warehouse intact. The API reads its own derived tables, so it keeps answering meanwhile.
    """
    try:
        with engine.begin() as conn:
            create_schema(conn)
            conn.execute(text(f"TRUNCATE {', '.join(tables)}"))
            for table, df in tables.items():
                _copy(conn, table, df)
                logger.info("Loaded %s: %s rows", table, f"{df.height:,}")
            validate_loaded_counts(conn, tables)
            conn.execute(text(f"ANALYZE {', '.join(tables)}"))
    except ETLError:
        raise
    except Exception as e:
        raise LoadError(f"Load failed and was rolled back: {e}") from e
