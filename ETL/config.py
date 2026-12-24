"""ETL configuration: paths, environment loading, logging and the database engine."""

import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import Engine, create_engine, make_url

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DATA_DIR = Path(os.getenv("RAW_DATA_DIR", PROJECT_ROOT / "DATA" / "raw"))
REPORT_DIR = Path(os.getenv("ETL_REPORT_DIR", PROJECT_ROOT / "DOCS" / "reports"))
SQL_DIR = PROJECT_ROOT / "SQL"

# Real environment variables win over the .env file.
load_dotenv(PROJECT_ROOT / ".env")


def get_logger(name: str = "ETL") -> logging.Logger:
    """Return a logger that writes to stderr once, however often it is requested."""
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s"))
        logger.addHandler(handler)
    return logger


def make_db_engine(database_url: str) -> Engine:
    """Accept the postgres:// form that hosts such as Neon hand out."""
    url = make_url(database_url.replace("postgres://", "postgresql://", 1))
    return create_engine(url.set(drivername="postgresql+psycopg"), pool_pre_ping=True)


def get_db_engine() -> Engine:
    """Build the engine from DATABASE_URL. Fails early when it is not configured."""
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is not set. Copy .env.example to .env and fill it in.")
    return make_db_engine(database_url)
