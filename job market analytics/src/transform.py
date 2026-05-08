"""
transform.py - Data Transformation Layer
==========================================
Cleans, normalises, and enriches raw job data using Pandas.
Features:
  • Missing value handling
  • Duplicate removal
  • Salary normalisation
  • Skill extraction & categorisation
  • Experience level derivation
  • Schema validation
"""
import re
from typing import List, Dict, Any
import pandas as pd
from src.utils import get_logger

logger = get_logger("transform")

# ── Skill Categories ─────────────────────────────────────────────────────────
SKILL_CATEGORIES = {
    "Data": ["Python","SQL","R","Pandas","NumPy","Spark","Hadoop","Kafka",
             "dbt","Airflow","Snowflake","BigQuery","Redshift","Databricks",
             "ETL","Data Modeling","Data Warehousing","Excel"],
    "Machine Learning": ["Scikit-learn","TensorFlow","PyTorch","Keras",
             "Machine Learning","Deep Learning","NLP","Computer Vision","MLOps"],
    "Backend": ["Java","Go","Rust","C++","Scala","Ruby","PHP","Django",
             "Flask","FastAPI","Node.js","PostgreSQL","MySQL","MongoDB",
             "Redis","Elasticsearch","Cassandra"],
    "Frontend": ["JavaScript","TypeScript","React","Angular","Vue.js"],
    "DevOps": ["Docker","Kubernetes","Terraform","Jenkins","CI/CD",
             "GitHub Actions","Linux","Bash","Git"],
    "Cloud": ["AWS","Azure","GCP"],
    "Analytics": ["Tableau","Power BI","Looker"],
    "Soft Skills": ["Agile","Scrum","Communication","Leadership","Problem Solving"],
}

# Build reverse map: skill_name -> category
_SKILL_TO_CATEGORY = {}
for cat, skills in SKILL_CATEGORIES.items():
    for s in skills:
        _SKILL_TO_CATEGORY[s.lower()] = cat

# ── Known skills for extraction from descriptions ────────────────────────────
ALL_KNOWN_SKILLS = set()
for skills in SKILL_CATEGORIES.values():
    ALL_KNOWN_SKILLS.update(s.lower() for s in skills)


def _derive_experience_level(title: str) -> str:
    """Derive experience level from the job title."""
    t = title.lower()
    if any(k in t for k in ["junior", "jr", "entry", "intern", "graduate", "trainee"]):
        return "Junior"
    if any(k in t for k in ["senior", "sr", "lead", "principal", "staff",
                             "director", "head", "vp", "chief", "manager"]):
        return "Senior"
    return "Mid"


def _normalise_salary(val: Any) -> float:
    """Convert salary to a clean float, handling strings and None."""
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str):
        cleaned = re.sub(r"[^\d.]", "", val)
        return float(cleaned) if cleaned else None
    return None


def _derive_salary_band(salary_min: float, salary_max: float) -> str:
    """Classify the salary band for analytics."""
    if salary_min is None and salary_max is None:
        return "Unknown"
    salary = salary_min if salary_min is not None else salary_max
    if salary < 700000:
        return "Entry"
    if salary < 1600000:
        return "Mid"
    return "Senior"


def _classify_work_mode(location: str = "", job_type: str = "", description: str = "") -> str:
    """Infer remote/hybrid/on-site work mode from location, job type, or description."""
    text = " ".join([str(location or ""), str(job_type or ""), str(description or "")]).lower()
    if not text.strip():
        return "Unknown"

    if any(term in text for term in ["remote", "work from home", "wfh"]):
        return "Remote"
    if "hybrid" in text:
        return "Hybrid"
    if any(term in text for term in ["onsite", "on-site", "in office", "office-based"]):
        return "Onsite"
    if location and location.strip():
        return "Onsite"
    return "Unknown"


def _derive_job_category(title: str, description: str) -> str:
    """Derive a broad job category from title or description."""
    text = " ".join([str(title), str(description)]).lower()
    if any(term in text for term in ["data engineer", "data scientist", "analytics", "etl", "warehouse"]):
        return "Data"
    if any(term in text for term in ["ml", "machine learning", "deep learning", "ai"]):
        return "Machine Learning"
    if any(term in text for term in ["backend", "java", "node", "python", "c++", "golang"]):
        return "Backend"
    if any(term in text for term in ["frontend", "react", "angular", "vue", "javascript", "typescript"]):
        return "Frontend"
    if any(term in text for term in ["devops", "kubernetes", "docker", "terraform", "cloud"]):
        return "DevOps"
    return "General"


def _extract_skills_from_text(text: str) -> List[str]:
    """Extract known skill names from free-text description."""
    if not text:
        return []
    text_lower = text.lower()
    found = []
    for skill_name in ALL_KNOWN_SKILLS:
        # Use word boundary matching to avoid partial matches
        pattern = r'\b' + re.escape(skill_name) + r'\b'
        if re.search(pattern, text_lower):
            # Return the properly-cased version
            for cat_skills in SKILL_CATEGORIES.values():
                for s in cat_skills:
                    if s.lower() == skill_name:
                        found.append(s)
                        break
    return list(set(found))


def _categorise_skill(skill_name: str) -> str:
    """Return the category for a skill, or 'Other'."""
    return _SKILL_TO_CATEGORY.get(skill_name.lower(), "Other")


