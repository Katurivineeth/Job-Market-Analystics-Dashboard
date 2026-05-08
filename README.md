# 📊 Job Market Analytics Pipeline & Dashboard

A production-grade data engineering project that implements a fully automated ETL (Extract, Transform, Load) platform for job market analytics, with incremental processing, observability, REST APIs, and a responsive dashboard.

---

## 🏗️ Architecture

```
job market analytics/
├── main_pipeline.py         # Central orchestrator and CLI controller
├── run_pipeline.py          # Compatibility entry point
├── requirements.txt         # Python dependencies
├── .env                     # Configuration (API keys, DB path)
├── .env.example             # Template for environment variables
├── Dockerfile               # Container deployment definition
├── dashboard/
│   ├── app.py               # Streamlit analytics dashboard
│   └── frontend/
│       └── index.html       # Lightweight JS dashboard for API access
├── sql/
│   └── init_db.sql          # Schema reference and warehouse model
├── data/                    # SQLite database and backup artifacts
├── logs/                    # Pipeline execution logs
└── src/
    ├── extract.py           # Extraction with retries and incremental filtering
    ├── transform.py         # Feature engineering and quality checks
    ├── load.py              # Transactional loading, raw persistence, archival
    ├── models.py            # Warehouse-style ORM schema
    ├── pipeline.py          # Orchestration, monitoring and scheduler
    ├── validation.py        # Data quality rules and validation reports
    ├── api.py               # FastAPI backend for analytics services
    └── utils.py             # Config, logging, database, backups
```

## ✨ Enterprise Enhancements

### ETL & Data Engineering

- Incremental ETL loading using deduplication of external IDs
- Raw extraction persistence for historical audit
- Batch inserts, transactional loading, and SQLite performance indexes
- Warehouse-style normalized schema with fact and dimension tables
- Historical archive table for older postings
- Data backup dumps for raw extracts
- Retry logic, timeout handling, and API failure recovery

### Data Quality & Monitoring

- Schema validation and duplicate detection
- Invalid salary detection and null threshold alerts
- Structured logging to console and daily log files
- Pipeline execution metadata in `pipeline_runs`
- Runtime reports available via CLI and API

### Analytics & Dashboard

- Derived features: salary bands, work mode classification, job category
- Streamlit dashboard with dynamic filters and interactive charts
- Lightweight JavaScript frontend for API-driven job browsing
- Pipeline status and job trend analysis

### API & Admin Controls

- FastAPI service exposing jobs, skills, analytics summary, and pipeline runs
- Admin-protected endpoint to trigger pipeline execution
- Environment-based configuration via `.env`

### Deployability

- Docker support for containerized deployment
- Config-driven environment management
- Modular architecture suitable for local development and enterprise staging

---

## 🚀 Quick Start

### 1. Install Dependencies

```bash
cd "job market analytics"
pip install -r requirements.txt
```

### 2. Configure Your Environment

```bash
cp .env.example .env
```

Then edit `.env` with your values.

### 3. Run Once

```bash
python main_pipeline.py --run
```

### 4. Run on a Schedule

```bash
python main_pipeline.py --schedule
```

### 5. Launch the Streamlit Dashboard

```bash
streamlit run dashboard/app.py
```

### 6. Start the API Server

```bash
uvicorn src.api:app --reload --host 0.0.0.0 --port 8000
```

### 7. Open the Lightweight Frontend

Open `dashboard/frontend/index.html` in a browser after the API server is running.

---

## ⚙️ Configuration

Edit `.env` to customize:

| Variable                  | Description                  | Default                       |
| ------------------------- | ---------------------------- | ----------------------------- |
| `API_BASE_URL`            | Data source API base URL     | `https://jobs.indianapi.in`   |
| `API_KEY`                 | API authentication key       | `demo`                        |
| `API_RESULTS_LIMIT`       | Results per API page         | `50`                          |
| `API_MAX_PAGES`           | Max pages to fetch           | `5`                           |
| `DATABASE_PATH`           | SQLite database path         | `data/job_market.db`          |
| `BACKUP_PATH`             | Raw extract backup directory | `data/backups`                |
| `DATA_RETENTION_DAYS`     | Archive threshold in days    | `365`                         |
| `PIPELINE_SCHEDULE_HOURS` | Schedule interval            | `24`                          |
| `ENVIRONMENT`             | Runtime environment          | `development`                 |
| `LOG_LEVEL`               | Logging level                | `INFO`                        |
| `LOG_DIR`                 | Log output directory         | `logs`                        |
| `ADMIN_TOKEN`             | Admin API token              | `change-me-to-a-secure-value` |

---

## 📋 Tech Stack

| Component      | Technology          |
| -------------- | ------------------- |
| Language       | Python              |
| Extraction     | requests            |
| Transformation | Pandas              |
| Database       | SQLite + SQLAlchemy |
| Scheduling     | schedule            |
| API            | FastAPI             |
| Dashboard      | Streamlit + Plotly  |
| Frontend       | HTML/JavaScript     |
| Logging        | Python logging      |
| Config         | python-dotenv       |

---

## 📄 License

MIT License - free for personal and commercial use.
