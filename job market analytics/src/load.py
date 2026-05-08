"""
load.py - Data Loading Layer
==============================
Loads transformed DataFrames into SQLite via SQLAlchemy.
Features:
  • Incremental loading (upsert – skip existing records)
  • Batch inserts for performance
  • Foreign key resolution (skill name -> skill id)
  • Raw data persistence and archival
  • Pipeline run tracking
"""
import hashlib
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional

import pandas as pd
from sqlalchemy.exc import SQLAlchemyError

from src.models import (
    Job,
    Skill,
    JobSkill,
    PipelineRun,
    RawJob,
    JobArchive,
    init_db,
)
from src.utils import get_engine, get_session, get_logger, Config

logger = get_logger("load")
BATCH_SIZE = 100


def _ensure_tables(engine):
    """Create tables if they don't exist."""
    init_db(engine)
    logger.info("Database tables verified")
    
    # Migrate missing columns to existing jobs table
    _migrate_missing_columns(engine)


def _migrate_missing_columns(engine):
    """Add missing columns to jobs table if they don't exist."""
    from sqlalchemy import text
    
    with engine.connect() as conn:
        # Check existing columns
        cursor = conn.connection.cursor()
        cursor.execute("PRAGMA table_info(jobs)")
        existing_cols = {row[1] for row in cursor.fetchall()}
        
        new_columns = [
            ('work_mode', 'VARCHAR(50)'),
            ('salary_band', 'VARCHAR(50)'),
            ('job_category', 'VARCHAR(100)'),
        ]
        
        for col_name, col_type in new_columns:
            if col_name not in existing_cols:
                try:
                    sql = f"ALTER TABLE jobs ADD COLUMN {col_name} {col_type}"
                    conn.execute(text(sql))
                    conn.commit()
                    logger.info(f"✓ Added column: {col_name}")
                except Exception as e:
                    logger.warning(f"Could not add {col_name}: {e}")
                    conn.rollback()
        
        conn.close()



def _load_raw_jobs(session, raw_records: List[Dict[str, any]]) -> None:
    """Persist raw extraction data for audit and replay."""
    if not raw_records:
        return

    existing_raw_ids = {r.external_id for r in session.query(RawJob.external_id).all()}
    batch = []
    for raw in raw_records:
        external_id = raw.get("external_id")
        if not external_id or external_id in existing_raw_ids:
            continue

        payload = json.dumps(raw, default=str, sort_keys=True)
        record_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        batch.append(
            RawJob(
                external_id=external_id,
                source=raw.get("source", "unknown"),
                payload=payload,
                record_hash=record_hash,
            )
        )

        if len(batch) >= BATCH_SIZE:
            session.add_all(batch)
            session.flush()
            batch = []

    if batch:
        session.add_all(batch)
        session.flush()

    logger.info("Raw records persisted: %s", len(raw_records))


def _load_skills(session, skills_df: pd.DataFrame) -> Dict[str, int]:
    """Load skills into the skills table, return name->id mapping."""
    skill_map = {}
    if skills_df.empty:
        return skill_map

    existing = {s.name: s.id for s in session.query(Skill).all()}
    new_count = 0
    batch = []

    for _, row in skills_df.iterrows():
        name = row["name"]
        if name in existing:
            skill_map[name] = existing[name]
            continue

        batch.append(Skill(name=name, category=row.get("category", "Other")))
        new_count += 1

        if len(batch) >= BATCH_SIZE:
            session.add_all(batch)
            session.flush()
            for s in batch:
                existing[s.name] = s.id
                skill_map[s.name] = s.id
            batch = []

    if batch:
        session.add_all(batch)
        session.flush()
        for s in batch:
            existing[s.name] = s.id
            skill_map[s.name] = s.id

    logger.info("Skills: %s new, %s existing, %s total", new_count, len(existing) - new_count, len(existing))
    return skill_map


def _load_jobs(session, jobs_df: pd.DataFrame) -> tuple[Dict[str, int], int, int]:
    """Load jobs incrementally, updating changed records and inserting new rows.

    Returns:
      - job_map: external_id -> job id mapping
      - new_count: number of newly inserted jobs
      - updated_count: number of existing jobs updated
    """
    if jobs_df.empty:
        return {}

    existing_jobs = {j.external_id: j for j in session.query(Job).all()}
    job_map = {}
    batch = []
    new_count = 0
    updated_count = 0

    for _, row in jobs_df.iterrows():
        ext_id = row["external_id"]
        if ext_id in existing_jobs:
            job = existing_jobs[ext_id]
            updated = False
            for col in [
                "title", "company", "location", "salary_min", "salary_max",
                "salary_currency", "experience_level", "work_mode", "salary_band",
                "job_category", "description", "posting_date", "source", "url",
            ]:
                value = row.get(col)
                if getattr(job, col) != value:
                    setattr(job, col, value)
                    updated = True
            if updated:
                session.add(job)
                updated_count += 1
            job_map[ext_id] = job.id
            continue

        batch.append(
            Job(
                external_id=ext_id,
                title=row.get("title"),
                company=row.get("company"),
                location=row.get("location"),
                salary_min=row.get("salary_min"),
                salary_max=row.get("salary_max"),
                salary_currency=row.get("salary_currency", "USD"),
                experience_level=row.get("experience_level"),
                work_mode=row.get("work_mode"),
                salary_band=row.get("salary_band"),
                job_category=row.get("job_category"),
                description=row.get("description"),
                posting_date=row.get("posting_date"),
                source=row.get("source"),
                url=row.get("url"),
            )
        )
        new_count += 1

        if len(batch) >= BATCH_SIZE:
            session.add_all(batch)
            session.flush()
            for j in batch:
                job_map[j.external_id] = j.id
            batch = []

    if batch:
        session.add_all(batch)
        session.flush()
        for j in batch:
            job_map[j.external_id] = j.id

    logger.info("Jobs processed: %s new, %s updated, %s total", new_count, updated_count, len(job_map))
    return job_map, new_count, updated_count


