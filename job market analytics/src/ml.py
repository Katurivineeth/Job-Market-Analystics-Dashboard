"""
ml.py - Forecasting and Salary Prediction
=========================================
Provides lightweight analytics functions for forecast and salary prediction.
"""

from datetime import datetime
from typing import Dict, Any, List

import pandas as pd
from src.utils import get_logger

logger = get_logger("ml")


def _linear_trend(series: pd.Series, periods: int = 3) -> List[Dict[str, Any]]:
    if series.empty or len(series) < 2:
        return []

    x = list(range(len(series)))
    y = series.tolist()
    x_mean = sum(x) / len(x)
    y_mean = sum(y) / len(y)
    denom = sum((xi - x_mean) ** 2 for xi in x)
    if denom == 0:
        return []
    slope = sum((xi - x_mean) * (yi - y_mean) for xi, yi in zip(x, y)) / denom
    intercept = y_mean - slope * x_mean
    forecast = []
    for offset in range(1, periods + 1):
        predicted = intercept + slope * (len(x) + offset - 1)
        forecast.append({"period_offset": offset, "predicted_value": max(predicted, 0)})
    return forecast


def build_job_trend_forecast(df: pd.DataFrame, periods: int = 3) -> Dict[str, Any]:
    if df.empty or "posting_date" not in df.columns:
        return {"history": [], "forecast": []}

    df = df.copy()
    df["posting_date"] = pd.to_datetime(df["posting_date"], errors="coerce")
    df = df[df["posting_date"].notna()]
    if df.empty:
        return {"history": [], "forecast": []}

    monthly = (
        df.groupby(pd.Grouper(key="posting_date", freq="M"))
        .size()
        .reset_index(name="count")
        .sort_values("posting_date")
    )
    monthly["month"] = monthly["posting_date"].dt.strftime("%Y-%m")
    history = monthly[["month", "count"]].to_dict(orient="records")
    forecast = _linear_trend(monthly["count"], periods)
    return {"history": history, "forecast": forecast}


def build_salary_experience_summary(df: pd.DataFrame) -> Dict[str, float]:
    if df.empty or "experience_level" not in df.columns:
        return {}
    summary = (
        df[df["salary_min"].notna()]
        .groupby("experience_level")["salary_min"]
        .mean()
        .round(2)
        .to_dict()
    )
    return {k: float(v) for k, v in summary.items()}


def build_skill_demand_growth(df: pd.DataFrame, window_days: int = 30) -> Dict[str, Any]:
    if df.empty or "posting_date" not in df.columns:
        return {"top_gainers": [], "top_losers": []}

    df = df.copy()
    df["posting_date"] = pd.to_datetime(df["posting_date"], errors="coerce")
    now = datetime.utcnow()
    recent_cutoff = now - pd.Timedelta(days=window_days)
    prior_cutoff = now - pd.Timedelta(days=window_days * 2)

    recent = df[df["posting_date"] >= recent_cutoff]
    prior = df[(df["posting_date"] >= prior_cutoff) & (df["posting_date"] < recent_cutoff)]

    if recent.empty or prior.empty:
        return {"top_gainers": [], "top_losers": []}

    recent_counts = recent["raw_skills"].explode().value_counts()
    prior_counts = prior["raw_skills"].explode().value_counts()
    skills = set(recent_counts.index).union(prior_counts.index)
    changes = []
    for skill in skills:
        current = int(recent_counts.get(skill, 0))
        previous = int(prior_counts.get(skill, 0))
        delta = current - previous
        changes.append({"skill": skill, "current": current, "previous": previous, "delta": delta})

    changes.sort(key=lambda x: x["delta"], reverse=True)
    return {
        "top_gainers": changes[:10],
        "top_losers": changes[-10:],
    }
