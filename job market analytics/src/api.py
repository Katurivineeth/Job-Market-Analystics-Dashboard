"""
api.py - REST API for Analytics Data
====================================
Serves analytics summaries, job records and pipeline status via FastAPI.
"""

from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from typing import Optional, List

import pandas as pd
from sqlalchemy import func
from sqlalchemy.orm import Session

from src.models import Job, Skill, JobSkill, PipelineRun
from src.utils import get_logger, get_session, Config
from src.pipeline import run_pipeline
from src.ml import build_job_trend_forecast, build_salary_experience_summary

logger = get_logger("api")
app = FastAPI(title="Job Market Analytics API", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_db():
    session = get_session()
    try:
        yield session
    finally:
        session.close()


def admin_required(token: str = Query(..., description="Admin token for protected operations")) -> bool:
    if token != Config.ADMIN_TOKEN:
        raise HTTPException(status_code=401, detail="Invalid admin token")
    return True


@app.get("/health")
def health() -> JSONResponse:
    return JSONResponse({"status": "ok", "environment": Config.ENVIRONMENT})


@app.get("/jobs")
def list_jobs(
    limit: int = 100,
    offset: int = 0,
    location: Optional[str] = None,
    experience_level: Optional[str] = None,
    company: Optional[str] = None,
    db: Session = Depends(get_db),
) -> List[dict]:
    query = db.query(Job)
    if location:
        query = query.filter(Job.location.ilike(f"%{location}%"))
    if experience_level:
        query = query.filter(Job.experience_level == experience_level)
    if company:
        query = query.filter(Job.company.ilike(f"%{company}%"))
    results = query.order_by(Job.posting_date.desc()).offset(offset).limit(limit).all()
    return [
        {
            "id": job.id,
            "external_id": job.external_id,
            "title": job.title,
            "company": job.company,
            "location": job.location,
            "salary_min": job.salary_min,
            "salary_max": job.salary_max,
            "experience_level": job.experience_level,
            "posting_date": job.posting_date.isoformat() if job.posting_date else None,
            "source": job.source,
            "url": job.url,
        }
        for job in results
    ]


@app.get("/analytics/summary")
def get_summary(db: Session = Depends(get_db)) -> dict:
    total_jobs = db.query(func.count(Job.id)).scalar() or 0
    unique_companies = db.query(func.count(func.distinct(Job.company))).scalar() or 0
    unique_locations = db.query(func.count(func.distinct(Job.location))).scalar() or 0
    latest_run = db.query(PipelineRun).order_by(PipelineRun.started_at.desc()).first()
    return {
        "total_jobs": total_jobs,
        "unique_companies": unique_companies,
        "unique_locations": unique_locations,
        "last_pipeline_run": latest_run.started_at.isoformat() if latest_run else None,
        "last_pipeline_status": latest_run.status if latest_run else None,
    }


@app.get("/analytics/companies")
def company_summary(limit: int = 20, db: Session = Depends(get_db)) -> List[dict]:
    results = (
        db.query(
            Job.company,
            func.count(Job.id).label("job_count"),
            func.avg(Job.salary_min).label("avg_salary"),
        )
        .group_by(Job.company)
        .order_by(func.count(Job.id).desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "company": row.company,
            "job_count": int(row.job_count or 0),
            "avg_salary": float(row.avg_salary or 0),
        }
        for row in results
    ]


@app.get("/analytics/forecast")
def analytics_forecast(db: Session = Depends(get_db)) -> dict:
    jobs = db.query(Job).order_by(Job.posting_date).all()
    if not jobs:
        return {"job_trend": {"history": [], "forecast": []}, "salary_experience": {}}

    jobs_df = pd.DataFrame([
        {
            "posting_date": job.posting_date,
            "salary_min": job.salary_min,
            "experience_level": job.experience_level,
        }
        for job in jobs
    ])
    return {
        "job_trend": build_job_trend_forecast(jobs_df),
        "salary_experience": build_salary_experience_summary(jobs_df),
    }


@app.get("/pipeline/runs")
def pipeline_runs(limit: int = 20, db: Session = Depends(get_db)) -> List[dict]:
    runs = db.query(PipelineRun).order_by(PipelineRun.started_at.desc()).limit(limit).all()
    return [
        {
            "id": run.id,
            "started_at": run.started_at.isoformat() if run.started_at else None,
            "finished_at": run.finished_at.isoformat() if run.finished_at else None,
            "status": run.status,
            "records_extracted": run.records_extracted,
            "records_loaded": run.records_loaded,
            "error_message": run.error_message,
        }
        for run in runs
    ]


@app.post("/pipeline/run")
def trigger_pipeline(admin: bool = Depends(admin_required)) -> dict:
    loaded = run_pipeline()
    return {"status": "triggered", "records_loaded": loaded}


@app.get("/skills")
def list_skills(limit: int = 100, db: Session = Depends(get_db)) -> List[dict]:
    skills = db.query(Skill).order_by(Skill.name).limit(limit).all()
    return [{"id": skill.id, "name": skill.name, "category": skill.category} for skill in skills]
