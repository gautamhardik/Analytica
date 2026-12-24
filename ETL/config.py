"""ETL configuration: paths, environment loading, logging and the database engine."""

import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import URL, Engine, create_engine

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DATA_DIR = Path(os.getenv("RAW_DATA_DIR", PROJECT_ROOT / "DATA" / "raw"))
REPORT_DIR = Path(os.getenv("ETL_REPORT_DIR", PROJECT_ROOT / "DOCS" / "reports"))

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


def get_db_engine() -> Engine:
    """Build the engine from DB_* variables. Fails early when the user is not configured."""
    user = os.getenv("DB_USER")
    if not user:
        raise RuntimeError("DB_USER is not set. Copy .env.example to .env and fill in the DB_* values.")
    url = URL.create(
        "mysql+pymysql",
        username=user,
        password=os.getenv("DB_PASSWORD", ""),
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        database=os.getenv("DB_NAME", "brazilian_ecommerce_dw"),
        query={"charset": "utf8mb4"},
    )
    return create_engine(url, pool_pre_ping=True)
