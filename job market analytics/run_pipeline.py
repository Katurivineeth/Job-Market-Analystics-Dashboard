"""
run_pipeline.py - Main Entry Point
====================================
Run this script to execute the full ETL pipeline manually,
or start the background scheduler for automated runs.

Usage:
    python run_pipeline.py              # Run once
    python run_pipeline.py --schedule   # Run on schedule (every N hours)
"""
import sys
import os

# Ensure project root is on the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.scheduler import run_pipeline, start_scheduler
from src.utils import get_logger

logger = get_logger("main")

if __name__ == "__main__":
    if "--schedule" in sys.argv:
        logger.info("Starting scheduled pipeline mode...")
        start_scheduler()
    else:
        logger.info("Running single pipeline execution...")
        run_pipeline()
        logger.info("Done. Run 'streamlit run dashboard/app.py' to view the dashboard.")
