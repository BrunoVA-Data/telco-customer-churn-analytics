"""
ETL Pipeline for Telco Customer Churn Analysis.

Generates a statistically realistic raw Telco customer dataset (~5,000 unique
customers plus realistic data-quality anomalies), cleans and validates the data,
engineers business KPIs (Churn Rate, ARPU, Tenure Segments, Add-on Stickiness),
and loads the curated data model into a local SQLite database (/data/telco.db).

Usage:
    python src/etl.py
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Tuple

import numpy as np
import pandas as pd

# Configure structured logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_CSV_PATH = DATA_DIR / "raw_telco_churn.csv"
DB_PATH = DATA_DIR / "telco.db"

SNAPSHOT_DATE = pd.Timestamp("2026-11-30")
RANDOM_SEED = 42
N_UNIQUE_CUSTOMERS = 5000


def _sigmoid(x: np.ndarray) -> np.ndarray:
    """Numerically stable logistic function."""
    return 1.0 / (1.0 + np.exp(-np.clip(x, -20.0, 20.0)))


def generate_raw_dataset(
    n_customers: int = N_UNIQUE_CUSTOMERS,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """
    Generate a realistic synthetic Telco Customer Churn dataset with intentional
    data-quality anomalies (duplicates, inconsistent casing/whitespace, string
    currency formatting, and missing total charges) to demonstrate a real ETL flow.
    """
    rng = np.random.default_rng(seed)

    customer_ids = [f"TEL-{i:05d}" for i in range(1, n_customers + 1)]
    gender = rng.choice(["Female", "Male"], size=n_customers, p=[0.495, 0.505])
    senior_citizen = rng.choice([0, 1], size=n_customers, p=[0.835, 0.165])
    partner = rng.choice(["Yes", "No"], size=n_customers, p=[0.48, 0.52])
    dependents = np.where(
        partner == "Yes",
        rng.choice(["Yes", "No"], size=n_customers, p=[0.46, 0.54]),
        rng.choice(["Yes", "No"], size=n_customers, p=[0.14, 0.86]),
    )
    region = rng.choice(
        ["Northeast", "Midwest", "South", "West"],
        size=n_customers,
        p=[0.24, 0.21, 0.31, 0.24],
    )

    # Contract distribution
    contract_type = rng.choice(
        ["Month-to-month", "One year", "Two year"],
        size=n_customers,
        p=[0.55, 0.22, 0.23],
    )

    # Tenure depends realistically on contract type
    tenure_months = np.zeros(n_customers, dtype=int)
    m2m_mask = contract_type == "Month-to-month"
    one_yr_mask = contract_type == "One year"
    two_yr_mask = contract_type == "Two year"

    tenure_months[m2m_mask] = np.clip(
        rng.exponential(scale=16.0, size=m2m_mask.sum()).astype(int), 0, 72
    )
    tenure_months[one_yr_mask] = np.clip(
        rng.normal(loc=40.0, scale=17.0, size=one_yr_mask.sum()).astype(int), 3, 72
    )
    tenure_months[two_yr_mask] = np.clip(
        rng.normal(loc=56.0, scale=14.0, size=two_yr_mask.sum()).astype(int), 12, 72
    )

    # Services
    phone_service = rng.choice(["Yes", "No"], size=n_customers, p=[0.90, 0.10])
    multiple_lines = np.where(
        phone_service == "No",
        "No phone service",
        rng.choice(["Yes", "No"], size=n_customers, p=[0.47, 0.53]),
    )

    # Customers without phone service always have DSL internet
    internet_service = np.where(
        phone_service == "No",
        "DSL",
        rng.choice(["Fiber optic", "DSL", "No"], size=n_customers, p=[0.46, 0.32, 0.22]),
    )

    has_internet = internet_service != "No"

    def _addon(prob_yes: float, tenure_boost: bool = False) -> np.ndarray:
        if tenure_boost:
            probs = np.clip(prob_yes + (tenure_months / 72.0) * 0.22, 0.05, 0.85)
        else:
            probs = np.full(n_customers, prob_yes)
        draws = rng.random(n_customers) < probs
        return np.where(~has_internet, "No internet service", np.where(draws, "Yes", "No"))

    online_security = _addon(0.28, tenure_boost=True)
    online_backup = _addon(0.36, tenure_boost=True)
    device_protection = _addon(0.34, tenure_boost=True)
    tech_support = _addon(0.27, tenure_boost=True)
    streaming_tv = _addon(0.49, tenure_boost=False)
    streaming_movies = _addon(0.49, tenure_boost=False)

    # Billing & Payment
    paperless_billing = np.where(
        internet_service == "Fiber optic",
        rng.choice(["Yes", "No"], size=n_customers, p=[0.74, 0.26]),
        rng.choice(["Yes", "No"], size=n_customers, p=[0.52, 0.48]),
    )

    payment_methods = [
        "Electronic check",
        "Mailed check",
        "Bank transfer (automatic)",
        "Credit card (automatic)",
    ]
    payment_method = np.empty(n_customers, dtype=object)
    payment_method[m2m_mask] = rng.choice(
        payment_methods, size=m2m_mask.sum(), p=[0.48, 0.21, 0.16, 0.15]
    )
    payment_method[~m2m_mask] = rng.choice(
        payment_methods, size=(~m2m_mask).sum(), p=[0.16, 0.21, 0.32, 0.31]
    )

    # Monthly pricing model (realistic Telco bundling)
    monthly_charges = (
        np.where(phone_service == "Yes", 20.0, 0.0)
        + np.where(multiple_lines == "Yes", 7.5, 0.0)
        + np.where(internet_service == "DSL", 28.0, 0.0)
        + np.where(internet_service == "Fiber optic", 52.0, 0.0)
        + np.where(online_security == "Yes", 6.0, 0.0)
        + np.where(online_backup == "Yes", 6.5, 0.0)
        + np.where(device_protection == "Yes", 7.0, 0.0)
        + np.where(tech_support == "Yes", 6.5, 0.0)
        + np.where(streaming_tv == "Yes", 10.5, 0.0)
        + np.where(streaming_movies == "Yes", 10.5, 0.0)
        + rng.normal(loc=0.0, scale=2.2, size=n_customers)
    )
    monthly_charges = np.round(np.clip(monthly_charges, 18.5, 135.0), 2)

    # Support tickets in last 90 days (higher for Fiber optic without Tech Support)
    ticket_lambda = (
        0.55
        + np.where(internet_service == "Fiber optic", 0.65, 0.0)
        + np.where((has_internet) & (tech_support == "No"), 0.45, 0.0)
        + np.where(tenure_months <= 6, 0.40, 0.0)
    )
    support_tickets_90d = np.clip(rng.poisson(lam=ticket_lambda), 0, 9)

    # Total charges with slight historical pricing drift
    drift = rng.uniform(0.96, 1.04, size=n_customers)
    total_charges = np.round(tenure_months * monthly_charges * drift, 2)

    # Realistic logistic churn model encoding key business drivers
    logit = (
        -1.55
        + np.where(contract_type == "Month-to-month", 1.55, 0.0)
        + np.where(contract_type == "One year", -0.35, 0.0)
        + np.where(contract_type == "Two year", -1.55, 0.0)
        + np.where(internet_service == "Fiber optic", 0.92, 0.0)
        + np.where(internet_service == "No", -0.85, 0.0)
        + np.where(payment_method == "Electronic check", 0.62, 0.0)
        + np.where(paperless_billing == "Yes", 0.25, 0.0)
        + np.where(senior_citizen == 1, 0.30, 0.0)
        + np.where(online_security == "Yes", -0.52, 0.0)
        + np.where(tech_support == "Yes", -0.58, 0.0)
        + np.where(online_backup == "Yes", -0.22, 0.0)
        + np.where(device_protection == "Yes", -0.18, 0.0)
        + np.where(partner == "Yes", -0.18, 0.0)
        + np.where(dependents == "Yes", -0.24, 0.0)
        + 0.32 * np.maximum(support_tickets_90d - 1, 0)
        - 0.032 * tenure_months
        + 0.009 * (monthly_charges - 65.0)
        + rng.normal(0.0, 0.35, size=n_customers)
    )
    churn_prob = _sigmoid(logit)
    churn_str = np.where(rng.random(n_customers) < churn_prob, "Yes", "No")

    # Signup date derived from snapshot date minus tenure
    signup_dates = [
        (SNAPSHOT_DATE - pd.DateOffset(months=int(t))).strftime("%Y-%m-%d")
        for t in tenure_months
    ]

    df = pd.DataFrame(
        {
            "customer_id": customer_ids,
            "signup_date": signup_dates,
            "gender": gender,
            "senior_citizen": senior_citizen,
            "partner": partner,
            "dependents": dependents,
            "region": region,
            "tenure_months": tenure_months,
            "phone_service": phone_service,
            "multiple_lines": multiple_lines,
            "internet_service": internet_service,
            "online_security": online_security,
            "online_backup": online_backup,
            "device_protection": device_protection,
            "tech_support": tech_support,
            "streaming_tv": streaming_tv,
            "streaming_movies": streaming_movies,
            "contract_type": contract_type,
            "paperless_billing": paperless_billing,
            "payment_method": payment_method,
            "support_tickets_90d": support_tickets_90d,
            "monthly_charges": monthly_charges,
            "total_charges": total_charges.astype(object),
            "churn": churn_str,
        }
    )

    # --- Inject realistic raw data quality issues to be fixed in Transform ---
    # 1. Blank total_charges for 0-month tenure customers & 18 random missing rows
    zero_tenure_idx = df.index[df["tenure_months"] == 0]
    df.loc[zero_tenure_idx, "total_charges"] = " "
    random_missing_idx = rng.choice(df.index, size=18, replace=False)
    df.loc[random_missing_idx, "total_charges"] = np.nan

    # 2. Currency string formatting in a subset of monthly_charges
    df["monthly_charges"] = df["monthly_charges"].astype(object)
    currency_idx = rng.choice(df.index, size=45, replace=False)
    df.loc[currency_idx, "monthly_charges"] = df.loc[currency_idx, "monthly_charges"].apply(
        lambda v: f"${float(v):.2f}"
    )

    # 3. Whitespace and inconsistent casing in categorical fields
    messy_contract_idx = rng.choice(df.index, size=35, replace=False)
    df.loc[messy_contract_idx, "contract_type"] = (
        "  " + df.loc[messy_contract_idx, "contract_type"].str.lower() + " "
    )
    messy_internet_idx = rng.choice(df.index, size=30, replace=False)
    df.loc[messy_internet_idx, "internet_service"] = (
        df.loc[messy_internet_idx, "internet_service"].str.upper() + " "
    )

    # 4. Append 50 duplicate customer records
    duplicates = df.sample(n=50, random_state=seed)
    raw_df = pd.concat([df, duplicates], ignore_index=True)

    return raw_df


def clean_and_transform(raw_df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, object]]:
    """
    Clean raw Telco data and engineer business metrics:
      - Deduplicate by customer_id
      - Standardize text casing & whitespace
      - Parse currency/numeric columns & impute missing total_charges
      - Create Churn Flag, Tenure Segments, ARPU Tiers, Add-on Stickiness,
        Realized ARPU, Annualized Revenue, and Autopay indicator.
    """
    df = raw_df.copy()
    raw_row_count = len(df)

    # 1. Standardize string columns
    str_cols = df.select_dtypes(include=["object"]).columns.tolist()
    for col in str_cols:
        if col not in {"monthly_charges", "total_charges"}:
            df[col] = df[col].astype(str).str.strip()

    # Canonicalize contract_type and internet_service
    contract_map = {
        "month-to-month": "Month-to-month",
        "one year": "One year",
        "two year": "Two year",
    }
    df["contract_type"] = (
        df["contract_type"].str.lower().map(contract_map).fillna(df["contract_type"])
    )

    internet_map = {
        "fiber optic": "Fiber optic",
        "dsl": "DSL",
        "no": "No",
    }
    df["internet_service"] = (
        df["internet_service"].str.lower().map(internet_map).fillna(df["internet_service"])
    )

    # 2. Deduplicate customer_id
    df = df.drop_duplicates(subset=["customer_id"], keep="first").reset_index(drop=True)
    duplicates_removed = raw_row_count - len(df)

    # 3. Clean numeric columns
    df["monthly_charges"] = (
        df["monthly_charges"]
        .astype(str)
        .str.replace("$", "", regex=False)
        .str.replace(",", "", regex=False)
        .str.strip()
    )
    df["monthly_charges"] = pd.to_numeric(df["monthly_charges"], errors="coerce")

    df["total_charges"] = pd.to_numeric(
        df["total_charges"].astype(str).str.replace("$", "", regex=False).str.strip(),
        errors="coerce",
    )

    missing_total_before = int(df["total_charges"].isna().sum())
    # Impute missing total_charges logically: tenure_months * monthly_charges
    # (0.0 for brand-new customers with tenure == 0)
    imputed_values = np.round(df["tenure_months"] * df["monthly_charges"], 2)
    df["total_charges"] = df["total_charges"].fillna(imputed_values)

    df["tenure_months"] = pd.to_numeric(df["tenure_months"], errors="coerce").fillna(0).astype(int)
    df["senior_citizen"] = pd.to_numeric(df["senior_citizen"], errors="coerce").fillna(0).astype(int)
    df["support_tickets_90d"] = (
        pd.to_numeric(df["support_tickets_90d"], errors="coerce").fillna(0).astype(int)
    )

    # 4. Business Metrics & Feature Engineering
    df["churn_flag"] = (df["churn"].str.lower() == "yes").astype(int)
    df["churn_label"] = np.where(df["churn_flag"] == 1, "Churned", "Retained")

    # Tenure segments
    tenure_bins = [-1, 6, 12, 24, 48, 1000]
    tenure_labels = [
        "0-6m (Onboarding)",
        "7-12m (Early)",
        "13-24m (Growing)",
        "25-48m (Established)",
        "49+m (Loyal)",
    ]
    df["tenure_segment"] = pd.cut(
        df["tenure_months"], bins=tenure_bins, labels=tenure_labels
    ).astype(str)
    tenure_order_map = {label: idx + 1 for idx, label in enumerate(tenure_labels)}
    df["tenure_segment_order"] = df["tenure_segment"].map(tenure_order_map).astype(int)

    # ARPU (Realized monthly ARPU = total_charges / tenure_months; fallback to monthly_charges if tenure == 0)
    df["realized_arpu"] = np.where(
        df["tenure_months"] > 0,
        np.round(df["total_charges"] / df["tenure_months"], 2),
        df["monthly_charges"],
    )

    # ARPU Tiers based on current Monthly Recurring Revenue per user (monthly_charges)
    arpu_bins = [0, 45, 75, 95, 1000]
    arpu_labels = ["Low (<$45)", "Mid ($45-$75)", "High ($75-$95)", "Premium ($95+)"]
    df["arpu_tier"] = pd.cut(
        df["monthly_charges"], bins=arpu_bins, labels=arpu_labels
    ).astype(str)

    # Product stickiness: count of active value-added services
    addon_cols = [
        "online_security",
        "online_backup",
        "device_protection",
        "tech_support",
        "streaming_tv",
        "streaming_movies",
    ]
    df["addon_count"] = sum((df[c] == "Yes").astype(int) for c in addon_cols)

    # Autopay indicator
    df["has_autopay"] = df["payment_method"].str.contains("automatic", case=False).astype(int)

    # Annualized revenue & at-risk revenue
    df["annualized_revenue"] = np.round(df["monthly_charges"] * 12.0, 2)
    df["churned_mrr"] = np.where(df["churn_flag"] == 1, df["monthly_charges"], 0.0)

    # Drop redundant raw churn text column in favor of clean churn_flag + churn_label
    df = df.drop(columns=["churn"])

    # Compute audit statistics
    audit = {
        "run_timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        "raw_rows": raw_row_count,
        "duplicates_removed": duplicates_removed,
        "missing_total_charges_imputed": missing_total_before,
        "clean_rows": len(df),
        "overall_churn_rate_pct": round(float(df["churn_flag"].mean() * 100.0), 2),
        "overall_arpu": round(float(df["monthly_charges"].mean()), 2),
        "total_mrr": round(float(df["monthly_charges"].sum()), 2),
        "churned_mrr": round(float(df["churned_mrr"].sum()), 2),
    }

    return df, audit


def load_to_sqlite(df: pd.DataFrame, audit: Dict[str, object], db_path: Path = DB_PATH) -> None:
    """
    Persist cleaned customer dataset, ETL audit log, indexes, and analytical SQL
    views into SQLite.
    """
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    with sqlite3.connect(db_path) as conn:
        df.to_sql("customers", conn, if_exists="replace", index=False)

        audit_df = pd.DataFrame([audit])
        audit_df.to_sql("etl_audit_log", conn, if_exists="replace", index=False)

        # Create analytical indexes for fast dashboard filtering & SQL queries
        cursor = conn.cursor()
        index_statements = [
            "CREATE UNIQUE INDEX idx_customers_id ON customers(customer_id);",
            "CREATE INDEX idx_customers_contract ON customers(contract_type);",
            "CREATE INDEX idx_customers_internet ON customers(internet_service);",
            "CREATE INDEX idx_customers_tenure_seg ON customers(tenure_segment_order, tenure_segment);",
            "CREATE INDEX idx_customers_churn ON customers(churn_flag);",
            "CREATE INDEX idx_customers_payment ON customers(payment_method);",
            "CREATE INDEX idx_customers_region ON customers(region);",
        ]
        for stmt in index_statements:
            cursor.execute(stmt)

        # Executive KPI view
        cursor.execute(
            """
            CREATE VIEW v_executive_kpis AS
            SELECT
                COUNT(*) AS total_customers,
                SUM(churn_flag) AS churned_customers,
                SUM(CASE WHEN churn_flag = 0 THEN 1 ELSE 0 END) AS active_customers,
                ROUND(100.0 * AVG(churn_flag), 2) AS churn_rate_pct,
                ROUND(AVG(monthly_charges), 2) AS arpu,
                ROUND(SUM(monthly_charges), 2) AS total_mrr,
                ROUND(SUM(churned_mrr), 2) AS churned_mrr,
                ROUND(100.0 * SUM(churned_mrr) / NULLIF(SUM(monthly_charges), 0), 2) AS revenue_churn_rate_pct,
                ROUND(AVG(tenure_months), 1) AS avg_tenure_months,
                ROUND(AVG(addon_count), 2) AS avg_addons
            FROM customers;
            """
        )

        # Segment summary view
        cursor.execute(
            """
            CREATE VIEW v_segment_performance AS
            SELECT
                contract_type,
                internet_service,
                tenure_segment,
                tenure_segment_order,
                COUNT(*) AS customers,
                SUM(churn_flag) AS churned_customers,
                ROUND(100.0 * AVG(churn_flag), 2) AS churn_rate_pct,
                ROUND(AVG(monthly_charges), 2) AS arpu,
                ROUND(SUM(monthly_charges), 2) AS total_mrr,
                ROUND(SUM(churned_mrr), 2) AS churned_mrr
            FROM customers
            GROUP BY contract_type, internet_service, tenure_segment, tenure_segment_order;
            """
        )

        conn.commit()


def run_etl() -> Dict[str, object]:
    """Execute the full Extract -> Transform -> Load pipeline."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    logger.info("Step 1/3 [Extract]: Generating raw Telco customer dataset...")
    raw_df = generate_raw_dataset(n_customers=N_UNIQUE_CUSTOMERS, seed=RANDOM_SEED)
    raw_df.to_csv(RAW_CSV_PATH, index=False)
    logger.info("Saved raw dataset (%d rows) to %s", len(raw_df), RAW_CSV_PATH)

    logger.info("Step 2/3 [Transform]: Cleaning anomalies and engineering business KPIs...")
    clean_df, audit = clean_and_transform(raw_df)
    logger.info(
        "Cleaned dataset: %d rows | %d duplicates removed | %d missing total_charges imputed",
        audit["clean_rows"],
        audit["duplicates_removed"],
        audit["missing_total_charges_imputed"],
    )
    logger.info(
        "Business KPIs -> Churn Rate: %.2f%% | ARPU: $%.2f | Total MRR: $%s | Churned MRR: $%s",
        audit["overall_churn_rate_pct"],
        audit["overall_arpu"],
        f"{audit['total_mrr']:,.2f}",
        f"{audit['churned_mrr']:,.2f}",
    )

    logger.info("Step 3/3 [Load]: Writing curated schema and SQL views to %s...", DB_PATH)
    load_to_sqlite(clean_df, audit, db_path=DB_PATH)
    logger.info("ETL completed successfully.")

    return audit


if __name__ == "__main__":
    run_etl()
