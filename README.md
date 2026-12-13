# Telco Customer Churn Analysis — End-to-End Data Analytics Portfolio
URL: https://telco-customer-churn-analytics-mmedcyvxp87vatr6hkbkwy.streamlit.app/

<img width="1914" height="806" alt="Captura de pantalla 2026-12-13 a la(s) 10 29 58 pm" src="https://github.com/user-attachments/assets/34ae0557-45c7-4cc0-b063-fdf80e4c3d1f" style="width: 75%;"/>
<img width="1915" height="785" alt="Captura de pantalla 2026-12-13 a la(s) 10 30 22 pm" src="https://github.com/user-attachments/assets/83427f3b-d291-4816-81c8-8f10eba66231" style="width: 75%;"/>
<img width="1913" height="721" alt="Captura de pantalla 2026-12-13 a la(s) 10 30 53 pm" src="https://github.com/user-attachments/assets/61acc1cd-28b9-46e8-8497-f8af682f6fbc" style="width: 75%;"/>

---

![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-Analytical%20DB-003B57?logo=sqlite&logoColor=white)
![SQL](https://img.shields.io/badge/SQL-CTEs%20%26%20Window%20Functions-336791)
![Streamlit](https://img.shields.io/badge/Streamlit-Interactive%20BI-FF4B4B?logo=streamlit&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-Data%20Visualization-3F4F75?logo=plotly&logoColor=white)

An end-to-end **Data Analytics & Business Intelligence** solution designed to diagnose customer churn drivers, quantify **Monthly Recurring Revenue (MRR) at risk**, and generate actionable retention target lists for a telecommunications provider.

Built as a production-style portfolio project showcasing **Python ETL engineering**, **data quality remediation**, **relational data modeling in SQLite**, **advanced analytical SQL (CTEs & Window Functions)**, and an **executive interactive dashboard in Streamlit & Plotly**.

---

## Executive Summary & Business Impact

In subscription telecommunications, acquiring a new customer costs 5x–7x more than retaining an existing one. Analyzing **5,000 customer accounts** (`$352,722/mo` in Total MRR), this project reveals that **customer churn (`27.98%`) disproportionately impacts high-ARPU accounts**, causing an even higher **revenue churn rate of `31.20%` (`$110,040/mo` or `$1.32M/yr` in lost ARR)**.

### Headline Findings (Verified via `sql/queries.sql`)

| Strategic Driver | Quantitative Evidence | Recommended Business Action |
| :--- | :--- | :--- |
| **1. Revenue Concentration (Pareto)** | **`Month-to-month × Fiber optic`** alone drives **`$71,518/mo` (`64.99%`)** of all churned MRR at a **`66.52%`** churn rate. Combined with `Month-to-month × DSL`, just 2 segments account for **`89.42%`** of lost revenue. | Launch a targeted contract-migration campaign offering 1-month free or a 10% loyalty discount for Fiber users switching to 1-year plans. |
| **2. Onboarding Cliff (Lifecycle Decay)** | **`60.26%`** of all churn occurs within the **first 12 months** (`57.34%` churn in `0-6m`, dropping to `14.53%` in `25-48m` and `3.02%` in `49+m`). | Redesign the first 90-day onboarding journey with proactive health checks at Day 14, Day 45, and Month 6. |
| **3. Protective Add-on Stickiness** | Among Fiber optic users (`40.02%` baseline churn), customers with **Both Online Security & Tech Support** churn at **`21.83%`** (**`-18.19 pp`** vs. baseline) while delivering higher ARPU (**`$105.10`** vs. `$91.45`). | Bundle complimentary Tech Support & Online Security for 6 months into new Fiber optic signups to accelerate product lock-in. |
| **4. Payment & Support Friction** | **`Electronic check`** customers with **`3+ support tickets` (90d)** churn at **`70.24%`** (**`2.51x`** company average), versus **`9.39%`** (`0.34x`) for Autopay Credit Card users with 0 tickets. | Trigger automatic CSM escalations upon a 2nd support ticket in 90 days and incentivize Electronic check users to enroll in Autopay. |
| **5. Actionable Save List** | Ranked the **top 5 currently active, top-30%-ARPU, highest-risk accounts per region** (20 immediate targets representing `$23k+` in high-probability saveable ARR). | Export directly from the dashboard's SQL tab into the CRM / Customer Success workflow. |

---

## Architecture & Pipeline

```text
┌─────────────────────────┐     ┌──────────────────────────────────┐     ┌──────────────────────────────┐
│  1. Extract (src/etl.py)│     │  2. Transform (Pandas & NumPy)   │     │ 3. Load (data/telco.db)      │
│  5,050 raw Telco rows   │ ──▶ │  • Deduplicate customer_id (50)  │ ──▶ │ • Indexed `customers` table  │
│  with realistic dirty   │     │  • Normalize strings & currency  │     │ • `etl_audit_log` metadata   │
│  data anomalies         │     │  • Impute missing total_charges  │     │ • `v_executive_kpis` view    │
└─────────────────────────┘     │  • Engineer ARPU, Tenure, MRR    │     │ • `v_segment_performance`    │
                                └──────────────────────────────────┘     └──────────────┬───────────────┘
                                                                                        │
                                         ┌──────────────────────────────────────────────┴──────────────┐
                                         ▼                                                             ▼
                           ┌───────────────────────────┐                                 ┌───────────────────────────┐
                           │ 4. Advanced SQL Analytics │                                 │ 5. Executive BI Dashboard │
                           │    (sql/queries.sql)      │                                 │    (app.py / Streamlit)   │
                           │ 5 CTE & Window Function   │                                 │ Interactive KPIs, Filters,│
                           │ queries for root-cause    │                                 │ Plotly charts, & Live SQL │
                           └───────────────────────────┘                                 └───────────────────────────┘
```

---

## Project Structure

```text
portafolio-telco-churn/
├── .streamlit/
│   └── config.toml           # Executive light theme & clean UI configuration
├── data/
│   ├── raw_telco_churn.csv   # Raw ingested dataset (5,050 rows before cleaning)
│   └── telco.db              # Curated SQLite database with tables, indexes & views
├── sql/
│   └── queries.sql           # 5 advanced SQL queries (CTEs, Window Functions)
├── src/
│   ├── __init__.py
│   └── etl.py                # Reproducible Python ETL pipeline & KPI engineering
├── app.py                    # Interactive Streamlit + Plotly executive dashboard
├── requirements.txt          # Pinned compatible Python dependencies
├── .gitignore
└── README.md
```

---

## Key Technical Highlights

### 1. Automated Python ETL & Data Quality (`src/etl.py`)
- Generates a reproducible, statistically realistic Telco dataset (`5,050` raw records) with injected real-world anomalies (`50` duplicate customer IDs, whitespace/casing inconsistencies, `$`-formatted currency strings, and `184` blank/missing `total_charges` records).
- Performs deterministic deduplication, schema standardization, business-rule imputation (`tenure_months * monthly_charges`), and persists an `etl_audit_log` table for full observability.
- Engineers core SaaS/Telco business metrics:
  - **Customer Churn Rate & Revenue Churn Rate (`churn_flag`, `churned_mrr`)**
  - **ARPU & Realized Historical ARPU (`monthly_charges`, `realized_arpu`, `arpu_tier`)**
  - **Lifecycle Tenure Segments (`0-6m Onboarding` through `49+m Loyal`)**
  - **Product Stickiness (`addon_count`, `has_autopay`, `annualized_revenue`)**

### 2. Advanced Analytical SQL (`sql/queries.sql`)
All 5 production SQL queries run directly on SQLite and leverage **multi-step CTEs** and **Window Functions**:
1. **Contract × Internet Pareto Analysis** — `RANK()`, `SUM() OVER ()`, and running cumulative revenue loss % (`ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`).
2. **Lifecycle Cohort Decay** — `LAG()`, `FIRST_VALUE()`, and cumulative churner distribution across tenure milestones.
3. **Protective Add-on Stickiness** — `DENSE_RANK()` and partitioned tier baselines (`SUM() OVER (PARTITION BY internet_service)`).
4. **Payment Friction × Support Escalation Lift** — `NTILE(4)` risk quartiles and baseline lift ratios via `CROSS JOIN`.
5. **Proactive Retention Target List** — `PERCENT_RANK()` for ARPU deciles and `ROW_NUMBER() OVER (PARTITION BY region ...)` to prioritize top at-risk active accounts per region.

### 3. Executive Streamlit Dashboard (`app.py`)
- **Live SQLite Connection:** Queries `data/telco.db` directly (and auto-runs `src/etl.py` if the database has not been built yet).
- **Dynamic Slicing:** Multi-select filters for Contract Type, Internet Service, Payment Method, Tenure Segment, and Region, with real-time delta comparisons against the portfolio baseline.
- **Interactive Plotly Visuals:** Dual-axis Contract Churn & MRR combo chart, Contract × Internet Risk Heatmap, Lifecycle Cohort Decay curve, Churned vs. Retained ARPU distribution, Product Stickiness grouped bars, Payment & Support escalation curves, and Regional breakdown.
- **Live SQL Explorer:** Inspect and execute any of the 5 queries in `sql/queries.sql` inside the dashboard and download results as CSV.

---

## Quickstart (macOS / Linux)

```bash
# 1. Clone the repository & navigate into the project folder
cd portafolio-telco-churn

# 2. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the ETL pipeline to build data/telco.db
python src/etl.py

# 5. Launch the interactive dashboard
streamlit run app.py
```

The dashboard will open automatically at `http://localhost:8501`.

---

## About This Project

Designed to demonstrate full-stack Data Analytics capabilities for **Data Analyst**, **BI Analyst**, **Analytics Engineer**, and **freelance consulting** engagements: translating raw operational data into clean relational models, rigorous SQL diagnostics, and executive-ready interactive decision tools.
