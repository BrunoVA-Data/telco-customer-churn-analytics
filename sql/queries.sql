-- ============================================================================
-- Telco Customer Churn Analysis - Advanced Analytical SQL Queries (SQLite)
-- ============================================================================
-- Database: data/telco.db (table: customers)
-- Techniques: Multi-step CTEs, Window Functions (RANK, DENSE_RANK, ROW_NUMBER,
--             LAG, FIRST_VALUE, PERCENT_RANK, Running Totals / Pareto Share)
-- ============================================================================


-- ----------------------------------------------------------------------------
-- QUERY 1: Contract x Internet Micro-Segment Pareto Analysis (Revenue at Risk)
-- Business Question: Which combinations of contract type and internet service
--                    drive the majority of lost Monthly Recurring Revenue (MRR)?
-- ----------------------------------------------------------------------------
WITH segment_stats AS (
    SELECT
        contract_type,
        internet_service,
        COUNT(*) AS total_customers,
        SUM(churn_flag) AS churned_customers,
        ROUND(100.0 * AVG(churn_flag), 2) AS churn_rate_pct,
        ROUND(AVG(monthly_charges), 2) AS arpu,
        ROUND(SUM(monthly_charges), 2) AS total_mrr,
        ROUND(SUM(churned_mrr), 2) AS churned_mrr
    FROM customers
    GROUP BY contract_type, internet_service
),
ranked_segments AS (
    SELECT
        contract_type,
        internet_service,
        total_customers,
        churned_customers,
        churn_rate_pct,
        arpu,
        total_mrr,
        churned_mrr,
        RANK() OVER (ORDER BY churned_mrr DESC) AS mrr_loss_rank,
        ROUND(
            100.0 * churned_mrr / NULLIF(SUM(churned_mrr) OVER (), 0),
            2
        ) AS share_of_total_churned_mrr_pct,
        ROUND(
            100.0 * SUM(churned_mrr) OVER (
                ORDER BY churned_mrr DESC
                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
            ) / NULLIF(SUM(churned_mrr) OVER (), 0),
            2
        ) AS cumulative_churned_mrr_pct
    FROM segment_stats
)
SELECT
    mrr_loss_rank,
    contract_type,
    internet_service,
    total_customers,
    churned_customers,
    churn_rate_pct,
    arpu,
    churned_mrr,
    share_of_total_churned_mrr_pct,
    cumulative_churned_mrr_pct
FROM ranked_segments
ORDER BY mrr_loss_rank;


-- ----------------------------------------------------------------------------
-- QUERY 2: Customer Lifecycle Cohort Decay (Tenure Curve & Onboarding Cliff)
-- Business Question: How sharply does churn decline across tenure milestones,
--                    and how much churn occurs within the first 12 months?
-- ----------------------------------------------------------------------------
WITH tenure_metrics AS (
    SELECT
        tenure_segment_order,
        tenure_segment,
        COUNT(*) AS customers,
        SUM(churn_flag) AS churned_customers,
        ROUND(100.0 * AVG(churn_flag), 2) AS churn_rate_pct,
        ROUND(AVG(monthly_charges), 2) AS arpu,
        ROUND(SUM(churned_mrr), 2) AS churned_mrr
    FROM customers
    GROUP BY tenure_segment_order, tenure_segment
),
lifecycle_window AS (
    SELECT
        tenure_segment_order,
        tenure_segment,
        customers,
        churned_customers,
        churn_rate_pct,
        arpu,
        churned_mrr,
        LAG(churn_rate_pct) OVER (ORDER BY tenure_segment_order) AS prev_stage_churn_pct,
        FIRST_VALUE(churn_rate_pct) OVER (ORDER BY tenure_segment_order) AS onboarding_churn_pct,
        ROUND(
            100.0 * SUM(churned_customers) OVER (
                ORDER BY tenure_segment_order
                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
            ) / NULLIF(SUM(churned_customers) OVER (), 0),
            2
        ) AS cumulative_share_of_churners_pct
    FROM tenure_metrics
)
SELECT
    tenure_segment,
    customers,
    churned_customers,
    churn_rate_pct,
    ROUND(churn_rate_pct - prev_stage_churn_pct, 2) AS pp_change_vs_prev_stage,
    ROUND(churn_rate_pct - onboarding_churn_pct, 2) AS pp_change_vs_onboarding,
    arpu,
    churned_mrr,
    cumulative_share_of_churners_pct
FROM lifecycle_window
ORDER BY tenure_segment_order;


