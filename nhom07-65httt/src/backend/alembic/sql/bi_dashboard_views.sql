CREATE OR REPLACE VIEW analytics.v_bi_d1_dataset_supply AS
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
skill_counts AS (
    SELECT course_key, COUNT(*) AS skill_count
    FROM analytics.bridge_course_skill
    WHERE is_verified = TRUE
    GROUP BY course_key
)
SELECT
    c.effective_from::date AS event_date,
    c.course_key,
    c.title AS course_title,
    category.category_key,
    category.category_name,
    c.source_name,
    c.environment,
    NULL::varchar AS model_name,
    CASE WHEN c.approval_status = 'approved' THEN 1 ELSE 0 END AS approved_course_count,
    CASE
        WHEN c.approval_status = 'approved' AND COALESCE(skills.skill_count, 0) > 0 THEN 1
        WHEN c.approval_status = 'approved' THEN 0
        ELSE NULL
    END AS skill_covered_course_count,
    CASE
        WHEN c.approval_status = 'approved' AND COALESCE(skills.skill_count, 0) > 0 THEN 100.0
        WHEN c.approval_status = 'approved' THEN 0.0
        ELSE NULL
    END AS skill_coverage_percent,
    COALESCE(skills.skill_count, 0) AS verified_skill_count,
    CASE
        WHEN c.approval_status = 'approved' THEN
            (CASE WHEN c.description_present THEN 0 ELSE 1 END
             + CASE WHEN c.provider IS NULL THEN 1 ELSE 0 END
             + CASE WHEN c.level IS NULL THEN 1 ELSE 0 END
             + CASE WHEN c.language IS NULL THEN 1 ELSE 0 END
             + CASE WHEN COALESCE(skills.skill_count, 0) = 0 THEN 1 ELSE 0 END)
        ELSE NULL
    END AS missing_fields_count,
    CASE
        WHEN c.approval_status = 'approved' THEN
            20.0 * (CASE WHEN c.description_present THEN 0 ELSE 1 END
                    + CASE WHEN c.provider IS NULL THEN 1 ELSE 0 END
                    + CASE WHEN c.level IS NULL THEN 1 ELSE 0 END
                    + CASE WHEN c.language IS NULL THEN 1 ELSE 0 END
                    + CASE WHEN COALESCE(skills.skill_count, 0) = 0 THEN 1 ELSE 0 END)
        ELSE NULL
    END AS missing_fields_percent,
    CASE
        WHEN c.approval_status = 'approved' THEN 'Đủ dữ liệu'
        ELSE 'Chưa đủ dữ liệu'
    END AS metric_status,
    COALESCE(
        (SELECT MAX(finished_at)
         FROM analytics.etl_batch_logs
         WHERE status = 'success'
           AND environment = c.environment),
        (SELECT MAX(effective_from) FROM analytics.dim_course)
    ) AS refreshed_at
FROM current_courses AS c
LEFT JOIN skill_counts AS skills ON skills.course_key = c.course_key
LEFT JOIN LATERAL (
    SELECT dim.category_key, dim.category_name
    FROM analytics.bridge_course_category AS bridge
    JOIN analytics.dim_category AS dim ON dim.category_key = bridge.category_key
    WHERE bridge.course_key = c.course_key
    ORDER BY bridge.is_primary DESC, bridge.category_key
    LIMIT 1
) AS category ON TRUE;

CREATE OR REPLACE VIEW analytics.v_bi_d1_batch_quality AS
SELECT
    batch.started_at::date AS event_date,
    NULL::bigint AS course_key,
    NULL::varchar AS course_title,
    NULL::bigint AS category_key,
    NULL::varchar AS category_name,
    batch.source_name,
    batch.environment,
    NULL::varchar AS model_name,
    batch.batch_uuid AS batch_id,
    batch.status AS batch_status,
    batch.rows_read,
    batch.rows_inserted,
    batch.rows_updated,
    batch.rows_rejected,
    CASE
        WHEN batch.status = 'failed' OR batch.rows_rejected > 0 THEN 1
        ELSE 0
    END AS failed_batch_count,
    CASE
        WHEN batch.status = 'failed' OR batch.rows_rejected > 0 THEN 'Có lỗi'
        ELSE 'Thành công'
    END AS metric_status,
    COALESCE(
        (SELECT MAX(finished_at)
         FROM analytics.etl_batch_logs
         WHERE status = 'success'
           AND environment = batch.environment),
        batch.finished_at
    ) AS refreshed_at
