"""
scheduler.py - Pipeline Orchestration
=======================================
Lightweight Python scheduler replacing Apache Airflow.
Runs the ETL pipeline on a configurable schedule.
Supports: manual trigger, scheduled runs, retry on failure.
"""
import time
import traceback
from src.pipeline import run_pipeline, start_scheduler
from src.utils import get_logger

logger = get_logger("scheduler")


if __name__ == "__main__":
    import sys
    try:
        if "--once" in sys.argv:
            run_pipeline()
        else:
            start_scheduler()
    except Exception as exc:
        logger.error("Scheduler failed: %s", exc)
        logger.error(traceback.format_exc())