def _load_job_skills(session, job_skills_df: pd.DataFrame, job_map: Dict[str, int], skill_map: Dict[str, int]) -> None:
    """Load job-skill mappings, resolving foreign keys."""
    if job_skills_df.empty:
        return

    existing = {(js.job_id, js.skill_id) for js in session.query(JobSkill.job_id, JobSkill.skill_id).all()}
    batch = []
    new_count = 0

    for _, row in job_skills_df.iterrows():
        job_id = job_map.get(row["job_external_id"])
        skill_id = skill_map.get(row["skill_name"])
        if not job_id or not skill_id or (job_id, skill_id) in existing:
            continue

        batch.append(JobSkill(job_id=job_id, skill_id=skill_id))
        existing.add((job_id, skill_id))
        new_count += 1

        if len(batch) >= BATCH_SIZE:
            session.add_all(batch)
            session.flush()
            batch = []

    if batch:
        session.add_all(batch)

    logger.info("Job-Skill mappings persisted: %s new", new_count)


def _archive_old_jobs(session) -> None:
    """Archive historical rows older than the configured retention window."""
    if Config.DATA_RETENTION_DAYS <= 0:
        return

    cutoff = datetime.utcnow() - timedelta(days=Config.DATA_RETENTION_DAYS)
    archived_ids = {a.external_id for a in session.query(JobArchive.external_id).all()}
    old_jobs = session.query(Job).filter(Job.posting_date != None, Job.posting_date < cutoff).all()
    if not old_jobs:
        return

    archive_batch = []
    archived_total = 0
    for job in old_jobs:
        if job.external_id in archived_ids:
            continue
        archive_batch.append(
            JobArchive(
                external_id=job.external_id,
                title=job.title,
                company=job.company,
                location=job.location,
                salary_min=job.salary_min,
                salary_max=job.salary_max,
                salary_currency=job.salary_currency,
                experience_level=job.experience_level,
                description=job.description,
                posting_date=job.posting_date,
                source=job.source,
                url=job.url,
            )
        )
        if len(archive_batch) >= BATCH_SIZE:
            session.add_all(archive_batch)
            session.flush()
            archived_total += len(archive_batch)
            archive_batch = []

    if archive_batch:
        session.add_all(archive_batch)
        session.flush()
        archived_total += len(archive_batch)

    logger.info("Archived %s historical jobs older than %s days", archived_total, Config.DATA_RETENTION_DAYS)


def load(transformed_data: Dict[str, pd.DataFrame], raw_data: Optional[List[Dict[str, any]]] = None) -> int:
    """
    Main load function. Accepts output from transform() and loads
    everything into SQLite. Returns number of new jobs loaded.
    """
    logger.info("=" * 60)
    logger.info("LOADING PHASE STARTED")
    logger.info("=" * 60)

    engine = get_engine()
    _ensure_tables(engine)
    session = get_session()

    run = PipelineRun(started_at=datetime.utcnow(), status="running")
    session.add(run)
    session.commit()

    try:
        jobs_df = transformed_data.get("jobs", pd.DataFrame())
        skills_df = transformed_data.get("skills", pd.DataFrame())
        job_skills_df = transformed_data.get("job_skills", pd.DataFrame())

        run.records_extracted = len(jobs_df)
        session.add(run)

        if raw_data:
            _load_raw_jobs(session, raw_data)

        skill_map = _load_skills(session, skills_df)
        job_map, new_job_count, updated_job_count = _load_jobs(session, jobs_df)
        _load_job_skills(session, job_skills_df, job_map, skill_map)
        _archive_old_jobs(session)

        run.status = "success"
        run.records_loaded = new_job_count + updated_job_count
        run.finished_at = datetime.utcnow()
        session.add(run)
        session.commit()

        logger.info("Loading complete: %s jobs updated/inserted (%s new, %s updated)", run.records_loaded, new_job_count, updated_job_count)
        logger.info("=" * 60)
        return run.records_loaded

    except SQLAlchemyError as exc:
        session.rollback()
        run.status = "failed"
        run.error_message = str(exc)
        run.finished_at = datetime.utcnow()
        session.add(run)
        session.commit()
        logger.error("Loading failed: %s", exc)
        raise
    finally:
        session.close()


if __name__ == "__main__":
    from src.extract import extract
    from src.transform import transform
    raw = extract()
    transformed = transform(raw)
    count = load(transformed)
    print(f"\nLoaded {count} jobs into database")
