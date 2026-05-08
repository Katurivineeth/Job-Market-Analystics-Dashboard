"""
dashboard/app.py - Interactive Analytics Dashboard
====================================================
A professional Streamlit + Plotly dashboard for job market insights.
Run: streamlit run dashboard/app.py
"""
import sys, os, subprocess
from pathlib import Path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from sqlalchemy import text
from src.utils import get_engine, get_logger

logger = get_logger("dashboard")

# ── Page Config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Job Market Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ───────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
html, body, [class*="st-"] { font-family: 'Inter', sans-serif; }

.main { background: linear-gradient(135deg, #0f0c29 0%, #1a1a2e 50%, #16213e 100%); }
.stApp { background: linear-gradient(135deg, #0f0c29 0%, #1a1a2e 50%, #16213e 100%); }

.kpi-card {
    background: linear-gradient(135deg, rgba(255,255,255,0.08), rgba(255,255,255,0.03));
    border: 1px solid rgba(255,255,255,0.1);
    border-radius: 16px;
    padding: 24px;
    text-align: center;
    backdrop-filter: blur(20px);
    transition: transform 0.3s ease, box-shadow 0.3s ease;
}
.kpi-card:hover {
    transform: translateY(-4px);
    box-shadow: 0 12px 40px rgba(99,102,241,0.2);
}
.kpi-value {
    font-size: 2.4rem;
    font-weight: 700;
    background: linear-gradient(135deg, #818cf8, #c084fc);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    margin: 8px 0;
}
.kpi-label {
    font-size: 0.85rem;
    color: rgba(255,255,255,0.6);
    text-transform: uppercase;
    letter-spacing: 1.5px;
    font-weight: 500;
}
.kpi-delta {
    font-size: 0.9rem;
    color: #34d399;
    font-weight: 500;
}

.section-header {
    font-size: 1.3rem;
    font-weight: 600;
    color: #e2e8f0;
    margin: 30px 0 15px 0;
    padding-bottom: 8px;
    border-bottom: 2px solid rgba(129,140,248,0.3);
}

div[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #1e1b4b 0%, #1a1a2e 100%);
    border-right: 1px solid rgba(255,255,255,0.08);
}

.stSelectbox label, .stMultiSelect label {
    color: rgba(255,255,255,0.8) !important;
    font-weight: 500 !important;
}
</style>
""", unsafe_allow_html=True)

# ── Plotly Theme ─────────────────────────────────────────────────────────────
PLOT_TEMPLATE = dict(
    layout=go.Layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter", color="#cbd5e1"),
        title_font=dict(size=16, color="#e2e8f0"),
        xaxis=dict(gridcolor="rgba(255,255,255,0.06)", zerolinecolor="rgba(255,255,255,0.06)"),
        yaxis=dict(gridcolor="rgba(255,255,255,0.06)", zerolinecolor="rgba(255,255,255,0.06)"),
        colorway=["#818cf8","#c084fc","#f472b6","#34d399","#fbbf24",
                   "#60a5fa","#fb923c","#a78bfa","#2dd4bf","#f87171"],
        margin=dict(l=40, r=40, t=50, b=40),
    )
)
COLORS = ["#818cf8","#c084fc","#f472b6","#34d399","#fbbf24",
          "#60a5fa","#fb923c","#a78bfa","#2dd4bf","#f87171"]


# ── Data Loading ─────────────────────────────────────────────────────────────
@st.cache_data(ttl=300)
def load_data():
    engine = get_engine()
    jobs = pd.read_sql("SELECT * FROM jobs", engine)
    skills = pd.read_sql("SELECT * FROM skills", engine)
    job_skills = pd.read_sql("""
        SELECT js.job_id, js.skill_id, s.name as skill_name, s.category as skill_category
        FROM job_skills js JOIN skills s ON js.skill_id = s.id
    """, engine)
    runs = pd.read_sql("SELECT * FROM pipeline_runs ORDER BY started_at DESC", engine)
    if "posting_date" in jobs.columns:
        jobs["posting_date"] = pd.to_datetime(jobs["posting_date"], errors="coerce")
    for extra in ["work_mode", "salary_band", "job_category"]:
        if extra not in jobs.columns:
            jobs[extra] = pd.NA
    return jobs, skills, job_skills, runs


# ── Load ─────────────────────────────────────────────────────────────────────
try:
    jobs_df, skills_df, job_skills_df, runs_df = load_data()
except Exception as e:
    st.error(f" Database not found. Run the pipeline first: `python run_pipeline.py`")
    st.info(f"Error: {e}")
    st.stop()

if jobs_df.empty:
    st.warning("No data in database. Run `python run_pipeline.py` first.")
    st.stop()


# ── Sidebar Filters ──────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("##  Filters")
    st.markdown("---")

    # Location filter
    locations = sorted(jobs_df["location"].dropna().unique().tolist())
    sel_locations = st.multiselect("Location", locations, default=[])

    # Experience level
    exp_levels = sorted(jobs_df["experience_level"].dropna().unique().tolist())
    sel_exp = st.multiselect("🎓 Experience Level", exp_levels, default=[])

    # Company filter
    companies = sorted(jobs_df["company"].dropna().unique().tolist())
    sel_companies = st.multiselect("Company", companies, default=[])

    # Work mode
    work_modes = sorted(jobs_df["work_mode"].dropna().unique().tolist())
    sel_modes = st.multiselect("Work Mode", work_modes, default=[])

    # Salary range
    sal_min = float(jobs_df["salary_min"].min()) if jobs_df["salary_min"].notna().any() else 0
    sal_max = float(jobs_df["salary_max"].max()) if jobs_df["salary_max"].notna().any() else 300000
    sel_salary = st.slider("Salary Range ($K)", int(sal_min/1000), int(sal_max/1000),
                           (int(sal_min/1000), int(sal_max/1000)))

    st.markdown("---")
    st.markdown("### Pipeline Status")
    if not runs_df.empty:
        last = runs_df.iloc[0]
        st.markdown(f"**Last Run:** {last.get('status', 'N/A')}")
        st.markdown(f"**Records:** {last.get('records_loaded', 0)}")
    if st.button("Refresh Data"):
        st.cache_data.clear()
        st.rerun()

    if st.button("Run Pipeline Now"):
        root_dir = Path(__file__).resolve().parents[1]
        command = [sys.executable, str(root_dir / "main_pipeline.py"), "run"]
        try:
            subprocess.Popen(command, cwd=str(root_dir))
            st.success("Pipeline execution started in the background.")
        except Exception as ex:
            st.error(f"Failed to start pipeline: {ex}")


# ── Apply Filters ────────────────────────────────────────────────────────────
filtered = jobs_df.copy()
if sel_locations:
    filtered = filtered[filtered["location"].isin(sel_locations)]
if sel_exp:
    filtered = filtered[filtered["experience_level"].isin(sel_exp)]
if sel_companies:
    filtered = filtered[filtered["company"].isin(sel_companies)]
if sel_modes:
    filtered = filtered[filtered["work_mode"].isin(sel_modes)]
filtered = filtered[
    ((filtered["salary_min"] >= sel_salary[0] * 1000) | filtered["salary_min"].isna()) &
    ((filtered["salary_max"] <= sel_salary[1] * 1000) | filtered["salary_max"].isna())
]
filtered_ids = set(filtered["id"].tolist())
filtered_js = job_skills_df[job_skills_df["job_id"].isin(filtered_ids)]


# ── Header ───────────────────────────────────────────────────────────────────
st.markdown("""
<div style="text-align:center; padding: 20px 0 10px 0;">
    <h1 style="font-size:2.5rem; font-weight:700;
        background: linear-gradient(135deg, #818cf8, #c084fc, #f472b6);
        -webkit-background-clip: text; -webkit-text-fill-color: transparent;
        margin-bottom: 4px;">
        Job Market Analytics Dashboard
    </h1>
    <p style="color:rgba(255,255,255,0.5); font-size:1rem;">
        Real-time insights into skill demand, salary trends, and hiring patterns
    </p>
</div>
""", unsafe_allow_html=True)


# ── KPI Cards ────────────────────────────────────────────────────────────────
total_jobs = len(filtered)
avg_salary = filtered["salary_min"].mean() if filtered["salary_min"].notna().any() else 0
unique_companies = filtered["company"].nunique()
unique_skills = filtered_js["skill_name"].nunique() if not filtered_js.empty else 0

# Hiring growth: compare last 30 days vs previous 30 days
if filtered["posting_date"].notna().any():
    now = pd.Timestamp.now()
    recent = filtered[filtered["posting_date"] >= now - pd.Timedelta(days=30)]
    previous = filtered[(filtered["posting_date"] >= now - pd.Timedelta(days=60)) &
                        (filtered["posting_date"] < now - pd.Timedelta(days=30))]
    growth = ((len(recent) - len(previous)) / max(len(previous), 1)) * 100
else:
    growth = 0

k1, k2, k3, k4 = st.columns(4)
for col, label, value, delta in [
    (k1, "Total Postings", f"{total_jobs:,}", f"{len(filtered)} filtered"),
    (k2, "Avg Salary", f"${avg_salary:,.0f}", f"{'↑' if growth > 0 else '↓'} market"),
    (k3, "Companies", f"{unique_companies}", f"hiring now"),
    (k4, "Hiring Growth", f"{growth:+.1f}%", f"30-day trend"),
]:
    col.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-label">{label}</div>
        <div class="kpi-value">{value}</div>
        <div class="kpi-delta">{delta}</div>
    </div>
    """, unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)


# ── Row 1: Top Skills & Skill Categories ────────────────────────────────────
st.markdown('<div class="section-header">Skill Demand Analysis</div>', unsafe_allow_html=True)
c1, c2 = st.columns(2)

with c1:
    if not filtered_js.empty:
        top_skills = filtered_js["skill_name"].value_counts().head(15).reset_index()
        top_skills.columns = ["Skill", "Count"]
        fig = px.bar(top_skills, x="Count", y="Skill", orientation="h",
                     color="Count", color_continuous_scale=["#4f46e5","#c084fc","#f472b6"])
        fig.update_layout(PLOT_TEMPLATE["layout"], title="Top 15 In-Demand Skills",
                          showlegend=False, coloraxis_showscale=False, height=450)
        fig.update_traces(marker_line_width=0)
        st.plotly_chart(fig, use_container_width=True)

with c2:
    if not filtered_js.empty:
        cat_counts = filtered_js["skill_category"].value_counts().reset_index()
        cat_counts.columns = ["Category", "Count"]
        fig = px.pie(cat_counts, values="Count", names="Category",
                     color_discrete_sequence=COLORS, hole=0.45)
        fig.update_layout(PLOT_TEMPLATE["layout"], title="Skills by Category", height=450)
        fig.update_traces(textposition="inside", textinfo="percent+label",
                          marker=dict(line=dict(color="#1a1a2e", width=2)))
        st.plotly_chart(fig, use_container_width=True)


# ── Row 2: Salary Band & Work Mode ─────────────────────────────────────────
st.markdown('<div class="section-header">Work Mode & Compensation</div>', unsafe_allow_html=True)
d1, d2 = st.columns(2)

with d1:
    band_counts = filtered["salary_band"].value_counts().reindex(["Entry","Mid","Senior","Unknown"]).fillna(0).reset_index()
    band_counts.columns = ["Salary Band", "Count"]
    fig = px.pie(band_counts, values="Count", names="Salary Band",
                 color_discrete_sequence=["#34d399", "#818cf8", "#f472b6", "#94a3b8"], hole=0.45)
    fig.update_layout(PLOT_TEMPLATE["layout"], title="Salary Band Distribution", height=420)
    st.plotly_chart(fig, use_container_width=True)

with d2:
    mode_order = ["Remote", "Hybrid", "Onsite", "Unknown"]
    mode_counts = filtered["work_mode"].fillna("Unknown").value_counts().reindex(mode_order).fillna(0).reset_index()
    mode_counts.columns = ["Work Mode", "Count"]
    mode_counts = mode_counts[mode_counts["Count"] > 0]
    if mode_counts.empty:
        st.info("No work mode data is available for the current filter selection.")
    else:
        fig = px.bar(mode_counts, x="Work Mode", y="Count", color="Work Mode",
                     color_discrete_sequence=["#60a5fa", "#fbbf24", "#a78bfa", "#c084fc"])
        fig.update_layout(PLOT_TEMPLATE["layout"], title="Remote / Hybrid / Onsite Roles", height=420,
                          showlegend=False)
        st.plotly_chart(fig, use_container_width=True)


# ── Row 3: Job Trends & Salary Distribution ─────────────────────────────────
st.markdown('<div class="section-header">Trends & Compensation</div>', unsafe_allow_html=True)
c3, c4 = st.columns(2)

with c3:
    if filtered["posting_date"].notna().any():
        daily = filtered.groupby(filtered["posting_date"].dt.date).size().reset_index()
        daily.columns = ["Date", "Jobs"]
        daily["7d_avg"] = daily["Jobs"].rolling(7, min_periods=1).mean()
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=daily["Date"], y=daily["Jobs"], name="Daily",
                                 mode="markers", marker=dict(size=5, color="#818cf8", opacity=0.5)))
        fig.add_trace(go.Scatter(x=daily["Date"], y=daily["7d_avg"], name="7-day Avg",
                                 mode="lines", line=dict(color="#c084fc", width=3)))
        fig.update_layout(PLOT_TEMPLATE["layout"], title="Job Postings Over Time",
                          height=400, legend=dict(x=0, y=1.15, orientation="h"))
        st.plotly_chart(fig, use_container_width=True)

with c4:
    sal_data = filtered[filtered["salary_min"].notna()]
    if not sal_data.empty:
        fig = px.histogram(sal_data, x="salary_min", nbins=30,
                           color_discrete_sequence=["#818cf8"],
                           labels={"salary_min": "Salary ($)"})
        fig.update_layout(PLOT_TEMPLATE["layout"], title="Salary Distribution",
                          height=400, bargap=0.05)
        fig.update_traces(marker_line_width=0.5, marker_line_color="#1a1a2e")
        st.plotly_chart(fig, use_container_width=True)


# ── Row 3: Experience & Location ─────────────────────────────────────────────
st.markdown('<div class="section-header">Experience & Location</div>', unsafe_allow_html=True)
c5, c6 = st.columns(2)

with c5:
    exp_counts = filtered["experience_level"].value_counts().reset_index()
    exp_counts.columns = ["Level", "Count"]
    fig = px.bar(exp_counts, x="Level", y="Count", color="Level",
                 color_discrete_map={"Junior":"#34d399","Mid":"#818cf8","Senior":"#f472b6"})
    fig.update_layout(PLOT_TEMPLATE["layout"], title="Jobs by Experience Level",
                      height=400, showlegend=False)
    st.plotly_chart(fig, use_container_width=True)

with c6:
    loc_counts = filtered["location"].value_counts().head(12).reset_index()
    loc_counts.columns = ["Location", "Count"]
    fig = px.bar(loc_counts, x="Count", y="Location", orientation="h",
                 color="Count", color_continuous_scale=["#4f46e5","#c084fc"])
    fig.update_layout(PLOT_TEMPLATE["layout"], title="Top Hiring Locations",
                      height=400, coloraxis_showscale=False)
    st.plotly_chart(fig, use_container_width=True)


# ── Row 4: Salary by Experience & Company Leaderboard ────────────────────────
st.markdown('<div class="section-header">Compensation Analysis</div>', unsafe_allow_html=True)
c7, c8 = st.columns(2)

with c7:
    sal_exp = filtered[filtered["salary_min"].notna()].groupby("experience_level").agg(
        avg_min=("salary_min","mean"), avg_max=("salary_max","mean")).reset_index()
    if not sal_exp.empty:
        fig = go.Figure()
        fig.add_trace(go.Bar(name="Min Salary", x=sal_exp["experience_level"],
                             y=sal_exp["avg_min"], marker_color="#818cf8"))
        fig.add_trace(go.Bar(name="Max Salary", x=sal_exp["experience_level"],
                             y=sal_exp["avg_max"], marker_color="#c084fc"))
        fig.update_layout(PLOT_TEMPLATE["layout"], title="Avg Salary by Experience",
                          barmode="group", height=400,
                          legend=dict(x=0, y=1.15, orientation="h"))
        st.plotly_chart(fig, use_container_width=True)

with c8:
    top_co = filtered["company"].value_counts().head(10).reset_index()
    top_co.columns = ["Company", "Openings"]
    fig = px.bar(top_co, x="Openings", y="Company", orientation="h",
                 color="Openings", color_continuous_scale=["#34d399","#059669"])
    fig.update_layout(PLOT_TEMPLATE["layout"], title="Top 10 Companies by Openings",
                      height=400, coloraxis_showscale=False)
    st.plotly_chart(fig, use_container_width=True)


# ── Data Table ───────────────────────────────────────────────────────────────
st.markdown('<div class="section-header">Job Listings</div>', unsafe_allow_html=True)
display_cols = ["title","company","location","salary_min","salary_max",
                "experience_level","posting_date","source"]
avail = [c for c in display_cols if c in filtered.columns]
st.dataframe(
    filtered[avail].sort_values("posting_date", ascending=False).head(100),
    use_container_width=True, height=400,
)

# ── Footer ───────────────────────────────────────────────────────────────────
st.markdown("""
<div style="text-align:center; padding:30px 0 10px 0; color:rgba(255,255,255,0.3); font-size:0.8rem;">
    Job Market Analytics Pipeline & Dashboard • Built with Python, SQLite, Streamlit & Plotly
</div>
""", unsafe_allow_html=True)
