"""Add safe KPI views for D1, D2 and D3 Superset dashboards."""

from typing import Sequence, Union

from alembic import op

revision: str = "g1a2b3c4d5e6"
down_revision: Union[str, Sequence[str], None] = "f0a1b2c3d4e5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE OR REPLACE VIEW analytics.v_bi_d1_dataset_supply AS
        SELECT
            c.course_key,
            c.course_natural_key,
            c.title,
            d.date_key,
            d.calendar_date,
            c.source_name,
            NULL::bigint AS model_key,
            NULL::text AS model_name,
            c.offer_type,
            c.approval_status,
            cat.category_key,
            cat.category_name,
            c.is_current,
            (c.approval_status = 'approved') AS is_approved,
            NULL::numeric AS skill_coverage_rate,
            NULL::numeric AS missing_field_rate,
            'chưa đủ dữ liệu'::text AS skill_coverage_status,
            'chưa đủ dữ liệu'::text AS missing_field_status,
            (SELECT COUNT(*) FROM analytics.etl_batch_logs b
             WHERE b.status = 'failed') AS failed_batch_count
        FROM analytics.dim_course c
        LEFT JOIN analytics.dim_date d
          ON d.calendar_date = c.effective_from::date
        LEFT JOIN LATERAL (
            SELECT dc.category_key, dc.category_name
            FROM analytics.bridge_course_category bc
            JOIN analytics.dim_category dc USING (category_key)
            WHERE bc.course_key = c.course_key AND bc.is_primary
            ORDER BY dc.category_key
            LIMIT 1
        ) cat ON TRUE
        WHERE c.is_current
    """)

    op.execute("""
        CREATE OR REPLACE VIEW analytics.v_bi_d2_business_operations AS
        SELECT
            d.calendar_date,
            f.date_key,
            f.course_key,
            c.course_natural_key,
            c.title,
            c.source_name,
            NULL::bigint AS model_key,
            NULL::text AS model_name,
            cat.category_key,
            cat.category_name,
            f.environment,
            COUNT(*) FILTER (WHERE f.transaction_type = 'PAYMENT') AS valid_payment_lines,
            SUM(f.signed_amount_minor) FILTER
                (WHERE f.transaction_type IN ('PAYMENT', 'REFUND')) AS net_cash_minor,
            'VND'::text AS currency_code,
            NULL::numeric AS view_to_purchase_7d_rate,
            'chưa đủ dữ liệu'::text AS view_to_purchase_7d_status
        FROM analytics.fact_cash_transaction f
        JOIN analytics.dim_date d USING (date_key)
        JOIN analytics.dim_course c USING (course_key)
        LEFT JOIN LATERAL (
            SELECT dc.category_key, dc.category_name
            FROM analytics.bridge_course_category bc
            JOIN analytics.dim_category dc USING (category_key)
            WHERE bc.course_key = c.course_key AND bc.is_primary
            ORDER BY dc.category_key
            LIMIT 1
        ) cat ON TRUE
        GROUP BY d.calendar_date, f.date_key, f.course_key,
                 c.course_natural_key, c.title, c.source_name,
                 cat.category_key, cat.category_name, f.environment
    """)

    op.execute("""
        CREATE OR REPLACE VIEW analytics.v_bi_d3_learning_ai AS
        WITH enrollment_daily AS (
            SELECT e.date_key, e.course_key,
                   COUNT(*) FILTER (WHERE e.enrollment_status IN ('active', 'completed')) AS enrollment_count,
                   COUNT(*) FILTER (WHERE e.enrollment_status IN ('active', 'completed')
                     AND ed.calendar_date <= CURRENT_DATE - 30) AS mature_30d_enrollment_count,
                   COUNT(*) FILTER (WHERE e.enrollment_status = 'completed'
                     AND ed.calendar_date <= CURRENT_DATE - 30
                     AND cd.calendar_date >= ed.calendar_date
                     AND cd.calendar_date <= ed.calendar_date + 30) AS completed_within_30d
            FROM analytics.fact_enrollment e
            JOIN analytics.dim_date ed ON ed.date_key = e.date_key
            LEFT JOIN analytics.dim_date cd ON cd.date_key = e.completed_date_key
            GROUP BY e.date_key, e.course_key
        ), learning_daily AS (
            SELECT date_key, course_key,
                   SUM(quiz_score_sum) AS quiz_score_sum,
                   SUM(quiz_score_count) AS quiz_score_count
            FROM analytics.fact_learning_daily
            GROUP BY date_key, course_key
        )
        SELECT d.calendar_date, d.date_key, c.course_key, c.course_natural_key,
               c.title, c.source_name, cat.category_key, cat.category_name,
               NULL::bigint AS model_key, NULL::text AS model_name,
               NULL::text AS model_version,
               COALESCE(e.enrollment_count, 0) AS enrollment_count,
               COALESCE(e.mature_30d_enrollment_count, 0) AS mature_30d_enrollment_count,
               COALESCE(e.completed_within_30d, 0) AS completed_within_30d,
               CASE WHEN COALESCE(e.mature_30d_enrollment_count, 0) = 0 THEN NULL
                    ELSE e.completed_within_30d::numeric / e.mature_30d_enrollment_count END AS completion_rate_30d,
               CASE WHEN COALESCE(e.mature_30d_enrollment_count, 0) = 0 THEN 'chưa đủ dữ liệu'
                    ELSE 'available' END AS completion_rate_30d_status,
               COALESCE(l.quiz_score_sum, 0) AS quiz_score_sum,
               COALESCE(l.quiz_score_count, 0) AS quiz_score_count,
               NULL::numeric AS ndcg_at_5,
               'chưa đủ dữ liệu'::text AS ndcg_at_5_status
        FROM analytics.dim_date d
        JOIN analytics.dim_course c ON c.is_current
        LEFT JOIN enrollment_daily e USING (date_key, course_key)
        LEFT JOIN learning_daily l USING (date_key, course_key)
        LEFT JOIN LATERAL (
            SELECT dc.category_key, dc.category_name
            FROM analytics.bridge_course_category bc
            JOIN analytics.dim_category dc USING (category_key)
            WHERE bc.course_key = c.course_key AND bc.is_primary
            ORDER BY dc.category_key
            LIMIT 1
        ) cat ON TRUE
        WHERE e.course_key IS NOT NULL OR l.course_key IS NOT NULL
    """)

    op.execute("""
        CREATE OR REPLACE VIEW analytics.v_bi_d3_recommendation AS
        SELECT d.calendar_date, d.date_key, c.course_key, c.course_natural_key,
               c.title, c.source_name, cat.category_key, cat.category_name,
               m.model_key, m.model_name, m.model_version,
               SUM(r.impression_count) AS impressions,
               SUM(r.click_count) AS clicks,
               CASE WHEN SUM(r.impression_count) = 0 THEN NULL
                    ELSE SUM(r.click_count)::numeric / SUM(r.impression_count) END AS ctr,
               CASE WHEN SUM(r.impression_count) = 0 THEN 'chưa đủ dữ liệu'
                    ELSE 'available' END AS ctr_status,
               NULL::numeric AS ndcg_at_5,
               'chưa đủ dữ liệu'::text AS ndcg_at_5_status
        FROM analytics.fact_recommendation_event r
        JOIN analytics.dim_date d USING (date_key)
        JOIN analytics.dim_course c USING (course_key)
        JOIN analytics.dim_model m USING (model_key)
        LEFT JOIN LATERAL (
            SELECT dc.category_key, dc.category_name
            FROM analytics.bridge_course_category bc
            JOIN analytics.dim_category dc USING (category_key)
            WHERE bc.course_key = c.course_key AND bc.is_primary
            ORDER BY dc.category_key
            LIMIT 1
        ) cat ON TRUE
        GROUP BY d.calendar_date, d.date_key, c.course_key,
                 c.course_natural_key, c.title, c.source_name,
                 cat.category_key, cat.category_name,
                 m.model_key, m.model_name, m.model_version
    """)


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS analytics.v_bi_d3_recommendation")
    op.execute("DROP VIEW IF EXISTS analytics.v_bi_d3_learning_ai")
    op.execute("DROP VIEW IF EXISTS analytics.v_bi_d2_business_operations")
    op.execute("DROP VIEW IF EXISTS analytics.v_bi_d1_dataset_supply")