def transform(raw_data: List[Dict[str, Any]]) -> Dict[str, pd.DataFrame]:
    """
    Main transformation function.
    Takes raw job dicts, returns cleaned DataFrames ready for loading:
      - 'jobs': cleaned job postings
      - 'skills': unique skills with categories
      - 'job_skills': mapping of job external_id -> skill name
    """
    logger.info("=" * 60)
    logger.info("TRANSFORMATION PHASE STARTED")
    logger.info("=" * 60)

    if not raw_data:
        logger.warning("No data to transform!")
        return {"jobs": pd.DataFrame(), "skills": pd.DataFrame(), "job_skills": pd.DataFrame()}

    df = pd.DataFrame(raw_data)
    initial_count = len(df)
    logger.info(f"Input records: {initial_count}")

    # ── 1. Remove exact duplicates by external_id ────────────────────────
    df.drop_duplicates(subset=["external_id"], keep="first", inplace=True)
    dupes_removed = initial_count - len(df)
    if dupes_removed:
        logger.info(f"Removed {dupes_removed} duplicate records")

    # ── 2. Clean text fields ─────────────────────────────────────────────
    for col in ["title", "company", "location"]:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip()
            df[col] = df[col].replace(["", "None", "nan", "N/A"], pd.NA)

    # ── 3. Normalise salaries ────────────────────────────────────────────
    df["salary_min"] = df["salary_min"].apply(_normalise_salary)
    df["salary_max"] = df["salary_max"].apply(_normalise_salary)

    # Fill missing salary_max with salary_min * 1.2 where possible
    mask = df["salary_max"].isna() & df["salary_min"].notna()
    df.loc[mask, "salary_max"] = df.loc[mask, "salary_min"] * 1.2

    # Fill missing salary_min with salary_max * 0.8 where possible
    mask = df["salary_min"].isna() & df["salary_max"].notna()
    df.loc[mask, "salary_min"] = df.loc[mask, "salary_max"] * 0.8

    logger.info(f"Salary nulls: min={df['salary_min'].isna().sum()}, max={df['salary_max'].isna().sum()}")

    # ── 4. Parse posting_date ────────────────────────────────────────────
    df["posting_date"] = pd.to_datetime(df["posting_date"], errors="coerce")

    # ── 5. Derive experience level and analytical features ───────────────
    df["experience_level"] = df["title"].apply(
        lambda t: _derive_experience_level(t) if pd.notna(t) else "Mid"
    )
    df["work_mode"] = df.apply(
        lambda row: _classify_work_mode(
            row.get("location", ""),
            row.get("job_type", ""),
            row.get("description", ""),
        ), axis=1
    )
    df["salary_band"] = df.apply(
        lambda row: _derive_salary_band(row.get("salary_min"), row.get("salary_max")), axis=1
    )
    df["job_category"] = df.apply(
        lambda row: _derive_job_category(row.get("title", ""), row.get("description", "")), axis=1
    )
    logger.info(f"Experience levels: {df['experience_level'].value_counts().to_dict()}")
    logger.info(f"Salary bands: {df['salary_band'].value_counts().to_dict()}")
    logger.info(f"Work modes: {df['work_mode'].value_counts().to_dict()}")

    # ── 6. Extract skills ────────────────────────────────────────────────
    # Use pre-extracted skills if available (mock data), else parse from description
    job_skill_rows = []
    all_skills = set()

    for _, row in df.iterrows():
        if "raw_skills" in row and isinstance(row.get("raw_skills"), list):
            skills = row["raw_skills"]
        else:
            skills = _extract_skills_from_text(row.get("description", ""))

        for skill in skills:
            all_skills.add(skill)
            job_skill_rows.append({
                "job_external_id": row["external_id"],
                "skill_name": skill,
            })

    # Drop the raw_skills column if present
    if "raw_skills" in df.columns:
        df.drop(columns=["raw_skills"], inplace=True)

    # ── 7. Build skills DataFrame ────────────────────────────────────────
    skills_df = pd.DataFrame([
        {"name": s, "category": _categorise_skill(s)} for s in sorted(all_skills)
    ])
    logger.info(f"Unique skills found: {len(skills_df)}")

    # ── 8. Build job_skills mapping ──────────────────────────────────────
    job_skills_df = pd.DataFrame(job_skill_rows)
    if not job_skills_df.empty:
        job_skills_df.drop_duplicates(inplace=True)
    logger.info(f"Job-skill mappings: {len(job_skills_df)}")

    # ── 9. Schema validation ────────────────────────────────────────────
    required_cols = ["external_id", "title", "company", "location"]
    for col in required_cols:
        null_pct = df[col].isna().sum() / len(df) * 100
        if null_pct > 50:
            logger.warning(f"Column '{col}' has {null_pct:.1f}% nulls – exceeds threshold!")

    # ── 10. Select final columns ─────────────────────────────────────────
    jobs_cols = ["external_id","title","company","location","salary_min","salary_max",
                 "salary_currency","experience_level","work_mode","salary_band",
                 "job_category","description","posting_date","source","url"]
    jobs_df = df[[c for c in jobs_cols if c in df.columns]].copy()

    logger.info(f"Transformation complete: {len(jobs_df)} clean job records")
    logger.info("=" * 60)

    return {"jobs": jobs_df, "skills": skills_df, "job_skills": job_skills_df}


if __name__ == "__main__":
    from src.extract import extract
    raw = extract()
    result = transform(raw)
    for name, frame in result.items():
        print(f"\n{name}: {len(frame)} rows")
        print(frame.head())
