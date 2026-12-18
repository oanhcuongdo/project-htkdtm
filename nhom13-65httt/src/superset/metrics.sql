-- Semantic layer bổ sung cho Apache Superset. Chạy sau init_database.sql.
-- Giữ user_id trên mọi view để hỗ trợ Row Level Security khi nhúng dashboard.

CREATE OR REPLACE VIEW vw_bi_cashflow_daily AS
WITH daily AS (
    SELECT user_id, full_date,
           SUM(CASE WHEN direction = 'INCOME' THEN amount ELSE 0 END) AS total_income,
           SUM(CASE WHEN direction = 'EXPENSE' THEN abs_amount ELSE 0 END) AS total_expense,
           COUNT(*) FILTER (WHERE direction IN ('INCOME', 'EXPENSE')) AS transaction_count
    FROM vw_clean_transactions
    GROUP BY user_id, full_date
)
SELECT user_id, full_date, total_income, total_expense,
       total_income - total_expense AS net_cashflow,
       SUM(total_income - total_expense) OVER (
           PARTITION BY user_id ORDER BY full_date
           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ) AS cumulative_net_cashflow,
       transaction_count
FROM daily;

CREATE OR REPLACE VIEW vw_bi_category_spending AS
SELECT user_id, report_month, parent_category, category_name, monthly_budget,
       actual_spent, over_budget_amount, over_budget_pct, is_over_budget,
       CASE WHEN SUM(actual_spent) OVER (PARTITION BY user_id, report_month) = 0 THEN 0
            ELSE ROUND(actual_spent * 100.0 /
                 SUM(actual_spent) OVER (PARTITION BY user_id, report_month), 2)
       END AS spending_share_pct
FROM vw_category_budget_monitoring;

CREATE OR REPLACE VIEW vw_bi_forecast_variance AS
WITH actual_daily AS (
    SELECT user_id,
           full_date AS record_date,
           SUM(abs_amount) AS actual_spending
    FROM vw_clean_transactions
    WHERE direction = 'EXPENSE'
    GROUP BY user_id, full_date
),
forecast_daily AS (
    SELECT DISTINCT ON (user_id, forecast_date)
           user_id,
           forecast_date AS record_date,
           predicted_amount AS predicted_spending,
           lower_bound,
           upper_bound
    FROM ai_spending_forecast
    WHERE category_id IS NULL
    ORDER BY user_id, forecast_date, run_date DESC
)
SELECT COALESCE(a.user_id, f.user_id) AS user_id,
       COALESCE(a.record_date, f.record_date) AS record_date,
       a.actual_spending,
       f.predicted_spending,
       f.lower_bound,
       f.upper_bound,
       CASE
           WHEN a.actual_spending IS NOT NULL AND f.predicted_spending IS NOT NULL THEN 'Đối chiếu Thực tế & Dự báo'
           WHEN a.actual_spending IS NOT NULL THEN 'Thực tế'
           ELSE 'Dự báo AI (30 ngày)'
       END AS series_type,
       CASE WHEN a.actual_spending IS NOT NULL AND f.predicted_spending IS NOT NULL
            THEN a.actual_spending - f.predicted_spending END AS actual_minus_forecast,
       CASE WHEN a.actual_spending IS NOT NULL AND f.predicted_spending IS NOT NULL
                  AND f.predicted_spending <> 0
            THEN ROUND((a.actual_spending - f.predicted_spending) * 100.0 /
                       f.predicted_spending, 2)
       END AS forecast_error_pct
FROM actual_daily a
FULL OUTER JOIN forecast_daily f
    ON a.user_id = f.user_id AND a.record_date = f.record_date;

CREATE OR REPLACE VIEW vw_bi_anomaly_rate AS
SELECT user_id, full_date,
       COUNT(*) FILTER (WHERE direction IN ('INCOME', 'EXPENSE')) AS eligible_transaction_count,
       COUNT(*) FILTER (WHERE direction IN ('INCOME', 'EXPENSE') AND is_anomaly) AS anomaly_count,
       ROUND(
           COUNT(*) FILTER (WHERE direction IN ('INCOME', 'EXPENSE') AND is_anomaly) * 100.0 /
           NULLIF(COUNT(*) FILTER (WHERE direction IN ('INCOME', 'EXPENSE')), 0), 2
       ) AS anomaly_rate_pct
FROM vw_clean_transactions
GROUP BY user_id, full_date;

-- Metrics gợi ý (Aggregate SQL expression trong Superset):
-- Tổng thu: SUM(total_income) trên vw_bi_cashflow_daily
-- Tổng chi: SUM(total_expense) trên vw_bi_cashflow_daily
-- Dòng tiền ròng: SUM(net_cashflow) trên vw_bi_cashflow_daily
-- Tỷ lệ tiết kiệm: SUM(net_savings) * 100.0 / NULLIF(SUM(total_income), 0)
-- Sai số dự báo: AVG(forecast_error_pct), chỉ trên dòng có actual và predicted
-- Tỷ lệ bất thường: SUM(anomaly_count) * 100.0 / NULLIF(SUM(eligible_transaction_count), 0)