FROM analytics.etl_batch_logs AS batch;

CREATE OR REPLACE VIEW analytics.v_bi_d2_cash_summary AS
SELECT
    date_dim.calendar_date AS event_date,
    cash.course_key,
    course.title AS course_title,
    category.category_key,
    category.category_name,
    course.source_name,
    cash.environment,
    NULL::varchar AS model_name,
    cash.currency_code,
    COUNT(*) FILTER (WHERE cash.transaction_type = 'PAYMENT') AS valid_order_count,
    SUM(CASE
        WHEN cash.transaction_type = 'PAYMENT' THEN cash.signed_amount_minor
        ELSE 0
    END) AS gross_receipts_minor,
    SUM(CASE
        WHEN cash.transaction_type = 'REFUND' THEN ABS(cash.signed_amount_minor)
        ELSE 0
    END) AS refunds_minor,
    SUM(cash.signed_amount_minor) AS net_receipts_minor,
    'Đủ dữ liệu'::varchar AS metric_status,
    COALESCE(
        (SELECT MAX(finished_at)
         FROM analytics.etl_batch_logs
         WHERE status = 'success'
           AND environment = cash.environment),
        MAX(cash.created_at)
    ) AS refreshed_at
FROM analytics.fact_cash_transaction AS cash
JOIN analytics.dim_date AS date_dim ON date_dim.date_key = cash.date_key
JOIN analytics.dim_course AS course ON course.course_key = cash.course_key
LEFT JOIN LATERAL (
    SELECT dim.category_key, dim.category_name
    FROM analytics.bridge_course_category AS bridge
    JOIN analytics.dim_category AS dim ON dim.category_key = bridge.category_key
    WHERE bridge.course_key = cash.course_key
    ORDER BY bridge.is_primary DESC, bridge.category_key
    LIMIT 1
) AS category ON TRUE
GROUP BY
    date_dim.calendar_date,
    cash.course_key,
    course.title,
    category.category_key,
    category.category_name,
    course.source_name,
    cash.environment,
    cash.currency_code;

CREATE OR REPLACE VIEW analytics.v_bi_d2_conversion_7d AS
SELECT
    date_dim.calendar_date AS event_date,
    view_event.course_key,
    course.title AS course_title,
    category.category_key,
    category.category_name,
    course.source_name,
    view_event.environment,
    NULL::varchar AS model_name,
    COUNT(*) FILTER (
        WHERE view_event.student_key IS NOT NULL
          AND date_dim.calendar_date <= CURRENT_DATE - INTERVAL '7 days'
    ) AS eligible_view_count,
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
    ) AS converted_view_count,
    CASE
        WHEN COUNT(*) FILTER (
            WHERE view_event.student_key IS NOT NULL
              AND date_dim.calendar_date <= CURRENT_DATE - INTERVAL '7 days'
        ) = 0 THEN NULL
        ELSE 100.0 * COUNT(*) FILTER (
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
        )::numeric / NULLIF(COUNT(*) FILTER (
            WHERE view_event.student_key IS NOT NULL
              AND date_dim.calendar_date <= CURRENT_DATE - INTERVAL '7 days'
        ), 0)
    END AS conversion_percent,
    CASE
        WHEN COUNT(*) FILTER (
            WHERE view_event.student_key IS NOT NULL
              AND date_dim.calendar_date <= CURRENT_DATE - INTERVAL '7 days'
        ) = 0 THEN 'Chưa đủ dữ liệu'
        ELSE 'Đủ dữ liệu'
    END AS metric_status,
    COALESCE(
        (SELECT MAX(finished_at)
         FROM analytics.etl_batch_logs
         WHERE status = 'success'
           AND environment = view_event.environment),
        MAX(view_event.created_at)
    ) AS refreshed_at
