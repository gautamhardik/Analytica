"""Fill an empty database with the warehouse that ships in SQL/seed: ``python -m ETL.seed [--force]``.

Does nothing when the warehouse already holds sales, so it is safe to run on every start.
"""

import argparse
import sys

import polars as pl
from sqlalchemy import Engine, text

from ETL.config import SQL_DIR, get_db_engine, get_logger
from ETL.exceptions import ETLError
from ETL.load import create_schema, load_warehouse

logger = get_logger("Seed")

# Dimensions first, because sales reference them.
TABLES = ("dim_geography", "dim_customer", "dim_seller", "dim_product", "dim_date", "fact_sales")


def seed(engine: Engine, force: bool = False) -> bool:
    """Returns True when the seed was loaded."""
    with engine.begin() as conn:
        create_schema(conn)
        has_sales = conn.execute(text("SELECT EXISTS (SELECT 1 FROM fact_sales)")).scalar_one()
    if has_sales and not force:
        logger.info("The warehouse already holds sales, nothing to do")
        return False
    load_warehouse(engine, {name: pl.read_parquet(SQL_DIR / "seed" / f"{name}.parquet") for name in TABLES})
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Load the shipped warehouse into an empty database.")
    parser.add_argument("--force", action="store_true", help="replace the current contents")
    args = parser.parse_args()
    try:
        seed(get_db_engine(), args.force)
    except (ETLError, RuntimeError) as e:
        logger.critical("%s: %s", type(e).__name__, e)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