-- ----------------------------------------------------------------------------
-- QUERY 3: Product Stickiness & Protective Add-on Bundling (Internet Users)
-- Business Question: Does bundling Tech Support and Online Security measurably
--                    reduce churn compared to the internet tier baseline?
-- ----------------------------------------------------------------------------
WITH internet_cohorts AS (
    SELECT
        internet_service,
        CASE
            WHEN tech_support = 'Yes' AND online_security = 'Yes' THEN 'Both Security & Support'
            WHEN tech_support = 'Yes' OR online_security = 'Yes' THEN 'One Protective Add-on'
            ELSE 'No Protective Add-ons'
        END AS protection_bundle,
        COUNT(*) AS customers,
        SUM(churn_flag) AS churned_customers,
        ROUND(100.0 * AVG(churn_flag), 2) AS churn_rate_pct,
        ROUND(AVG(monthly_charges), 2) AS avg_arpu,
        ROUND(AVG(addon_count), 2) AS avg_total_addons,
        ROUND(SUM(churned_mrr), 2) AS churned_mrr
    FROM customers
    WHERE internet_service != 'No'
    GROUP BY internet_service, protection_bundle
),
with_tier_baseline AS (
    SELECT
        internet_service,
        protection_bundle,
        customers,
        churned_customers,
        churn_rate_pct,
        ROUND(
            100.0 * SUM(churned_customers) OVER (PARTITION BY internet_service)
            / NULLIF(SUM(customers) OVER (PARTITION BY internet_service), 0),
            2
        ) AS internet_tier_baseline_churn_pct,
        avg_arpu,
        avg_total_addons,
        churned_mrr,
        DENSE_RANK() OVER (
            PARTITION BY internet_service
            ORDER BY churn_rate_pct ASC
        ) AS retention_rank_in_tier
    FROM internet_cohorts
)
SELECT
    internet_service,
    retention_rank_in_tier,
    protection_bundle,
    customers,
    churn_rate_pct,
    internet_tier_baseline_churn_pct,
    ROUND(churn_rate_pct - internet_tier_baseline_churn_pct, 2) AS pp_vs_tier_baseline,
    avg_arpu,
    avg_total_addons,
    churned_mrr
FROM with_tier_baseline
ORDER BY internet_service, retention_rank_in_tier;


-- ----------------------------------------------------------------------------
-- QUERY 4: Payment Friction x Support Escalation Lift Analysis
-- Business Question: How do manual billing methods and recent support ticket
--                    spikes interact to amplify churn above the global baseline?
-- ----------------------------------------------------------------------------
WITH company_baseline AS (
    SELECT AVG(churn_flag) * 100.0 AS global_churn_rate_pct
    FROM customers
),
friction_matrix AS (
    SELECT
        payment_method,
        CASE
            WHEN support_tickets_90d = 0 THEN '0 Tickets'
            WHEN support_tickets_90d BETWEEN 1 AND 2 THEN '1-2 Tickets'
            ELSE '3+ Tickets (Escalated)'
        END AS support_tier,
        COUNT(*) AS customers,
        SUM(churn_flag) AS churned_customers,
        ROUND(100.0 * AVG(churn_flag), 2) AS churn_rate_pct,
        ROUND(AVG(monthly_charges), 2) AS arpu,
        ROUND(SUM(churned_mrr), 2) AS churned_mrr
    FROM customers
    GROUP BY payment_method, support_tier
),
scored_matrix AS (
    SELECT
        fm.*,
        ROUND(cb.global_churn_rate_pct, 2) AS global_churn_rate_pct,
        ROUND(fm.churn_rate_pct / NULLIF(cb.global_churn_rate_pct, 0), 2) AS churn_lift_vs_avg,
        NTILE(4) OVER (ORDER BY fm.churn_rate_pct DESC) AS risk_quartile
    FROM friction_matrix fm
    CROSS JOIN company_baseline cb
)
SELECT
    risk_quartile,
    payment_method,
    support_tier,
    customers,
    churn_rate_pct,
    global_churn_rate_pct,
    churn_lift_vs_avg,
    arpu,
    churned_mrr
FROM scored_matrix
ORDER BY churn_rate_pct DESC, churned_mrr DESC;


-- ----------------------------------------------------------------------------
-- QUERY 5: Proactive Retention Target List (Top High-Value At-Risk Active Users)
-- Business Question: Which currently active, high-ARPU customers in each region
--                    exhibit the strongest churn risk profile for CSM outreach?
-- ----------------------------------------------------------------------------
WITH active_scored AS (
    SELECT
        customer_id,
        region,
        contract_type,
        internet_service,
        payment_method,
        tenure_months,
        support_tickets_90d,
        monthly_charges,
        annualized_revenue,
        (
            CASE WHEN contract_type = 'Month-to-month' THEN 3 ELSE 0 END
            + CASE WHEN internet_service = 'Fiber optic' THEN 2 ELSE 0 END
            + CASE WHEN payment_method = 'Electronic check' THEN 2 ELSE 0 END
            + CASE WHEN tenure_months <= 12 THEN 2 ELSE 0 END
            + CASE WHEN tech_support = 'No' THEN 1 ELSE 0 END
            + CASE WHEN online_security = 'No' THEN 1 ELSE 0 END
            + CASE WHEN support_tickets_90d >= 2 THEN 2 ELSE 0 END
        ) AS risk_points,
        ROUND(
            PERCENT_RANK() OVER (ORDER BY monthly_charges ASC) * 100.0,
            1
        ) AS arpu_percentile
    FROM customers
    WHERE churn_flag = 0
),
regional_priority AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY region
            ORDER BY risk_points DESC, monthly_charges DESC, support_tickets_90d DESC
        ) AS region_priority_rank
    FROM active_scored
    WHERE risk_points >= 8
      AND arpu_percentile >= 70.0
)
SELECT
    region,
    region_priority_rank,
    customer_id,
    risk_points,
    arpu_percentile,
    monthly_charges,
    annualized_revenue,
    contract_type,
    internet_service,
    payment_method,
    tenure_months,
    support_tickets_90d
FROM regional_priority
WHERE region_priority_rank <= 5
ORDER BY region, region_priority_rank;
