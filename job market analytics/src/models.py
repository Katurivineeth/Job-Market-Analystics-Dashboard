"""
models.py - SQLAlchemy ORM Models
==================================
Defines the normalised relational schema:
  • jobs        – fact table of job postings
  • skills      – dimension table of unique skill names
  • job_skills  – many-to-many mapping between jobs and skills
"""

from datetime import datetime

from sqlalchemy import (
    Column, Integer, String, Float, Text, DateTime,
    ForeignKey, UniqueConstraint, Index, event, text,
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class Job(Base):
    """Fact table – one row per unique job posting."""
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    external_id = Column(String(255), unique=True, nullable=False, index=True)
    title = Column(String(512), nullable=False)
    company = Column(String(512))
    location = Column(String(512))
    salary_min = Column(Float)
    salary_max = Column(Float)
    salary_currency = Column(String(10), default="USD")
    experience_level = Column(String(50))          # Junior / Mid / Senior
    work_mode = Column(String(50))                 # Remote / Onsite / Hybrid
    salary_band = Column(String(50))               # Entry / Mid / Senior / Executive
    job_category = Column(String(100))             # Backend / Frontend / Data / etc.
    description = Column(Text)
    posting_date = Column(DateTime)
    source = Column(String(100), default="adzuna")
    url = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    skills = relationship("JobSkill", back_populates="job", cascade="all, delete-orphan")

    # Indexes for analytics queries
    __table_args__ = (
        Index("ix_jobs_location", "location"),
        Index("ix_jobs_posting_date", "posting_date"),
        Index("ix_jobs_experience_level", "experience_level"),
        Index("ix_jobs_company", "company"),
    )

    def __repr__(self):
        return f"<Job(id={self.id}, title='{self.title}', company='{self.company}')>"


class Skill(Base):
    """Dimension table – master list of normalised skills."""
    __tablename__ = "skills"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), unique=True, nullable=False, index=True)
    category = Column(String(100))  # Data, Backend, Frontend, DevOps, Cloud, Soft Skills, etc.

    jobs = relationship("JobSkill", back_populates="skill")

    def __repr__(self):
        return f"<Skill(id={self.id}, name='{self.name}', category='{self.category}')>"


class JobSkill(Base):
    """Many-to-many mapping table between jobs and skills."""
    __tablename__ = "job_skills"

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    skill_id = Column(Integer, ForeignKey("skills.id", ondelete="CASCADE"), nullable=False)

    job = relationship("Job", back_populates="skills")
    skill = relationship("Skill", back_populates="jobs")

    __table_args__ = (
        UniqueConstraint("job_id", "skill_id", name="uq_job_skill"),
        Index("ix_job_skills_job_id", "job_id"),
        Index("ix_job_skills_skill_id", "skill_id"),
    )


class RawJob(Base):
    """Raw extraction table for historical audit and replay."""
    __tablename__ = "raw_jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    external_id = Column(String(255), nullable=False, index=True)
    source = Column(String(100), default="unknown")
    payload = Column(Text, nullable=False)
    record_hash = Column(String(64), nullable=False, index=True)
    extracted_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("external_id", name="uq_raw_job_external_id"),
    )


class JobArchive(Base):
    """Archive table for older job postings and historical snapshots."""
    __tablename__ = "job_archive"

    id = Column(Integer, primary_key=True, autoincrement=True)
    external_id = Column(String(255), nullable=False, index=True)
    title = Column(String(512), nullable=False)
    company = Column(String(512))
    location = Column(String(512))
    salary_min = Column(Float)
    salary_max = Column(Float)
    salary_currency = Column(String(10), default="USD")
    experience_level = Column(String(50))
    description = Column(Text)
    posting_date = Column(DateTime)
    source = Column(String(100), default="adzuna")
    url = Column(Text)
    archived_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("external_id", name="uq_job_archive_external_id"),
        Index("ix_job_archive_posting_date", "posting_date"),
    )


class PipelineRun(Base):
    """Metadata table tracking every pipeline execution."""
    __tablename__ = "pipeline_runs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    started_at = Column(DateTime, default=datetime.utcnow)
    finished_at = Column(DateTime)
    status = Column(String(50), default="running")   # running / success / failed
    records_extracted = Column(Integer, default=0)
    records_loaded = Column(Integer, default=0)
    error_message = Column(Text)


def init_db(engine):
    """Create all tables if they don't exist and enable FK support."""
    # Enable SQLite foreign key enforcement via engine-level event
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_conn, connection_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