FROM analytics.fact_course_view_event AS view_event
JOIN analytics.dim_date AS date_dim ON date_dim.date_key = view_event.date_key
JOIN analytics.dim_course AS course ON course.course_key = view_event.course_key
LEFT JOIN LATERAL (
    SELECT dim.category_key, dim.category_name
    FROM analytics.bridge_course_category AS bridge
    JOIN analytics.dim_category AS dim ON dim.category_key = bridge.category_key
    WHERE bridge.course_key = view_event.course_key
    ORDER BY bridge.is_primary DESC, bridge.category_key
    LIMIT 1
) AS category ON TRUE
GROUP BY
    date_dim.calendar_date,
    view_event.course_key,
    course.title,
    category.category_key,
    category.category_name,
    course.source_name,
    view_event.environment;

CREATE OR REPLACE VIEW analytics.v_bi_d3_learning_summary AS
WITH learning AS (
    SELECT
        source_enrollment_key,
        course_key,
        SUM(quiz_score_sum) AS quiz_score_sum,
        SUM(quiz_score_count) AS quiz_score_count
    FROM analytics.fact_learning_daily
    GROUP BY source_enrollment_key, course_key
)
SELECT
    enrolled_date.calendar_date AS event_date,
    enrollment.course_key,
    course.title AS course_title,
    category.category_key,
    category.category_name,
    course.source_name,
    enrollment.environment,
    NULL::varchar AS model_name,
    COUNT(*) AS enrollment_count,
    COUNT(*) FILTER (
        WHERE enrolled_date.calendar_date <= CURRENT_DATE - INTERVAL '30 days'
    ) AS mature_30d_enrollment_count,
    COUNT(*) FILTER (
        WHERE enrolled_date.calendar_date <= CURRENT_DATE - INTERVAL '30 days'
          AND completed_date.calendar_date IS NOT NULL
          AND completed_date.calendar_date <= enrolled_date.calendar_date + INTERVAL '30 days'
    ) AS completed_within_30d_count,
    SUM(COALESCE(learning.quiz_score_sum, 0)) AS quiz_score_sum,
    SUM(COALESCE(learning.quiz_score_count, 0)) AS quiz_score_count,
    CASE
        WHEN COUNT(*) FILTER (
            WHERE enrolled_date.calendar_date <= CURRENT_DATE - INTERVAL '30 days'
        ) = 0 THEN NULL
        ELSE 100.0 * COUNT(*) FILTER (
            WHERE enrolled_date.calendar_date <= CURRENT_DATE - INTERVAL '30 days'
              AND completed_date.calendar_date IS NOT NULL
              AND completed_date.calendar_date <= enrolled_date.calendar_date + INTERVAL '30 days'
        )::numeric / NULLIF(COUNT(*) FILTER (
            WHERE enrolled_date.calendar_date <= CURRENT_DATE - INTERVAL '30 days'
        ), 0)
    END AS completion_30d_percent,
    CASE
        WHEN COUNT(*) FILTER (
            WHERE enrolled_date.calendar_date <= CURRENT_DATE - INTERVAL '30 days'
        ) = 0 THEN 'Chưa đủ dữ liệu'
        ELSE 'Đủ dữ liệu'
    END AS completion_status,
    CASE
        WHEN SUM(COALESCE(learning.quiz_score_count, 0)) = 0 THEN NULL
        ELSE SUM(COALESCE(learning.quiz_score_sum, 0))::numeric
             / NULLIF(SUM(COALESCE(learning.quiz_score_count, 0)), 0)
    END AS average_quiz_score,
    CASE
        WHEN SUM(COALESCE(learning.quiz_score_count, 0)) = 0 THEN 'Chưa đủ dữ liệu'
        ELSE 'Đủ dữ liệu'
    END AS quiz_status,
    COALESCE(
        (SELECT MAX(finished_at)
         FROM analytics.etl_batch_logs
         WHERE status = 'success'
           AND environment = enrollment.environment),
        MAX(enrollment.created_at)
    ) AS refreshed_at
FROM analytics.fact_enrollment AS enrollment
JOIN analytics.dim_date AS enrolled_date ON enrolled_date.date_key = enrollment.date_key
LEFT JOIN analytics.dim_date AS completed_date
    ON completed_date.date_key = enrollment.completed_date_key
JOIN analytics.dim_course AS course ON course.course_key = enrollment.course_key
LEFT JOIN learning
    ON learning.source_enrollment_key = enrollment.source_enrollment_key
   AND learning.course_key = enrollment.course_key
