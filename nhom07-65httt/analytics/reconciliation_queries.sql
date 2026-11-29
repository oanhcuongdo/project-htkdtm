
-- Independent, read-only reconciliation for D1-D3 datasets.
-- Run after Alembic head (including g1a2b3c4d5e6). Each row compares a
-- source-grain calculation with its Superset view. NULL means source missing,
-- never numeric zero. D2 is intentionally restricted to SANDBOX / VND.

WITH checks AS (
    SELECT 'D1.approved_courses'::text AS kpi,
           (SELECT COUNT(DISTINCT course_key) FROM analytics.dim_course
            WHERE is_current AND approval_status = 'approved')::numeric AS source_value,
           (SELECT COUNT(DISTINCT course_key) FROM analytics.v_bi_d1_dataset_supply
            WHERE is_approved)::numeric AS dashboard_value
    UNION ALL
    SELECT 'D1.failed_batches',
           (SELECT COUNT(*) FROM analytics.etl_batch_logs WHERE status = 'failed')::numeric,
           (SELECT COALESCE(MAX(failed_batch_count), 0) FROM analytics.v_bi_d1_dataset_supply)::numeric
    UNION ALL
    SELECT 'D1.skill_coverage_unavailable', NULL::numeric,
           (SELECT MAX(skill_coverage_rate) FROM analytics.v_bi_d1_dataset_supply)
    UNION ALL
    SELECT 'D2.sandbox_payment_lines',
           (SELECT COUNT(*) FROM analytics.fact_cash_transaction
            WHERE environment = 'SANDBOX' AND transaction_type = 'PAYMENT')::numeric,
           (SELECT COALESCE(SUM(valid_payment_lines), 0)
            FROM analytics.v_bi_d2_business_operations WHERE environment = 'SANDBOX')::numeric
    UNION ALL
    SELECT 'D2.sandbox_net_cash_vnd',
           (SELECT COALESCE(SUM(signed_amount_minor), 0)
            FROM analytics.fact_cash_transaction
            WHERE environment = 'SANDBOX' AND currency_code = 'VND')::numeric,
           (SELECT COALESCE(SUM(net_cash_minor), 0)
            FROM analytics.v_bi_d2_business_operations
            WHERE environment = 'SANDBOX' AND currency_code = 'VND')::numeric
    UNION ALL
    SELECT 'D2.view_to_purchase_7d_unavailable', NULL::numeric,
           (SELECT MAX(view_to_purchase_7d_rate)
            FROM analytics.v_bi_d2_business_operations)
    UNION ALL
    SELECT 'D3.enrollment_count',
           (SELECT COUNT(*) FROM analytics.fact_enrollment
            WHERE enrollment_status IN ('active', 'completed'))::numeric,
           (SELECT COALESCE(SUM(enrollment_count), 0)
            FROM analytics.v_bi_d3_learning_ai)::numeric
    UNION ALL
    SELECT 'D3.completion_rate_30d',
           (SELECT CASE WHEN COUNT(*) FILTER (
                         WHERE e.enrollment_status IN ('active', 'completed')
                           AND enrolled.calendar_date <= CURRENT_DATE - 30) = 0
                       THEN NULL
                       ELSE COUNT(*) FILTER (
                           WHERE e.enrollment_status = 'completed'
                             AND enrolled.calendar_date <= CURRENT_DATE - 30
                             AND completed.calendar_date >= enrolled.calendar_date
                             AND completed.calendar_date <= enrolled.calendar_date + 30
                       )::numeric / COUNT(*) FILTER (
                           WHERE e.enrollment_status IN ('active', 'completed')
                             AND enrolled.calendar_date <= CURRENT_DATE - 30)
                  END
            FROM analytics.fact_enrollment e
            JOIN analytics.dim_date enrolled ON enrolled.date_key = e.date_key
            LEFT JOIN analytics.dim_date completed ON completed.date_key = e.completed_date_key),
           (SELECT CASE WHEN SUM(mature_30d_enrollment_count) = 0 THEN NULL
                        ELSE SUM(completed_within_30d)::numeric /
                             SUM(mature_30d_enrollment_count) END
            FROM analytics.v_bi_d3_learning_ai)
    UNION ALL
    SELECT 'D3.quiz_average',
           (SELECT CASE WHEN SUM(quiz_score_count) = 0 THEN NULL
                        ELSE SUM(quiz_score_sum) / SUM(quiz_score_count) END
            FROM analytics.fact_learning_daily),
           (SELECT CASE WHEN SUM(quiz_score_count) = 0 THEN NULL
                        ELSE SUM(quiz_score_sum) / SUM(quiz_score_count) END
            FROM analytics.v_bi_d3_learning_ai)
    UNION ALL
    SELECT 'D3.recommendation_ctr',
           (SELECT CASE WHEN SUM(impression_count) = 0 THEN NULL
                        ELSE SUM(click_count)::numeric / SUM(impression_count) END
            FROM analytics.fact_recommendation_event),
           (SELECT CASE WHEN SUM(impressions) = 0 THEN NULL
                        ELSE SUM(clicks)::numeric / SUM(impressions) END
            FROM analytics.v_bi_d3_recommendation)
    UNION ALL
    SELECT 'D3.ndcg_at_5_unavailable', NULL::numeric,
           (SELECT MAX(ndcg_at_5) FROM analytics.v_bi_d3_recommendation)
)
SELECT kpi, source_value, dashboard_value,
       CASE WHEN source_value IS NULL AND dashboard_value IS NULL
              AND kpi LIKE '%unavailable' THEN 'UNAVAILABLE_AS_EXPECTED'
            WHEN source_value IS NULL OR dashboard_value IS NULL THEN 'MISMATCH_NULLABILITY'
            WHEN source_value = dashboard_value THEN 'MATCHED'
            ELSE 'MISMATCH' END AS reconciliation_status,
       CASE WHEN source_value IS NULL OR dashboard_value IS NULL THEN NULL
            ELSE dashboard_value - source_value END AS difference
