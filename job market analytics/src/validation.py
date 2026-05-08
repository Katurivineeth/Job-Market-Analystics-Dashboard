"""
validation.py - Data Quality and Schema Validation
===================================================
Provides reusable dataset validation checks for the ETL pipeline.
"""

import json
from typing import Any, Dict, List
import pandas as pd
from src.utils import get_logger

logger = get_logger("validation")

EXPECTED_JOB_COLUMNS = [
    "external_id",
    "title",
    "company",
    "location",
    "salary_min",
    "salary_max",
    "salary_currency",
    "posting_date",
    "source",
    "url",
]


def validate_schema(raw_records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Validate raw record schema and identify missing fields."""
    issues = []
    for index, record in enumerate(raw_records):
        missing = [col for col in EXPECTED_JOB_COLUMNS if col not in record]
        if missing:
            issues.append({"record": index, "missing_columns": missing})
    return {
        "records_validated": len(raw_records),
        "schema_issues": issues,
        "valid": len(issues) == 0,
    }


def validate_salary(df: pd.DataFrame) -> Dict[str, Any]:
    """Detect invalid salary values and null salary thresholds."""
    if df.empty:
        return {"valid": True, "issues": []}

    salary_mask = df["salary_min"].notna() & df["salary_max"].notna()
    invalid_salary = df[salary_mask & (df["salary_max"] < df["salary_min"])]
    null_salary_count = df[["salary_min", "salary_max"]].isna().any(axis=1).sum()
    warning_threshold = int(len(df) * 0.15)
    issues = []
    if not invalid_salary.empty:
        issues.append({
            "type": "invalid_salary_range",
            "count": len(invalid_salary),
            "sample_ids": invalid_salary["external_id"].head(5).tolist(),
        })
    if null_salary_count >= warning_threshold:
        issues.append({
            "type": "salary_null_threshold",
            "count": int(null_salary_count),
            "threshold": warning_threshold,
        })
    return {"valid": len(issues) == 0, "issues": issues}


def detect_duplicates(raw_records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Detect duplicate ids or payloads in the raw dataset."""
    seen_ids = set()
    seen_hashes = set()
    duplicates = []

    for index, record in enumerate(raw_records):
        external_id = record.get("external_id")
        payload = json.dumps(record, sort_keys=True)
        payload_hash = hash(payload)

        if external_id in seen_ids:
            duplicates.append({"record": index, "external_id": external_id, "reason": "duplicate_external_id"})
        if payload_hash in seen_hashes:
            duplicates.append({"record": index, "external_id": external_id, "reason": "duplicate_payload"})
        seen_ids.add(external_id)
        seen_hashes.add(payload_hash)

    return {"duplicate_issues": duplicates, "has_duplicates": len(duplicates) > 0}


def build_validation_report(raw_records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Build a summary quality report for raw extraction results."""
    schema_report = validate_schema(raw_records)
    duplicate_report = detect_duplicates(raw_records)
    report = {
        "schema": schema_report,
        "duplicates": duplicate_report,
        "valid": schema_report["valid"] and not duplicate_report["has_duplicates"],
    }
    logger.info("Validation report: %s", report)
    return report