LEFT JOIN LATERAL (
    SELECT dim.category_key, dim.category_name
    FROM analytics.bridge_course_category AS bridge
    JOIN analytics.dim_category AS dim ON dim.category_key = bridge.category_key
    WHERE bridge.course_key = enrollment.course_key
    ORDER BY bridge.is_primary DESC, bridge.category_key
    LIMIT 1
) AS category ON TRUE
GROUP BY
    enrolled_date.calendar_date,
    enrollment.course_key,
    course.title,
    category.category_key,
    category.category_name,
    course.source_name,
    enrollment.environment;

CREATE OR REPLACE VIEW analytics.v_bi_d3_recommendation_ctr AS
SELECT
    date_dim.calendar_date AS event_date,
    recommendation.course_key,
    course.title AS course_title,
    category.category_key,
    category.category_name,
    course.source_name,
    recommendation.environment,
    model.model_name,
    SUM(recommendation.impression_count) AS impression_count,
    SUM(recommendation.click_count) AS click_count,
    CASE
        WHEN SUM(recommendation.impression_count) = 0 THEN NULL
        ELSE 100.0 * SUM(recommendation.click_count)::numeric
             / NULLIF(SUM(recommendation.impression_count), 0)
    END AS ctr_percent,
    CASE
        WHEN SUM(recommendation.impression_count) = 0 THEN 'Chưa đủ dữ liệu'
        ELSE 'Đủ dữ liệu'
    END AS metric_status,
    COALESCE(
        (SELECT MAX(finished_at)
         FROM analytics.etl_batch_logs
         WHERE status = 'success'
           AND environment = recommendation.environment),
        MAX(recommendation.created_at)
    ) AS refreshed_at
FROM analytics.fact_recommendation_event AS recommendation
JOIN analytics.dim_date AS date_dim ON date_dim.date_key = recommendation.date_key
JOIN analytics.dim_course AS course ON course.course_key = recommendation.course_key
JOIN analytics.dim_model AS model ON model.model_key = recommendation.model_key
LEFT JOIN LATERAL (
    SELECT dim.category_key, dim.category_name
    FROM analytics.bridge_course_category AS bridge
    JOIN analytics.dim_category AS dim ON dim.category_key = bridge.category_key
    WHERE bridge.course_key = recommendation.course_key
    ORDER BY bridge.is_primary DESC, bridge.category_key
    LIMIT 1
) AS category ON TRUE
GROUP BY
    date_dim.calendar_date,
    recommendation.course_key,
    course.title,
    category.category_key,
    category.category_name,
    course.source_name,
    recommendation.environment,
    model.model_name;

CREATE OR REPLACE VIEW analytics.v_bi_d3_ndcg_at_5 AS
SELECT
    date_dim.calendar_date AS event_date,
    evaluation.course_key,
    course.title AS course_title,
    evaluation.category_key,
    category.category_name,
    evaluation.source_name,
    evaluation.environment,
    model.model_name,
    SUM(evaluation.evaluated_profile_count) AS evaluated_profile_count,
    CASE
        WHEN SUM(evaluation.evaluated_profile_count) = 0 THEN NULL
        ELSE SUM(evaluation.ndcg_at_5 * evaluation.evaluated_profile_count)::numeric
             / NULLIF(SUM(evaluation.evaluated_profile_count), 0)
    END AS ndcg_at_5,
    CASE
        WHEN SUM(evaluation.evaluated_profile_count) = 0 THEN 'Chưa đủ dữ liệu'
        ELSE 'Đủ dữ liệu'
    END AS metric_status,
    COALESCE(
        (SELECT MAX(finished_at)
         FROM analytics.etl_batch_logs
         WHERE status = 'success'
           AND environment = evaluation.environment),
        MAX(evaluation.created_at)
    ) AS refreshed_at
FROM analytics.fact_model_evaluation AS evaluation
JOIN analytics.dim_date AS date_dim ON date_dim.date_key = evaluation.date_key
JOIN analytics.dim_model AS model ON model.model_key = evaluation.model_key
LEFT JOIN analytics.dim_course AS course ON course.course_key = evaluation.course_key
LEFT JOIN analytics.dim_category AS category ON category.category_key = evaluation.category_key
GROUP BY
    date_dim.calendar_date,
    evaluation.course_key,
    course.title,
    evaluation.category_key,
    category.category_name,
    evaluation.source_name,
    evaluation.environment,
    model.model_name;