FROM checks
ORDER BY kpi;
=======
-- SmartEdu D1/D2/D3 independent KPI reconciliation.
-- Recomputes values from source tables and compares them with the Superset views.
-- D2 uses SANDBOX, matching its dashboard's default environment filter. Other
-- dashboards use all environments. The checks cover full history (no time filter).
-- If dashboard filters are changed, apply the same predicates to both sides.
--
-- Run against PostgreSQL after the BI migration:
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f analytics/reconciliation_queries.sql
--
-- Ratio values are compared to six decimal places; count and amount values are exact.
-- The final columns summarize all returned comparisons. Zero mismatches means PASS.

WITH current_courses AS (
    SELECT *
    FROM (
        SELECT
            course.*,
            ROW_NUMBER() OVER (
                PARTITION BY course.course_natural_key
                ORDER BY course.effective_from DESC, course.course_key DESC
            ) AS current_rank
        FROM analytics.dim_course AS course
        WHERE course.is_current = TRUE
    ) AS ranked_courses
    WHERE current_rank = 1
),
d1_raw AS (
    SELECT
        COUNT(*) FILTER (WHERE approval_status = 'approved')::numeric AS approved_courses,
        COUNT(*) FILTER (
            WHERE approval_status = 'approved'
              AND EXISTS (
                  SELECT 1
                  FROM analytics.bridge_course_skill AS skill
                  WHERE skill.course_key = course.course_key
                    AND skill.is_verified = TRUE
              )
        )::numeric AS skill_covered_courses,
        SUM(
            CASE WHEN approval_status = 'approved' THEN
                (CASE WHEN description_present THEN 0 ELSE 1 END
                 + CASE WHEN provider IS NULL THEN 1 ELSE 0 END
                 + CASE WHEN level IS NULL THEN 1 ELSE 0 END
                 + CASE WHEN language IS NULL THEN 1 ELSE 0 END
                 + CASE WHEN NOT EXISTS (
                     SELECT 1
                     FROM analytics.bridge_course_skill AS skill
                     WHERE skill.course_key = course.course_key
                       AND skill.is_verified = TRUE
                 ) THEN 1 ELSE 0 END)
            END
        )::numeric AS missing_fields,
        COUNT(*) FILTER (
            WHERE approval_status = 'approved'
        )::numeric AS approved_course_denominator
    FROM current_courses AS course
),
d1_dashboard AS (
    SELECT
        COALESCE(SUM(approved_course_count), 0)::numeric AS approved_courses,
        AVG(skill_coverage_percent)::numeric AS skill_coverage_percent,
        AVG(missing_fields_percent)::numeric AS missing_fields_percent
    FROM analytics.v_bi_d1_dataset_supply
),
d1_batch_raw AS (
    SELECT COUNT(*)::numeric AS failed_batches
    FROM analytics.etl_batch_logs
    WHERE status = 'failed'
       OR rows_rejected > 0
),
d1_batch_dashboard AS (
    SELECT COALESCE(SUM(failed_batch_count), 0)::numeric AS failed_batches
    FROM analytics.v_bi_d1_batch_quality
),
d2_cash_raw AS (
    SELECT
        currency_code,
        COUNT(*) FILTER (
            WHERE transaction_type = 'PAYMENT'
        )::numeric AS payment_transactions,
        SUM(CASE
            WHEN transaction_type = 'PAYMENT' THEN signed_amount_minor
            ELSE 0
        END)::numeric AS gross_receipts_minor,
        SUM(CASE
            WHEN transaction_type = 'REFUND' THEN ABS(signed_amount_minor)
            ELSE 0
        END)::numeric AS refunds_minor,
        SUM(signed_amount_minor)::numeric AS net_receipts_minor
    FROM analytics.fact_cash_transaction
    WHERE environment = 'SANDBOX'
    GROUP BY currency_code
),
d2_cash_dashboard AS (
    SELECT
        currency_code,
        COALESCE(SUM(valid_order_count), 0)::numeric AS payment_transactions,
        SUM(gross_receipts_minor)::numeric AS gross_receipts_minor,
        SUM(refunds_minor)::numeric AS refunds_minor,
        SUM(net_receipts_minor)::numeric AS net_receipts_minor
    FROM analytics.v_bi_d2_cash_summary
    WHERE environment = 'SANDBOX'
    GROUP BY currency_code
),
d2_cash_checks AS (
    SELECT
        'D2 payment transactions'::text AS kpi,
        COALESCE(raw.currency_code, dashboard.currency_code)::text AS scope,
        raw.payment_transactions AS sql_value,
        dashboard.payment_transactions AS dashboard_value,
        raw.payment_transactions IS NOT DISTINCT FROM dashboard.payment_transactions AS matches
    FROM d2_cash_raw AS raw
    FULL OUTER JOIN d2_cash_dashboard AS dashboard USING (currency_code)

    UNION ALL

    SELECT
        'D2 gross receipts (minor units)',
        COALESCE(raw.currency_code, dashboard.currency_code),
        raw.gross_receipts_minor,
        dashboard.gross_receipts_minor,
        raw.gross_receipts_minor IS NOT DISTINCT FROM dashboard.gross_receipts_minor
    FROM d2_cash_raw AS raw
    FULL OUTER JOIN d2_cash_dashboard AS dashboard USING (currency_code)

    UNION ALL

    SELECT
        'D2 refunds (minor units)',
        COALESCE(raw.currency_code, dashboard.currency_code),
        raw.refunds_minor,
        dashboard.refunds_minor,
        raw.refunds_minor IS NOT DISTINCT FROM dashboard.refunds_minor
    FROM d2_cash_raw AS raw
    FULL OUTER JOIN d2_cash_dashboard AS dashboard USING (currency_code)

    UNION ALL

    SELECT
        'D2 net receipts (minor units)',
        COALESCE(raw.currency_code, dashboard.currency_code),
        raw.net_receipts_minor,
        dashboard.net_receipts_minor,
        raw.net_receipts_minor IS NOT DISTINCT FROM dashboard.net_receipts_minor
    FROM d2_cash_raw AS raw
    FULL OUTER JOIN d2_cash_dashboard AS dashboard USING (currency_code)
),
d2_conversion_raw AS (
    SELECT
        COUNT(*) FILTER (
            WHERE view_event.student_key IS NOT NULL
              AND date_dim.calendar_date <= CURRENT_DATE - INTERVAL '7 days'
        )::numeric AS eligible_views,
        COUNT(*) FILTER (
            WHERE view_event.student_key IS NOT NULL
              AND date_dim.calendar_date <= CURRENT_DATE - INTERVAL '7 days'
              AND EXISTS (
                  SELECT 1
                  FROM analytics.fact_cash_transaction AS payment
                  JOIN analytics.dim_date AS payment_date
                    ON payment_date.date_key = payment.date_key
                  WHERE payment.transaction_type = 'PAYMENT'
                    AND payment.course_key = view_event.course_key
                    AND payment.student_key = view_event.student_key
                    AND payment.environment = view_event.environment
                    AND payment_date.calendar_date >= date_dim.calendar_date
                    AND payment_date.calendar_date <= date_dim.calendar_date + INTERVAL '7 days'
              )
        )::numeric AS converted_views
    FROM analytics.fact_course_view_event AS view_event
    JOIN analytics.dim_date AS date_dim ON date_dim.date_key = view_event.date_key
    WHERE view_event.environment = 'SANDBOX'
),
d2_conversion_dashboard AS (
    SELECT
        SUM(eligible_view_count)::numeric AS eligible_views,
        SUM(converted_view_count)::numeric AS converted_views
    FROM analytics.v_bi_d2_conversion_7d
    WHERE environment = 'SANDBOX'
),
d3_learning_raw AS (
    SELECT
        COUNT(*)::numeric AS enrollments,
        COUNT(*) FILTER (
            WHERE enrolled_date.calendar_date <= CURRENT_DATE - INTERVAL '30 days'
        )::numeric AS mature_enrollments,
        COUNT(*) FILTER (
            WHERE enrolled_date.calendar_date <= CURRENT_DATE - INTERVAL '30 days'
              AND completed_date.calendar_date IS NOT NULL
              AND completed_date.calendar_date <= enrolled_date.calendar_date + INTERVAL '30 days'
        )::numeric AS completed_within_30_days
    FROM analytics.fact_enrollment AS enrollment
    JOIN analytics.dim_date AS enrolled_date ON enrolled_date.date_key = enrollment.date_key
    LEFT JOIN analytics.dim_date AS completed_date
      ON completed_date.date_key = enrollment.completed_date_key
),
d3_learning_dashboard AS (
    SELECT
        COALESCE(SUM(enrollment_count), 0)::numeric AS enrollments,
        SUM(mature_30d_enrollment_count)::numeric AS mature_enrollments,
        SUM(completed_within_30d_count)::numeric AS completed_within_30_days,
        CASE
            WHEN SUM(mature_30d_enrollment_count) = 0 THEN NULL
            ELSE 100.0 * SUM(completed_within_30d_count)::numeric
                 / NULLIF(SUM(mature_30d_enrollment_count), 0)
        END AS completion_percent
    FROM analytics.v_bi_d3_learning_summary
),
d3_quiz_raw AS (
    SELECT
        SUM(learning.quiz_score_sum)::numeric AS score_sum,
        SUM(learning.quiz_score_count)::numeric AS score_count
    FROM analytics.fact_learning_daily AS learning
    JOIN analytics.fact_enrollment AS enrollment
      ON enrollment.source_enrollment_key = learning.source_enrollment_key
     AND enrollment.course_key = learning.course_key
),
d3_quiz_dashboard AS (
    SELECT
        SUM(quiz_score_sum)::numeric AS score_sum,
        SUM(quiz_score_count)::numeric AS score_count
    FROM analytics.v_bi_d3_learning_summary
),
d3_ctr_raw AS (
    SELECT
        model.model_name,
        SUM(recommendation.impression_count)::numeric AS impressions,
        SUM(recommendation.click_count)::numeric AS clicks
    FROM analytics.fact_recommendation_event AS recommendation
    JOIN analytics.dim_model AS model ON model.model_key = recommendation.model_key
    GROUP BY model.model_name
),
d3_ctr_dashboard AS (
    SELECT
        model_name,
        SUM(impression_count)::numeric AS impressions,
        SUM(click_count)::numeric AS clicks
    FROM analytics.v_bi_d3_recommendation_ctr
    GROUP BY model_name
),
d3_ndcg_raw AS (
    SELECT
        model.model_name,
        SUM(evaluation.evaluated_profile_count)::numeric AS profiles,
        SUM(evaluation.ndcg_at_5 * evaluation.evaluated_profile_count)::numeric AS weighted_ndcg
    FROM analytics.fact_model_evaluation AS evaluation
    JOIN analytics.dim_model AS model ON model.model_key = evaluation.model_key
    GROUP BY model.model_name
),
d3_ndcg_dashboard AS (
    SELECT
        model_name,
        SUM(evaluated_profile_count)::numeric AS profiles,
        SUM(ndcg_at_5 * evaluated_profile_count)::numeric AS weighted_ndcg
    FROM analytics.v_bi_d3_ndcg_at_5
    GROUP BY model_name
),
checks AS (
    SELECT
        'D1 distinct approved courses'::text AS kpi,
        'all current courses'::text AS scope,
        COALESCE(raw.approved_courses, 0)::numeric AS sql_value,
        dashboard.approved_courses AS dashboard_value,
        COALESCE(raw.approved_courses, 0) IS NOT DISTINCT FROM dashboard.approved_courses AS matches
    FROM d1_raw AS raw CROSS JOIN d1_dashboard AS dashboard

    UNION ALL

    SELECT
        'D1 verified skill coverage (%)',
        'all approved current courses',
        100.0 * raw.skill_covered_courses / NULLIF(raw.approved_course_denominator, 0),
        dashboard.skill_coverage_percent,
        ROUND(100.0 * raw.skill_covered_courses / NULLIF(raw.approved_course_denominator, 0), 6)
            IS NOT DISTINCT FROM ROUND(dashboard.skill_coverage_percent, 6)
    FROM d1_raw AS raw CROSS JOIN d1_dashboard AS dashboard

    UNION ALL

    SELECT
        'D1 missing fields (%)',
        'five fields per approved current course',
        20.0 * raw.missing_fields / NULLIF(raw.approved_course_denominator, 0),
        dashboard.missing_fields_percent,
        ROUND(20.0 * raw.missing_fields / NULLIF(raw.approved_course_denominator, 0), 6)
            IS NOT DISTINCT FROM ROUND(dashboard.missing_fields_percent, 6)
    FROM d1_raw AS raw CROSS JOIN d1_dashboard AS dashboard

    UNION ALL

    SELECT
        'D1 failed ETL batches',
        'all batches',
        raw.failed_batches,
        dashboard.failed_batches,
        raw.failed_batches IS NOT DISTINCT FROM dashboard.failed_batches
    FROM d1_batch_raw AS raw CROSS JOIN d1_batch_dashboard AS dashboard

    UNION ALL

    SELECT kpi, scope, sql_value, dashboard_value, matches
    FROM d2_cash_checks

    UNION ALL

    SELECT
        'D2 view-to-payment conversion, 7 days (%)',
        'SANDBOX, mature identified views',
        100.0 * raw.converted_views / NULLIF(raw.eligible_views, 0),
        100.0 * dashboard.converted_views / NULLIF(dashboard.eligible_views, 0),
        ROUND(100.0 * raw.converted_views / NULLIF(raw.eligible_views, 0), 6)
            IS NOT DISTINCT FROM
        ROUND(100.0 * dashboard.converted_views / NULLIF(dashboard.eligible_views, 0), 6)
    FROM d2_conversion_raw AS raw CROSS JOIN d2_conversion_dashboard AS dashboard

    UNION ALL

    SELECT
        'D3 enrollments',
        'all environments',
        raw.enrollments,
        dashboard.enrollments,
        raw.enrollments IS NOT DISTINCT FROM dashboard.enrollments
    FROM d3_learning_raw AS raw CROSS JOIN d3_learning_dashboard AS dashboard

    UNION ALL

    SELECT
        'D3 cohort completion within 30 days (%)',
        'mature enrollments only',
        100.0 * raw.completed_within_30_days / NULLIF(raw.mature_enrollments, 0),
        dashboard.completion_percent,
        ROUND(100.0 * raw.completed_within_30_days / NULLIF(raw.mature_enrollments, 0), 6)
            IS NOT DISTINCT FROM ROUND(dashboard.completion_percent, 6)
    FROM d3_learning_raw AS raw CROSS JOIN d3_learning_dashboard AS dashboard

    UNION ALL

    SELECT
        'D3 weighted quiz average',
        'all joined enrollment activity',
        raw.score_sum / NULLIF(raw.score_count, 0),
        dashboard.score_sum / NULLIF(dashboard.score_count, 0),
        ROUND(raw.score_sum / NULLIF(raw.score_count, 0), 6)
            IS NOT DISTINCT FROM
        ROUND(dashboard.score_sum / NULLIF(dashboard.score_count, 0), 6)
    FROM d3_quiz_raw AS raw CROSS JOIN d3_quiz_dashboard AS dashboard

    UNION ALL

    SELECT
        'D3 recommendation CTR (%)',
        COALESCE(raw.model_name, dashboard.model_name),
        100.0 * raw.clicks / NULLIF(raw.impressions, 0),
        100.0 * dashboard.clicks / NULLIF(dashboard.impressions, 0),
        ROUND(100.0 * raw.clicks / NULLIF(raw.impressions, 0), 6)
            IS NOT DISTINCT FROM
        ROUND(100.0 * dashboard.clicks / NULLIF(dashboard.impressions, 0), 6)
    FROM d3_ctr_raw AS raw
    FULL OUTER JOIN d3_ctr_dashboard AS dashboard USING (model_name)

    UNION ALL

    SELECT
        'D3 NDCG@5 (profile-weighted)',
        COALESCE(raw.model_name, dashboard.model_name),
        raw.weighted_ndcg / NULLIF(raw.profiles, 0),
        dashboard.weighted_ndcg / NULLIF(dashboard.profiles, 0),
        ROUND(raw.weighted_ndcg / NULLIF(raw.profiles, 0), 6)
            IS NOT DISTINCT FROM
        ROUND(dashboard.weighted_ndcg / NULLIF(dashboard.profiles, 0), 6)
    FROM d3_ndcg_raw AS raw
    FULL OUTER JOIN d3_ndcg_dashboard AS dashboard USING (model_name)
)
SELECT
    kpi,
    scope,
    sql_value,
    dashboard_value,
    matches,
    COUNT(*) OVER () AS check_rows,
    COUNT(*) FILTER (WHERE NOT matches) OVER () AS mismatched_rows,
    BOOL_AND(matches) OVER () AS all_match
FROM checks
ORDER BY kpi, scope;