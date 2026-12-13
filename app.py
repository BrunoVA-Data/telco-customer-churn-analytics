"""
Telco Customer Churn Analysis — Interactive Executive Dashboard

Connects directly to the local SQLite analytical database (data/telco.db)
built by src/etl.py and provides interactive executive KPIs, segment filtering,
Plotly visualizations, and live execution of advanced SQL queries.

Run locally:
    streamlit run app.py
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from src.etl import DB_PATH, run_etl

PROJECT_ROOT = Path(__file__).resolve().parent
SQL_QUERIES_PATH = PROJECT_ROOT / "sql" / "queries.sql"

# Cohesive executive color palette
COLOR_PRIMARY = "#2563EB"   # Cobalt Blue
COLOR_DANGER = "#DC2626"    # Crimson Red (Churn / Risk)
COLOR_WARNING = "#D97706"   # Amber
COLOR_SUCCESS = "#059669"   # Emerald (Retained / Stickiness)
COLOR_SLATE = "#475569"     # Neutral Slate
COLOR_MUTED = "#94A3B8"

TENURE_ORDER = [
    "0-6m (Onboarding)",
    "7-12m (Early)",
    "13-24m (Growing)",
    "25-48m (Established)",
    "49+m (Loyal)",
]

CONTRACT_ORDER = ["Month-to-month", "One year", "Two year"]
INTERNET_ORDER = ["Fiber optic", "DSL", "No"]


st.set_page_config(
    page_title="Telco Customer Churn Analysis",
    page_icon="📡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Subtle custom CSS for crisp executive KPI cards and clean typography
st.markdown(
    """
    <style>
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2rem;
        }
        div[data-testid="stMetric"] {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 14px 18px;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        }
        div[data-testid="stMetricLabel"] {
            font-size: 0.85rem;
            font-weight: 600;
            color: #475569;
        }
        div[data-testid="stMetricValue"] {
            font-size: 1.75rem;
            font-weight: 700;
            color: #0F172A;
        }
        .insight-banner {
            background: linear-gradient(90deg, #EFF6FF 0%, #F8FAFC 100%);
            border-left: 4px solid #2563EB;
            border-radius: 6px;
            padding: 12px 16px;
            margin-bottom: 1rem;
            color: #1E293B;
            font-size: 0.92rem;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


def ensure_database() -> Path:
    """Ensure telco.db exists; generate it automatically via ETL if missing."""
    if not DB_PATH.exists():
        with st.spinner("Building local SQLite database via ETL pipeline..."):
            run_etl()
    return DB_PATH


@st.cache_data(ttl=300)
def load_customers_data(db_path_str: str) -> pd.DataFrame:
    """Load the cleaned customer dataset from SQLite."""
    with sqlite3.connect(db_path_str) as conn:
        df = pd.read_sql_query("SELECT * FROM customers", conn)
    return df


@st.cache_data(ttl=300)
def load_audit_log(db_path_str: str) -> pd.DataFrame:
    """Load ETL audit metadata from SQLite."""
    with sqlite3.connect(db_path_str) as conn:
        return pd.read_sql_query("SELECT * FROM etl_audit_log", conn)


@st.cache_data(ttl=300)
def load_sql_queries(sql_path_str: str) -> List[Tuple[str, str]]:
    """Parse named analytical SQL queries from sql/queries.sql."""
    raw_sql = Path(sql_path_str).read_text(encoding="utf-8")
    blocks = raw_sql.split(";")
    parsed: List[Tuple[str, str]] = []

    titles = [
        "1. Contract x Internet Pareto Analysis (Revenue at Risk)",
        "2. Customer Lifecycle Cohort Decay (Tenure Curve)",
        "3. Product Stickiness & Protective Add-on Bundling",
        "4. Payment Friction x Support Escalation Risk Matrix",
        "5. Proactive Retention Target List (Top High-Value At-Risk Accounts)",
    ]

    for block in blocks:
        lines = [line for line in block.strip().splitlines() if line.strip()]
        executable_lines = [line for line in lines if not line.strip().startswith("--")]
        if not executable_lines:
            continue
        idx = len(parsed)
        title = titles[idx] if idx < len(titles) else f"Query {idx + 1}"
        parsed.append((title, block.strip() + ";"))

    return parsed


@st.cache_data(ttl=300)
def execute_sql_query(db_path_str: str, query: str) -> pd.DataFrame:
    """Execute a read-only analytical SQL query against SQLite."""
    with sqlite3.connect(db_path_str) as conn:
        return pd.read_sql_query(query, conn)


def style_plotly_layout(fig: go.Figure, height: int = 380) -> go.Figure:
    """Apply consistent, clean executive styling to all Plotly figures."""
    fig.update_layout(
        height=height,
        margin=dict(l=20, r=20, t=45, b=20),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, -apple-system, BlinkMacSystemFont, sans-serif", color="#0F172A"),
        title_font=dict(size=15, color="#0F172A"),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1.0,
            bgcolor="rgba(0,0,0,0)",
        ),
    )
    fig.update_xaxes(showgrid=False, linecolor="#CBD5E1")
    fig.update_yaxes(gridcolor="#E2E8F0", zerolinecolor="#CBD5E1")
    return fig


def render_sidebar(df: pd.DataFrame, audit_df: pd.DataFrame) -> pd.DataFrame:
    """Render interactive sidebar filters and return the filtered dataframe."""
    st.sidebar.title("📡 Filter Controls")
    st.sidebar.caption("Slice customer segments in real time to isolate churn drivers.")

    contracts = st.sidebar.multiselect(
        "Contract Type",
        options=CONTRACT_ORDER,
        default=CONTRACT_ORDER,
    )

    internet_services = st.sidebar.multiselect(
        "Internet Service",
        options=INTERNET_ORDER,
        default=INTERNET_ORDER,
    )

    payment_options = sorted(df["payment_method"].unique().tolist())
    payments = st.sidebar.multiselect(
        "Payment Method",
        options=payment_options,
        default=payment_options,
    )

    tenure_segments = st.sidebar.multiselect(
        "Tenure Segment",
        options=TENURE_ORDER,
        default=TENURE_ORDER,
    )

    region_options = sorted(df["region"].unique().tolist())
    regions = st.sidebar.multiselect(
        "Region",
        options=region_options,
        default=region_options,
    )

    filtered = df[
        df["contract_type"].isin(contracts)
        & df["internet_service"].isin(internet_services)
        & df["payment_method"].isin(payments)
        & df["tenure_segment"].isin(tenure_segments)
        & df["region"].isin(regions)
    ].copy()

    st.sidebar.divider()
    st.sidebar.subheader("Database & ETL Status")
    if not audit_df.empty:
        row = audit_df.iloc[0]
        st.sidebar.markdown(
            f"""
            - **Source:** `data/telco.db` (SQLite)
            - **Clean Records:** `{int(row['clean_rows']):,}`
            - **Duplicates Removed:** `{int(row['duplicates_removed'])}`
            - **Imputed Charges:** `{int(row['missing_total_charges_imputed'])}`
            - **Last ETL Run (UTC):** `{row['run_timestamp_utc']}`
            """
        )

    return filtered


def render_kpis(filtered: pd.DataFrame, full_df: pd.DataFrame) -> None:
    """Render top-level executive KPI cards with baseline comparison deltas."""
    total_customers = len(filtered)
    churned_customers = int(filtered["churn_flag"].sum())
    churn_rate = float(filtered["churn_flag"].mean() * 100.0)
    arpu = float(filtered["monthly_charges"].mean())
    total_mrr = float(filtered["monthly_charges"].sum())
    churned_mrr = float(filtered["churned_mrr"].sum())
    rev_churn_pct = (churned_mrr / total_mrr * 100.0) if total_mrr > 0 else 0.0
    avg_tenure = float(filtered["tenure_months"].mean())

    base_churn_rate = float(full_df["churn_flag"].mean() * 100.0)
    base_arpu = float(full_df["monthly_charges"].mean())
    base_tenure = float(full_df["tenure_months"].mean())

    is_filtered = len(filtered) < len(full_df)

    c1, c2, c3, c4, c5 = st.columns(5)

    with c1:
        share_pct = total_customers / len(full_df) * 100.0
        st.metric(
            label="Customers in Scope",
            value=f"{total_customers:,}",
            delta=f"{share_pct:.1f}% of base" if is_filtered else f"{churned_customers:,} churned",
            delta_color="off",
        )

    with c2:
        delta_churn = churn_rate - base_churn_rate
        st.metric(
            label="Customer Churn Rate",
            value=f"{churn_rate:.2f}%",
            delta=f"{delta_churn:+.2f} pp vs avg" if is_filtered else f"{churned_customers:,} lost accounts",
            delta_color="inverse" if is_filtered else "off",
        )

    with c3:
        delta_arpu = arpu - base_arpu
        st.metric(
            label="ARPU (Monthly)",
            value=f"${arpu:,.2f}",
            delta=f"${delta_arpu:+.2f} vs avg" if is_filtered else f"Avg tenure: {avg_tenure:.1f}m",
            delta_color="normal" if is_filtered else "off",
        )

    with c4:
        st.metric(
            label="Total MRR",
            value=f"${total_mrr:,.0f}",
            delta=f"${total_mrr * 12 / 1e6:.2f}M ARR",
            delta_color="off",
        )

    with c5:
        delta_tenure = avg_tenure - base_tenure
        st.metric(
            label="Churned MRR (At Risk)",
            value=f"${churned_mrr:,.0f}",
            delta=f"{rev_churn_pct:.1f}% rev churn" if not is_filtered else f"{rev_churn_pct:.1f}% rev churn ({delta_tenure:+.1f}m tenure)",
            delta_color="inverse" if rev_churn_pct > 25 else "off",
        )


def render_overview_tab(filtered: pd.DataFrame) -> None:
    """Tab 1: Core executive churn drivers, revenue-at-risk heatmap, and tenure decay."""
    # Dynamic executive callout
    top_seg = (
        filtered.groupby(["contract_type", "internet_service"], as_index=False)
        .agg(
            customers=("customer_id", "count"),
            churn_rate=("churn_flag", lambda s: s.mean() * 100.0),
            churned_mrr=("churned_mrr", "sum"),
        )
        .sort_values("churned_mrr", ascending=False)
    )
    if not top_seg.empty:
        top = top_seg.iloc[0]
        total_lost = filtered["churned_mrr"].sum()
        share = (top["churned_mrr"] / total_lost * 100.0) if total_lost > 0 else 0.0
        st.markdown(
            f"""
            <div class="insight-banner">
                <strong>Primary Revenue-at-Risk Driver:</strong>
                <b>{top['contract_type']} × {top['internet_service']}</b> accounts for
                <b>${top['churned_mrr']:,.0f}/mo</b> in churned MRR (<b>{share:.1f}%</b> of total lost revenue)
                with a <b>{top['churn_rate']:.1f}%</b> churn rate across {int(top['customers']):,} customers.
            </div>
            """,
            unsafe_allow_html=True,
        )

    col_left, col_right = st.columns(2)

    # Chart 1: Churn Rate & Churned MRR by Contract Type
    with col_left:
        contract_agg = (
            filtered.groupby("contract_type", as_index=False)
            .agg(
                customers=("customer_id", "count"),
                churn_rate=("churn_flag", lambda s: round(s.mean() * 100.0, 2)),
                churned_mrr=("churned_mrr", "sum"),
            )
        )
        contract_agg["contract_type"] = pd.Categorical(
            contract_agg["contract_type"], categories=CONTRACT_ORDER, ordered=True
        )
        contract_agg = contract_agg.sort_values("contract_type")

        fig_contract = make_subplots(specs=[[{"secondary_y": True}]])
        fig_contract.add_trace(
            go.Bar(
                x=contract_agg["contract_type"],
                y=contract_agg["churn_rate"],
                name="Churn Rate (%)",
                marker_color=[COLOR_DANGER, COLOR_WARNING, COLOR_SUCCESS][: len(contract_agg)],
                text=[f"{v:.1f}%" for v in contract_agg["churn_rate"]],
                textposition="outside",
                hovertemplate="<b>%{x}</b><br>Churn Rate: %{y:.2f}%<extra></extra>",
            ),
            secondary_y=False,
        )
        fig_contract.add_trace(
            go.Scatter(
                x=contract_agg["contract_type"],
                y=contract_agg["churned_mrr"],
                name="Churned MRR ($)",
                mode="lines+markers",
                line=dict(color=COLOR_PRIMARY, width=3),
                marker=dict(size=9),
                hovertemplate="<b>%{x}</b><br>Churned MRR: $%{y:,.0f}<extra></extra>",
            ),
            secondary_y=True,
        )
        fig_contract.update_layout(title="Churn Rate & Lost MRR by Contract Type")
        fig_contract.update_yaxes(title_text="Churn Rate (%)", range=[0, max(contract_agg["churn_rate"].max() * 1.25, 10)], secondary_y=False)
        fig_contract.update_yaxes(title_text="Churned MRR ($)", showgrid=False, secondary_y=True)
        style_plotly_layout(fig_contract)
        st.plotly_chart(fig_contract, use_container_width=True)

    # Chart 2: Heatmap Contract x Internet Service
    with col_right:
        pivot_rate = (
            filtered.pivot_table(
                index="contract_type",
                columns="internet_service",
                values="churn_flag",
                aggfunc=lambda s: round(s.mean() * 100.0, 1),
            )
            .reindex(index=[c for c in CONTRACT_ORDER if c in filtered["contract_type"].unique()])
            .reindex(columns=[i for i in INTERNET_ORDER if i in filtered["internet_service"].unique()])
        )
        pivot_mrr = (
            filtered.pivot_table(
                index="contract_type",
                columns="internet_service",
                values="churned_mrr",
                aggfunc="sum",
            )
            .reindex(index=pivot_rate.index, columns=pivot_rate.columns)
            .fillna(0.0)
        )

        text_matrix = [
            [
                f"{pivot_rate.iloc[r, c]:.1f}%<br>(${pivot_mrr.iloc[r, c]/1000:.1f}k)"
                if pd.notna(pivot_rate.iloc[r, c])
                else "—"
                for c in range(pivot_rate.shape[1])
            ]
            for r in range(pivot_rate.shape[0])
        ]

        fig_heat = go.Figure(
            data=go.Heatmap(
                z=pivot_rate.values,
                x=pivot_rate.columns.tolist(),
                y=pivot_rate.index.tolist(),
                text=text_matrix,
                texttemplate="%{text}",
                textfont=dict(size=12),
                colorscale="Reds",
                zmin=0,
                zmax=70,
                colorbar=dict(title="Churn %"),
                hovertemplate="Contract: %{y}<br>Internet: %{x}<br>Churn Rate: %{z:.1f}%<extra></extra>",
            )
        )
        fig_heat.update_layout(
            title="Churn Hotspot Matrix: Contract × Internet (Rate & Lost MRR)",
            xaxis_title="Internet Service",
            yaxis_title="Contract Type",
        )
        style_plotly_layout(fig_heat)
        st.plotly_chart(fig_heat, use_container_width=True)

    col_left2, col_right2 = st.columns(2)

    # Chart 3: Tenure Cohort Decay
    with col_left2:
        tenure_agg = (
            filtered.groupby(["tenure_segment_order", "tenure_segment"], as_index=False)
            .agg(
                customers=("customer_id", "count"),
                churn_rate=("churn_flag", lambda s: round(s.mean() * 100.0, 2)),
                churned_mrr=("churned_mrr", "sum"),
            )
            .sort_values("tenure_segment_order")
        )

        fig_tenure = make_subplots(specs=[[{"secondary_y": True}]])
        fig_tenure.add_trace(
            go.Bar(
                x=tenure_agg["tenure_segment"],
                y=tenure_agg["customers"],
                name="Total Customers",
                marker_color="#CBD5E1",
                hovertemplate="<b>%{x}</b><br>Customers: %{y:,}<extra></extra>",
            ),
            secondary_y=False,
        )
        fig_tenure.add_trace(
            go.Scatter(
                x=tenure_agg["tenure_segment"],
                y=tenure_agg["churn_rate"],
                name="Churn Rate (%)",
                mode="lines+markers+text",
                text=[f"{v:.1f}%" for v in tenure_agg["churn_rate"]],
                textposition="top center",
                line=dict(color=COLOR_DANGER, width=3),
                marker=dict(size=9),
                hovertemplate="<b>%{x}</b><br>Churn Rate: %{y:.2f}%<extra></extra>",
            ),
            secondary_y=True,
        )
        fig_tenure.update_layout(title="Lifecycle Cohort Decay Across Tenure Segments")
        fig_tenure.update_yaxes(title_text="Customer Count", secondary_y=False)
        fig_tenure.update_yaxes(
            title_text="Churn Rate (%)",
            range=[0, max(tenure_agg["churn_rate"].max() * 1.25, 10)],
            showgrid=False,
            secondary_y=True,
        )
        style_plotly_layout(fig_tenure)
        st.plotly_chart(fig_tenure, use_container_width=True)

    # Chart 4: Monthly Charges Distribution (Churned vs Retained)
    with col_right2:
        fig_arpu = px.histogram(
            filtered,
            x="monthly_charges",
            color="churn_label",
            barmode="overlay",
            nbins=28,
            opacity=0.68,
            color_discrete_map={"Churned": COLOR_DANGER, "Retained": COLOR_PRIMARY},
            labels={
                "monthly_charges": "Monthly Charges / ARPU ($)",
                "churn_label": "Status",
            },
            title="Monthly Charges (ARPU) Distribution: Churned vs. Retained",
        )
        fig_arpu.update_yaxes(title_text="Customer Count")
        style_plotly_layout(fig_arpu)
        st.plotly_chart(fig_arpu, use_container_width=True)


def render_stickiness_tab(filtered: pd.DataFrame) -> None:
    """Tab 2: Product bundling stickiness, payment friction, and support escalation."""
    col1, col2 = st.columns(2)

    # Chart 1: Protective Add-ons Impact on Internet Subscribers
    with col1:
        inet_df = filtered[filtered["internet_service"] != "No"].copy()
        if inet_df.empty:
            st.info("Select DSL or Fiber optic internet service to view protective add-on stickiness.")
        else:
            inet_df["protection_bundle"] = "No Protective Add-ons"
            one_mask = (inet_df["tech_support"] == "Yes") ^ (inet_df["online_security"] == "Yes")
            both_mask = (inet_df["tech_support"] == "Yes") & (inet_df["online_security"] == "Yes")
            inet_df.loc[one_mask, "protection_bundle"] = "One Protective Add-on"
            inet_df.loc[both_mask, "protection_bundle"] = "Both Security & Support"

            bundle_order = [
                "No Protective Add-ons",
                "One Protective Add-on",
                "Both Security & Support",
            ]
            bundle_agg = (
                inet_df.groupby(["internet_service", "protection_bundle"], as_index=False)
                .agg(
                    customers=("customer_id", "count"),
                    churn_rate=("churn_flag", lambda s: round(s.mean() * 100.0, 2)),
                    arpu=("monthly_charges", "mean"),
                )
            )
            bundle_agg["protection_bundle"] = pd.Categorical(
                bundle_agg["protection_bundle"], categories=bundle_order, ordered=True
            )
            bundle_agg = bundle_agg.sort_values("protection_bundle")

            fig_bundle = px.bar(
                bundle_agg,
                x="protection_bundle",
                y="churn_rate",
                color="internet_service",
                barmode="group",
                text=bundle_agg["churn_rate"].apply(lambda v: f"{v:.1f}%"),
                color_discrete_map={"Fiber optic": COLOR_DANGER, "DSL": COLOR_PRIMARY},
                labels={
                    "protection_bundle": "Protective Bundle (Tech Support & Security)",
                    "churn_rate": "Churn Rate (%)",
                    "internet_service": "Internet Tier",
                },
                title="Product Stickiness: Protective Add-ons Slash Churn",
            )
            fig_bundle.update_traces(textposition="outside")
            fig_bundle.update_yaxes(range=[0, max(bundle_agg["churn_rate"].max() * 1.25, 10)])
            style_plotly_layout(fig_bundle)
            st.plotly_chart(fig_bundle, use_container_width=True)

    # Chart 2: Payment Method Churn Rate & Autopay Effect
    with col2:
        pay_agg = (
            filtered.groupby("payment_method", as_index=False)
            .agg(
                customers=("customer_id", "count"),
                churn_rate=("churn_flag", lambda s: round(s.mean() * 100.0, 2)),
                churned_mrr=("churned_mrr", "sum"),
            )
            .sort_values("churn_rate", ascending=True)
        )
        pay_agg["bar_color"] = pay_agg["payment_method"].apply(
            lambda m: COLOR_DANGER if m == "Electronic check" else COLOR_PRIMARY
        )

        fig_pay = go.Figure(
            go.Bar(
                y=pay_agg["payment_method"],
                x=pay_agg["churn_rate"],
                orientation="h",
                marker_color=pay_agg["bar_color"],
                text=[
                    f"{r:.1f}% (${m/1000:.1f}k MRR)"
                    for r, m in zip(pay_agg["churn_rate"], pay_agg["churned_mrr"])
                ],
                textposition="outside",
                hovertemplate="<b>%{y}</b><br>Churn Rate: %{x:.2f}%<extra></extra>",
            )
        )
        fig_pay.update_layout(
            title="Churn Rate & Lost MRR by Payment Method",
            xaxis_title="Churn Rate (%)",
            xaxis=dict(range=[0, max(pay_agg["churn_rate"].max() * 1.38, 10)]),
        )
        style_plotly_layout(fig_pay)
        st.plotly_chart(fig_pay, use_container_width=True)

    col3, col4 = st.columns(2)

    # Chart 3: Support Ticket Escalation Curve
    with col3:
        ticket_df = filtered.copy()
        ticket_df["ticket_bucket"] = pd.cut(
            ticket_df["support_tickets_90d"],
            bins=[-1, 0, 1, 2, 3, 20],
            labels=["0 Tickets", "1 Ticket", "2 Tickets", "3 Tickets", "4+ Tickets"],
        ).astype(str)
        bucket_order = ["0 Tickets", "1 Ticket", "2 Tickets", "3 Tickets", "4+ Tickets"]

        ticket_agg = (
            ticket_df.groupby("ticket_bucket", as_index=False)
            .agg(
                customers=("customer_id", "count"),
                churn_rate=("churn_flag", lambda s: round(s.mean() * 100.0, 2)),
            )
        )
        ticket_agg["ticket_bucket"] = pd.Categorical(
            ticket_agg["ticket_bucket"], categories=bucket_order, ordered=True
        )
        ticket_agg = ticket_agg.sort_values("ticket_bucket")

        fig_tickets = px.line(
            ticket_agg,
            x="ticket_bucket",
            y="churn_rate",
            markers=True,
            text=ticket_agg["churn_rate"].apply(lambda v: f"{v:.1f}%"),
            labels={
                "ticket_bucket": "Support Tickets (Last 90 Days)",
                "churn_rate": "Churn Rate (%)",
            },
            title="Support Escalation Impact on Customer Churn",
        )
        fig_tickets.update_traces(
            line=dict(color=COLOR_WARNING, width=3),
            marker=dict(size=10, color=COLOR_DANGER),
            textposition="top center",
        )
        fig_tickets.update_yaxes(range=[0, max(ticket_agg["churn_rate"].max() * 1.25, 10)])
        style_plotly_layout(fig_tickets)
        st.plotly_chart(fig_tickets, use_container_width=True)

    # Chart 4: Regional Summary
    with col4:
        region_agg = (
            filtered.groupby("region", as_index=False)
            .agg(
                customers=("customer_id", "count"),
                churn_rate=("churn_flag", lambda s: round(s.mean() * 100.0, 2)),
                arpu=("monthly_charges", lambda s: round(s.mean(), 2)),
                churned_mrr=("churned_mrr", lambda s: round(s.sum(), 2)),
            )
            .sort_values("churned_mrr", ascending=False)
        )

        fig_region = px.bar(
            region_agg,
            x="region",
            y="churned_mrr",
            color="churn_rate",
            color_continuous_scale="Blues",
            text=region_agg.apply(
                lambda r: f"${r['churned_mrr']/1000:.1f}k\n({r['churn_rate']:.1f}%)", axis=1
            ),
            labels={
                "region": "Region",
                "churned_mrr": "Churned MRR ($)",
                "churn_rate": "Churn %",
            },
            title="Churned MRR & Churn Rate by Geographic Region",
        )
        fig_region.update_traces(textposition="outside")
        fig_region.update_yaxes(range=[0, max(region_agg["churned_mrr"].max() * 1.28, 1000)])
        style_plotly_layout(fig_region)
        st.plotly_chart(fig_region, use_container_width=True)


def render_sql_tab(db_path: Path) -> None:
    """Tab 3: Interactive SQL Explorer running sql/queries.sql directly on telco.db."""
    st.subheader("Advanced Analytical SQL Explorer (`sql/queries.sql`)")
    st.caption(
        "Execute any of the 5 production SQL queries (CTEs & Window Functions) "
        "directly against `data/telco.db` and export the results to CSV."
    )

    if not SQL_QUERIES_PATH.exists():
        st.error(f"SQL file not found at {SQL_QUERIES_PATH}")
        return

    queries = load_sql_queries(str(SQL_QUERIES_PATH))
    query_map: Dict[str, str] = dict(queries)

    selected_title = st.selectbox(
        "Select Analytical SQL Query",
        options=list(query_map.keys()),
    )
    selected_sql = query_map[selected_title]

    with st.expander("View SQL Source Code (CTEs & Window Functions)", expanded=False):
        st.code(selected_sql, language="sql")

    result_df = execute_sql_query(str(db_path), selected_sql)
    st.dataframe(result_df, width="stretch", hide_index=True)

    csv_bytes = result_df.to_csv(index=False).encode("utf-8")
    safe_filename = (
        selected_title.split(".")[0].strip() + "_telco_churn_query_results.csv"
    )
    st.download_button(
        label="⬇️ Download Query Results (CSV)",
        data=csv_bytes,
        file_name=safe_filename,
        mime="text/csv",
    )


def main() -> None:
    db_path = ensure_database()
    full_df = load_customers_data(str(db_path))
    audit_df = load_audit_log(str(db_path))

    # Header
    st.title("📡 Telco Customer Churn Analysis")
    st.caption(
        "Executive Revenue-at-Risk & Retention Intelligence Dashboard — Powered by Python ETL, SQLite, & Plotly"
    )

    filtered = render_sidebar(full_df, audit_df)

    if filtered.empty:
        st.warning(
            "No customer records match the selected sidebar filters. "
            "Please select at least one option in each filter category."
        )
        return

    render_kpis(filtered, full_df)
    st.markdown("")

    tab1, tab2, tab3 = st.tabs(
        [
            "📊 Executive Overview & Drivers",
            "🛡️ Product Stickiness & Friction",
            "🧠 Advanced SQL Insights & Target List",
        ]
    )

    with tab1:
        render_overview_tab(filtered)

    with tab2:
        render_stickiness_tab(filtered)

    with tab3:
        render_sql_tab(db_path)


if __name__ == "__main__":
    main()
