"""
utils.py - Shared Utilities
============================
Provides structured logging, configuration loading, database helpers,
quality backups, and infrastructure for enterprise ETL orchestration.
"""

import json
import os
import sys
import logging
from pathlib import Path
from datetime import datetime
from typing import Any, Dict, List, Set

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.models import Job

# -- Load .env from project root --
PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


# -- Configuration --
class Config:
    """Centralised configuration loaded from environment variables."""

    # Indian Jobs API
    API_BASE_URL = os.getenv("API_BASE_URL", "https://jobs.indianapi.in")
    API_KEY = os.getenv("API_KEY", "demo")
    API_RESULTS_LIMIT = int(os.getenv("API_RESULTS_LIMIT", "50"))
    API_MAX_PAGES = int(os.getenv("API_MAX_PAGES", "5"))

    # Database
    DATABASE_PATH = PROJECT_ROOT / os.getenv("DATABASE_PATH", "data/job_market.db")

    # Pipeline
    PIPELINE_SCHEDULE_HOURS = int(os.getenv("PIPELINE_SCHEDULE_HOURS", "24"))
    DATA_RETENTION_DAYS = int(os.getenv("DATA_RETENTION_DAYS", "365"))
    BACKUP_PATH = PROJECT_ROOT / os.getenv("BACKUP_PATH", "data/backups")

    # Logging
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_DIR = PROJECT_ROOT / os.getenv("LOG_DIR", "logs")

    # Admin / role-based access
    ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "admin-token-please-change")
    ENVIRONMENT = os.getenv("ENVIRONMENT", "development")

    @classmethod
    def is_demo_mode(cls) -> bool:
        """Return True when no real API credentials are configured."""
        return cls.API_KEY in ("demo", "your_api_key_here", "")

    @classmethod
    def database_url(cls) -> str:
        return f"sqlite:///{cls.DATABASE_PATH}"


# -- Logging Setup --
def get_logger(name: str) -> logging.Logger:
    """
    Return a structured logger that writes to both console and a
    timestamped log file inside the configured LOG_DIR.
    """
    logger = logging.getLogger(name)

    if logger.handlers:
        return logger

    logger.setLevel(getattr(logging, Config.LOG_LEVEL.upper(), logging.INFO))

    console_fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)-18s | %(message)s",
        datefmt="%H:%M:%S",
    )
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(console_fmt)
    logger.addHandler(console_handler)

    Config.LOG_DIR.mkdir(parents=True, exist_ok=True)
    today = datetime.now().strftime("%Y-%m-%d")
    file_handler = logging.FileHandler(
        Config.LOG_DIR / f"pipeline_{today}.log", encoding="utf-8"
    )
    file_fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)-18s | %(funcName)s:%(lineno)d | %(message)s"
    )
    file_handler.setFormatter(file_fmt)
    logger.addHandler(file_handler)

    return logger


# -- Database Helpers --
_engine = None


def get_engine():
    """Lazy-initialised SQLAlchemy engine (singleton)."""
    global _engine
    if _engine is None:
        Config.DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
        _engine = create_engine(
            Config.database_url(),
            echo=False,
            connect_args={"check_same_thread": False, "timeout": 30},
        )
    return _engine


def get_session():
    """Return a new SQLAlchemy session."""
    Session = sessionmaker(bind=get_engine())
    return Session()


def get_existing_external_ids() -> Set[str]:
    """Return existing external_ids from the jobs fact table for incremental processing."""
    session = get_session()
    try:
        ids = {job.external_id for job in session.query(Job.external_id).all()}
        return ids
    except Exception:
        return set()
    finally:
        session.close()


def backup_raw_records(raw_records: List[Dict[str, Any]], prefix: str = "raw_extract") -> Path:
    """Write raw extraction payloads to a dated backup CSV for audit and archival."""
    if not raw_records:
        return None

    Config.BACKUP_PATH.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    backup_file = Config.BACKUP_PATH / f"{prefix}_{timestamp}.json"
    with open(backup_file, "w", encoding="utf-8") as handle:
        json.dump(raw_records, handle, indent=2, default=str)

    return backup_file
