"""
extract.py - Data Extraction Layer
====================================
Fetches job data from Indian Jobs API (jobs.indianapi.in)
or generates mock data in demo mode.
Features: retry with exponential backoff, rate-limit handling, logging.
"""
import time, random, hashlib
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Set
import requests
from src.utils import Config, get_logger

logger = get_logger("extract")
MAX_RETRIES = 5


def _request_with_retry(url: str, headers: dict, params: dict) -> Optional[dict]:
    """Make a GET request with exponential backoff and jitter."""
    backoff = 1
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            logger.info(f"Request attempt {attempt}/{MAX_RETRIES}: {url}")
            resp = requests.get(url, headers=headers, params=params, timeout=30)
            if resp.status_code == 200:
                logger.info(f"Success (HTTP 200) on attempt {attempt}")
                return resp.json()
            elif resp.status_code == 429:
                wait = int(resp.headers.get("Retry-After", backoff))
                logger.warning(f"Rate limited (429). Sleeping {wait}s")
                time.sleep(wait)
            elif resp.status_code == 401:
                logger.error("Authentication failed (401). Check your API_KEY in .env")
                return None
            elif 500 <= resp.status_code < 600:
                logger.warning(f"Server error ({resp.status_code})")
            else:
                logger.error(f"HTTP {resp.status_code}: {resp.text[:300]}")
                return None
        except requests.exceptions.RequestException as e:
            logger.error(f"Request failed: {e}")
        sleep_time = backoff + random.uniform(0, backoff * 0.5)
        logger.info(f"Backing off {sleep_time:.1f}s")
        time.sleep(sleep_time)
        backoff *= 2
    logger.error(f"All retries exhausted for {url}")
    return None


def extract_from_api() -> List[Dict[str, Any]]:
    """
    Fetch job listings from Indian Jobs API.
    Endpoint: GET /jobs?limit=N
    Auth: X-Api-Key header
    """
    all_jobs = []
    headers = {"X-Api-Key": Config.API_KEY}
    url = f"{Config.API_BASE_URL}/jobs"

    for page in range(1, Config.API_MAX_PAGES + 1):
        params = {"limit": Config.API_RESULTS_LIMIT}

        data = _request_with_retry(url, headers, params)
        if data is None:
            logger.warning(f"Stopping at page {page} due to failed request")
            break

        # The API may return a list directly or a dict with a results key
        if isinstance(data, list):
            results = data
        elif isinstance(data, dict):
            results = data.get("jobs", data.get("results", data.get("data", [])))
            if isinstance(results, list):
                pass
            else:
                results = [data]  # single result
        else:
            logger.warning(f"Unexpected response type: {type(data)}")
            break

        if not results:
            logger.info(f"No more results at page {page}. Stopping.")
            break

        for raw in results:
            # Extract skills from various possible fields
            raw_skills = []
            skills_text = raw.get("education_and_skills", "") or raw.get("skills", "") or ""
            if isinstance(skills_text, list):
                raw_skills = skills_text
            elif isinstance(skills_text, str) and skills_text:
                raw_skills = [s.strip() for s in skills_text.replace(";", ",").split(",") if s.strip()]

            # Parse salary if available
            salary_str = raw.get("salary", "") or ""
            salary_min, salary_max = _parse_salary(salary_str)

            external_id = raw.get("id") or hashlib.md5(
                f"{raw.get('title','')}-{raw.get('company','')}-{page}".encode()
            ).hexdigest()[:16]

            # Build normalized job record
            job = {
                "external_id": str(external_id),
                "title": (raw.get("title") or raw.get("job_title") or "Unknown").strip(),
                "company": (raw.get("company") or "Unknown").strip(),
                "location": (raw.get("location") or "India").strip(),
                "salary_min": salary_min,
                "salary_max": salary_max,
                "salary_currency": "INR",
                "description": (raw.get("job_description") or raw.get("description")
                               or raw.get("role_and_responsibility") or ""),
                "posting_date": raw.get("posted_date") or raw.get("date") or datetime.now().isoformat(),
                "source": "indianapi",
                "url": raw.get("url") or raw.get("apply_link") or "",
                "raw_skills": raw_skills,
                "experience_raw": raw.get("experience") or "",
                "job_type": raw.get("job_type") or "",
            }
            all_jobs.append(job)

        logger.info(f"Page {page}: fetched {len(results)} jobs (total: {len(all_jobs)})")

        # If we got fewer results than limit, no more pages
        if len(results) < Config.API_RESULTS_LIMIT:
            break
        time.sleep(0.5)  # polite delay

    logger.info(f"Extraction complete. Total raw jobs: {len(all_jobs)}")
    return all_jobs


def _parse_salary(salary_str: str):
    """Parse salary string into min/max floats. Returns (min, max) or (None, None)."""
    if not salary_str:
        return None, None
    import re
    # Remove currency symbols, commas, whitespace
    cleaned = re.sub(r"[^\d.\-\s]", "", salary_str.replace(",", ""))
    numbers = re.findall(r"\d+\.?\d*", cleaned)
    if len(numbers) >= 2:
        return float(numbers[0]), float(numbers[1])
    elif len(numbers) == 1:
        val = float(numbers[0])
        return val, val * 1.2
    return None, None


