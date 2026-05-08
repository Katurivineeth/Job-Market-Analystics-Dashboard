"""
main_pipeline.py - Central ETL Orchestration Controller
========================================================
Provides CLI access to scheduled and one-shot pipeline execution,
and exposes runtime controls for production-style automation.
"""

import argparse
from src.pipeline import run_pipeline, start_scheduler, get_runtime_report
from src.utils import get_logger

logger = get_logger("main_pipeline")


def main():
    parser = argparse.ArgumentParser(description="Job Market Analytics orchestration CLI")
    parser.add_argument("--schedule", action="store_true", help="Start the recurring scheduler")
    parser.add_argument("--run", action="store_true", help="Run the pipeline once")
    parser.add_argument("--status", action="store_true", help="Print pipeline runtime report")
    parser.add_argument("--force-refresh", action="store_true", help="Force a full refresh ignoring existing records")
    args = parser.parse_args()

    if args.status:
        report = get_runtime_report()
        print("Pipeline runtime report:")
        for key, value in report.items():
            print(f"  {key}: {value}")
        return

    if args.schedule:
        logger.info("Starting recurring scheduler...")
        start_scheduler()
        return

    if args.run or not any([args.schedule, args.status]):
        logger.info("Executing pipeline once...")
        loaded = run_pipeline(force_full_refresh=args.force_refresh)
        logger.info("Finished run: %s records loaded", loaded)
        return

    parser.print_help()
