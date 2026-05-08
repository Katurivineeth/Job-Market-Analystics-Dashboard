-- ============================================================
-- init_db.sql - Database Schema Reference (SQLite)
-- ============================================================
-- This file is for documentation. Tables are auto-created
-- by SQLAlchemy ORM models in src/models.py.
-- ============================================================

-- Enable foreign key enforcement (SQLite specific)
PRAGMA foreign_keys = ON;

-- Fact Table: Job postings
CREATE TABLE IF NOT EXISTS jobs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    external_id     VARCHAR(255) NOT NULL UNIQUE,
    title           VARCHAR(512) NOT NULL,
    company         VARCHAR(512),
    location        VARCHAR(512),
    salary_min      REAL,
    salary_max      REAL,
    salary_currency VARCHAR(10)  DEFAULT 'USD',
    experience_level VARCHAR(50),
    work_mode       VARCHAR(50),
    salary_band     VARCHAR(50),
    job_category    VARCHAR(100),
    description     TEXT,
    posting_date    DATETIME,
    source          VARCHAR(100) DEFAULT 'adzuna',
    url             TEXT,
    created_at      DATETIME     DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME     DEFAULT CURRENT_TIMESTAMP
);

-- Dimension Table: Skills master list
CREATE TABLE IF NOT EXISTS skills (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    name     VARCHAR(255) NOT NULL UNIQUE,
    category VARCHAR(100)
);

-- Mapping Table: Jobs <-> Skills (many-to-many)
CREATE TABLE IF NOT EXISTS job_skills (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id   INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    skill_id INTEGER NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    UNIQUE(job_id, skill_id)
);

-- Raw extraction audit table
CREATE TABLE IF NOT EXISTS raw_jobs (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    external_id  VARCHAR(255) NOT NULL,
    source       VARCHAR(100) DEFAULT 'unknown',
    payload      TEXT NOT NULL,
    record_hash  VARCHAR(64) NOT NULL,
    extracted_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(external_id)
);

-- Archive table for historical job snapshots
CREATE TABLE IF NOT EXISTS job_archive (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    external_id     VARCHAR(255) NOT NULL,
    title           VARCHAR(512) NOT NULL,
    company         VARCHAR(512),
    location        VARCHAR(512),
    salary_min      REAL,
    salary_max      REAL,
    salary_currency VARCHAR(10) DEFAULT 'USD',
    experience_level VARCHAR(50),
    description     TEXT,
    posting_date    DATETIME,
    source          VARCHAR(100) DEFAULT 'adzuna',
    url             TEXT,
    archived_at     DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(external_id)
);

-- Metadata Table: Pipeline run history
CREATE TABLE IF NOT EXISTS pipeline_runs (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at        DATETIME DEFAULT CURRENT_TIMESTAMP,
    finished_at       DATETIME,
    status            VARCHAR(50) DEFAULT 'running',
    records_extracted INTEGER DEFAULT 0,
    records_loaded    INTEGER DEFAULT 0,
    error_message     TEXT
);

-- ── Performance Indexes ─────────────────────────────────────
CREATE INDEX IF NOT EXISTS ix_jobs_external_id      ON jobs(external_id);
CREATE INDEX IF NOT EXISTS ix_jobs_location         ON jobs(location);
CREATE INDEX IF NOT EXISTS ix_jobs_posting_date     ON jobs(posting_date);
CREATE INDEX IF NOT EXISTS ix_jobs_experience_level ON jobs(experience_level);
CREATE INDEX IF NOT EXISTS ix_jobs_company          ON jobs(company);
CREATE INDEX IF NOT EXISTS ix_jobs_work_mode        ON jobs(work_mode);
CREATE INDEX IF NOT EXISTS ix_skills_name           ON skills(name);
CREATE INDEX IF NOT EXISTS ix_job_skills_job_id     ON job_skills(job_id);
CREATE INDEX IF NOT EXISTS ix_job_skills_skill_id   ON job_skills(skill_id);
CREATE INDEX IF NOT EXISTS ix_raw_jobs_external_id  ON raw_jobs(external_id);
CREATE INDEX IF NOT EXISTS ix_job_archive_posting_date ON job_archive(posting_date);