# -- Mock Data (Demo Mode) ------------------------------------------------
TITLES = ["Senior Data Engineer","Data Scientist","ML Engineer","Backend Developer",
    "Full Stack Developer","Frontend Developer","DevOps Engineer","Cloud Architect",
    "Data Analyst","Software Engineer","SRE","MLOps Engineer","BI Analyst",
    "DBA","Platform Engineer","Security Engineer","QA Engineer","Mobile Developer",
    "AI Researcher","Technical Lead","Solutions Architect","Python Developer",
    "Java Developer","React Developer","Node.js Developer","ETL Developer",
    "Analytics Engineer","Junior Data Analyst","Junior Developer","Junior DevOps Engineer",
    "Mid-Level Python Dev","Mid-Level Data Engineer","Senior Cloud Engineer",
    "Lead Data Scientist","Principal Engineer","Staff Engineer","Product Manager"]

COMPANIES = ["Google","Microsoft","Amazon","Meta","Apple","Netflix","Spotify","Uber",
    "Airbnb","Stripe","Snowflake","Databricks","Salesforce","Adobe","Oracle","IBM",
    "NVIDIA","Tesla","LinkedIn","GitHub","Atlassian","Shopify","Palantir","Confluent",
    "HashiCorp","Datadog","MongoDB","Cloudflare","Twilio","Zoom","Figma","Canva","Vercel",
    "TCS","Infosys","Wipro","HCL","Tech Mahindra","Flipkart","Paytm","Swiggy","Zomato"]

LOCATIONS = ["Bangalore, India","Hyderabad, India","Mumbai, India","Pune, India",
    "Chennai, India","Delhi NCR, India","Gurgaon, India","Noida, India",
    "Kolkata, India","Ahmedabad, India","Jaipur, India","Kochi, India",
    "Remote","Hybrid - Bangalore","Hybrid - Mumbai",
    "New York, NY","San Francisco, CA","Seattle, WA","London, UK"]

SKILLS = ["Python","SQL","Java","JavaScript","TypeScript","Go","Rust","C++","R","Scala",
    "Pandas","NumPy","Scikit-learn","TensorFlow","PyTorch","Spark","Hadoop","Kafka",
    "Airflow","dbt","AWS","Azure","GCP","Docker","Kubernetes","Terraform",
    "PostgreSQL","MySQL","MongoDB","Redis","Elasticsearch","Snowflake","BigQuery",
    "Redshift","Databricks","React","Angular","Vue.js","Node.js","Django","Flask",
    "FastAPI","Git","CI/CD","Jenkins","Tableau","Power BI","Looker","Excel",
    "Linux","Bash","Machine Learning","Deep Learning","NLP","Computer Vision",
    "MLOps","Data Modeling","ETL","Data Warehousing","Agile","Communication"]

def _mock_job(i: int) -> Dict[str, Any]:
    random.seed(i + int(datetime.now().timestamp()) % 10000)
    title = random.choice(TITLES)
    company = random.choice(COMPANIES)
    base = random.randint(400000, 800000)  # INR
    if any(k in title.lower() for k in ["senior","lead","principal","staff","manager"]):
        base = random.randint(1500000, 4000000)
    elif any(k in title.lower() for k in ["mid","scientist","ml","architect"]):
        base = random.randint(1000000, 2500000)
    elif "junior" in title.lower():
        base = random.randint(300000, 700000)
    skills = random.sample(SKILLS, random.randint(3, 8))
    days_ago = random.randint(0, 90)
    ext_id = hashlib.md5(f"{title}-{company}-{i}".encode()).hexdigest()[:16]
    return {
        "external_id": ext_id, "title": title, "company": company,
        "location": random.choice(LOCATIONS),
        "salary_min": float(base), "salary_max": float(int(base * random.uniform(1.1, 1.4))),
        "salary_currency": "INR",
        "description": f"Join {company} as a {title}. Skills: {', '.join(skills)}.",
        "posting_date": (datetime.now() - timedelta(days=days_ago)).isoformat(),
        "source": "mock_generator", "url": f"https://example.com/jobs/{ext_id}",
        "raw_skills": skills,
    }

def generate_mock_data(n: int = 250) -> List[Dict[str, Any]]:
    logger.info(f"Demo mode: generating {n} mock job postings...")
    return [_mock_job(i) for i in range(n)]


def extract(existing_external_ids: Optional[Set[str]] = None) -> List[Dict[str, Any]]:
    """Main extraction function. Uses Indian Jobs API or mock data."""
    logger.info("=" * 60)
    logger.info("EXTRACTION PHASE STARTED")
    logger.info("=" * 60)
    if Config.is_demo_mode():
        logger.info("Running in DEMO mode (no API key)")
        data = generate_mock_data(250)
    else:
        logger.info(f"Fetching from Indian Jobs API: {Config.API_BASE_URL}")
        data = extract_from_api()
        if not data:
            logger.warning("API returned no data. Falling back to mock data.")
            data = generate_mock_data(250)

    if existing_external_ids:
        before = len(data)
        data = [job for job in data if job.get("external_id") not in existing_external_ids]
        logger.info("Filtered %s already loaded jobs. %s new jobs remain.", before - len(data), len(data))

    logger.info(f"Extraction complete: {len(data)} raw records")
    return data


if __name__ == "__main__":
    jobs = extract()
    print(f"\nExtracted {len(jobs)} jobs. First 3:")
    for j in jobs[:3]:
        print(f"  {j['title']} @ {j['company']} ({j['location']})")
