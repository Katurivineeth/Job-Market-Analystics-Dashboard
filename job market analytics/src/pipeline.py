"""
pipeline.py - Advanced ETL Orchestrator
=======================================
Central controller for incremental extraction, validation, transformation,
loading, archival and runtime monitoring.
"""

import json
import time
import traceback
from datetime import datetime
from typing import List, Dict, Any

import schedule

from src.extract import extract
from src.load import load
from src.transform import transform
from src.validation import build_validation_report
from src.utils import Config, get_logger, get_existing_external_ids, backup_raw_records

logger = get_logger("pipeline")


def _cleanup_message(message: str) -> str:
    return message.strip().replace("\n", " ")


def run_pipeline(force_full_refresh: bool = False) -> int:
    """Execute a single full ETL cycle with retry-safe orchestration."""
    start_time = datetime.utcnow()
    logger.info("%s", "=" * 80)
    logger.info("PIPELINE EXECUTION STARTED: %s", start_time.isoformat())

    try:
        existing_ids = set()
        if not force_full_refresh:
            existing_ids = get_existing_external_ids()
            logger.info("Detected %s previously loaded external IDs", len(existing_ids))

        raw_data = extract(existing_external_ids=existing_ids)
        if not raw_data:
            logger.warning("No new records extracted. Pipeline will not load data.")
            return 0

        validation_report = build_validation_report(raw_data)
        if not validation_report["valid"]:
            logger.warning("Data quality issues found; continuing pipeline with caution.")

        transformed = transform(raw_data)
        loaded_count = load(transformed, raw_data=raw_data)

        backup_raw_records(raw_data, prefix=f"raw_extract_{start_time.strftime('%Y%m%d_%H%M%S')}")

        elapsed = time.time() - start_time.timestamp()
        logger.info("PIPELINE EXECUTION COMPLETED in %.1f seconds", elapsed)
        return loaded_count

    except Exception as exc:
        logger.error("Pipeline failed: %s", _cleanup_message(str(exc)))
        logger.error(traceback.format_exc())
        raise
    finally:
        logger.info("%s", "=" * 80)


def start_scheduler() -> None:
    """Run the pipeline on a schedule defined by environment configuration."""
    hours = Config.PIPELINE_SCHEDULE_HOURS
    logger.info("Starting schedule runner every %s hour(s)", hours)
    logger.info("Running initial load to warm up the database")
    run_pipeline()
    schedule.every(hours).hours.do(run_pipeline)

    try:
        while True:
            schedule.run_pending()
            time.sleep(30)
    except KeyboardInterrupt:
        logger.info("Scheduler stopped by user")


def get_runtime_report() -> Dict[str, Any]:
    """Return a lightweight pipeline health summary for monitoring."""
    return {
        "environment": Config.ENVIRONMENT,
        "database_url": Config.database_url(),
        "schedule_hours": Config.PIPELINE_SCHEDULE_HOURS,
    }
