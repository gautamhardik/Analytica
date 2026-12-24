"""Pipeline entry point: ``python -m ETL.pipeline [--dry-run]``.

Order matters: extract -> transform -> validate -> load. The database is only touched
once every check has passed, and then in one transaction.
"""

import argparse
import sys
import time
from pathlib import Path

from sqlalchemy import Engine

from ETL.config import REPORT_DIR, get_db_engine, get_logger
from ETL.exceptions import ETLError
from ETL.extract import load_all_sources
from ETL.load import load_warehouse
from ETL.metrics import TableMetric, write_report
from ETL.transform import build_warehouse
from ETL.validation import validate_warehouse

logger = get_logger("Pipeline")


def run_pipeline(engine: Engine | None = None, raw_dir: Path | None = None, dry_run: bool = False) -> list[TableMetric]:
    """Run the pipeline and return per-table metrics. Raises ETLError on any failure."""
    started = time.perf_counter()
    sources = load_all_sources(raw_dir)
    tables = build_warehouse(sources)
    warnings = validate_warehouse(tables, sources)
    if dry_run:
        logger.info("Dry run: the database was not changed")
    else:
        load_warehouse(engine or get_db_engine(), tables)
    logger.info("Pipeline finished in %.1fs", time.perf_counter() - started)
    return [TableMetric(name, df.height, warnings[name]) for name, df in tables.items()]


def main() -> int:
    parser = argparse.ArgumentParser(description="Load the Olist CSV files into the MySQL warehouse.")
    parser.add_argument("--dry-run", action="store_true", help="extract, transform and validate only")
    args = parser.parse_args()
    try:
        metrics = run_pipeline(dry_run=args.dry_run)
    except (ETLError, RuntimeError) as e:
        logger.critical("%s: %s", type(e).__name__, e)
        return 1
    if not args.dry_run:
        write_report(metrics, REPORT_DIR / "etl_pipeline_metrics.csv")
    for m in metrics:
        logger.info("%-14s %9s rows  %s warnings", m.table, f"{m.rows:,}", f"{m.warnings:,}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
