-- Use only on a fresh disposable database after the analytics migration.
INSERT INTO analytics.dim_date (
    date_key, calendar_date, day_of_month, day_of_week, day_name, day_of_year,
    week_of_year, month_number, month_name, quarter_number, year_number,
    is_weekend, is_month_end
)
SELECT
    to_char(day_value::date, 'YYYYMMDD')::integer,
    day_value::date,
    extract(day FROM day_value)::integer,
    extract(dow FROM day_value)::integer,
    to_char(day_value, 'FMDay'),
    extract(doy FROM day_value)::integer,
    extract(week FROM day_value)::integer,
    extract(month FROM day_value)::integer,
    to_char(day_value, 'FMMonth'),
    extract(quarter FROM day_value)::integer,
    extract(year FROM day_value)::integer,
    extract(isodow FROM day_value) > 5,
    day_value::date = (
        date_trunc('month', day_value) + interval '1 month - 1 day'
    )::date
FROM generate_series(
    (CURRENT_DATE - 45)::timestamp,
    CURRENT_DATE::timestamp,
    interval '1 day'
) AS dates(day_value);

INSERT INTO analytics.dim_student (student_key, student_hash, created_at, updated_at)
VALUES
    (1, 'validation-student-1', now(), now()),
    (2, 'validation-student-2', now(), now());

INSERT INTO analytics.dim_category (
    category_key, category_natural_key, category_name, category_slug, category_level
)
VALUES (1, 'validation-category', 'Validation', 'validation', 1);

INSERT INTO analytics.dim_course (
    course_key, course_natural_key, title, offer_type, approval_status, source_name,
    environment, description_present, provider, level, language, effective_from,
    is_current
)
VALUES
    (1, 'validation-course-1', 'Validation complete course', 'INTERNAL', 'approved',
     'VALIDATION', 'SANDBOX', true, 'Provider', 'BEGINNER', 'vi',
     now() - interval '5 days', true),
    (2, 'validation-course-2', 'Validation incomplete course', 'INTERNAL', 'approved',
     'VALIDATION', 'SANDBOX', false, NULL, NULL, NULL,
     now() - interval '4 days', true);

INSERT INTO analytics.bridge_course_category (course_key, category_key, is_primary)
VALUES (1, 1, true), (2, 1, true);

INSERT INTO analytics.dim_skill (skill_key, skill_natural_key, skill_name)
VALUES (1, 'validation-skill', 'Validation skill');

INSERT INTO analytics.bridge_course_skill (course_key, skill_key, source_kind, is_verified)
VALUES (1, 1, 'REVIEWED', true);

INSERT INTO analytics.dim_model (model_key, model_name, model_version, created_at)
VALUES
    (1, 'M0', 'validation-v1', now()),
    (2, 'M1', 'validation-v1', now()),
    (3, 'M2', 'validation-v1', now());

INSERT INTO analytics.etl_batch_logs (
    batch_uuid, source_name, environment, started_at, finished_at, status,
    rows_read, rows_inserted, rows_updated, rows_rejected
)
VALUES
    ('validation-success', 'VALIDATION', 'SANDBOX', now() - interval '2 days',
     now() - interval '1 day', 'success', 10, 9, 1, 0),
    ('validation-failed', 'VALIDATION', 'SANDBOX', now() - interval '1 day',
     now(), 'failed', 4, 2, 0, 2);

INSERT INTO analytics.fact_cash_transaction (
    date_key, student_key, course_key, source_transaction_line_key,
    transaction_type, signed_amount_minor, currency_code, environment, created_at
)
VALUES
    (to_char(CURRENT_DATE - 15, 'YYYYMMDD')::integer, 1, 1,
     'validation-payment-1', 'PAYMENT', 10000, 'VND', 'SANDBOX',
     now() - interval '15 days'),
    (to_char(CURRENT_DATE - 10, 'YYYYMMDD')::integer, 1, 1,
     'validation-refund-1', 'REFUND', -2000, 'VND', 'SANDBOX',
     now() - interval '10 days'),
    (to_char(CURRENT_DATE - 12, 'YYYYMMDD')::integer, 2, 2,
     'validation-payment-2', 'PAYMENT', 5000, 'VND', 'SANDBOX',
     now() - interval '12 days');

INSERT INTO analytics.fact_course_view_event (
    date_key, course_key, student_key, source_view_event_key, environment, created_at
)
VALUES
    (to_char(CURRENT_DATE - 22, 'YYYYMMDD')::integer, 1, 1,
     'validation-view-1', 'SANDBOX', now() - interval '22 days'),
    (to_char(CURRENT_DATE - 22, 'YYYYMMDD')::integer, 2, 2,
     'validation-view-2', 'SANDBOX', now() - interval '22 days'),
    (to_char(CURRENT_DATE - 2, 'YYYYMMDD')::integer, 1, NULL,
     'validation-view-anon', 'SANDBOX', now() - interval '2 days');

INSERT INTO analytics.fact_enrollment (
    date_key, student_key, course_key, completed_date_key, source_enrollment_key,
    enrollment_status, progress_pct, enrolled_count, environment, created_at
)
VALUES
    (to_char(CURRENT_DATE - 40, 'YYYYMMDD')::integer, 1, 1,
     to_char(CURRENT_DATE - 25, 'YYYYMMDD')::integer, 'validation-enrollment-1',
     'completed', 100, 1, 'SANDBOX', now() - interval '40 days'),
    (to_char(CURRENT_DATE - 10, 'YYYYMMDD')::integer, 2, 2, NULL,
     'validation-enrollment-2', 'active', 20, 1, 'SANDBOX',
     now() - interval '10 days');

INSERT INTO analytics.fact_learning_daily (
    date_key, student_key, course_key, source_enrollment_key, learning_minutes,
    lessons_completed, materials_completed, quiz_attempt_count, quiz_score_sum,
    quiz_score_count, created_at
)
VALUES
    (to_char(CURRENT_DATE - 20, 'YYYYMMDD')::integer, 1, 1,
     'validation-enrollment-1', 20, 2, 1, 2, 80, 2, now()),
    (to_char(CURRENT_DATE - 5, 'YYYYMMDD')::integer, 2, 2,
     'validation-enrollment-2', 10, 1, 0, 1, 60, 1, now());

INSERT INTO analytics.fact_recommendation_event (
    date_key, student_key, course_key, model_key, source_recommendation_item_key,
    request_id, rank_position, score, score_scale, impression_count, click_count,
    enrollment_count, environment, created_at
)
VALUES
    (to_char(CURRENT_DATE - 1, 'YYYYMMDD')::integer, 1, 1, 1,
     'validation-rec-m0-1', 'validation-request-m0', 1, 90, '0-100', 1, 1, 0,
     'SANDBOX', now()),
    (to_char(CURRENT_DATE - 1, 'YYYYMMDD')::integer, 1, 2, 1,
     'validation-rec-m0-2', 'validation-request-m0', 2, 80, '0-100', 1, 0, 0,
     'SANDBOX', now()),
    (to_char(CURRENT_DATE - 1, 'YYYYMMDD')::integer, 1, 1, 2,
     'validation-rec-m1-1', 'validation-request-m1', 1, 75, '0-100', 1, 1, 0,
     'SANDBOX', now()),
    (to_char(CURRENT_DATE - 1, 'YYYYMMDD')::integer, 2, 2, 2,
     'validation-rec-m1-2', 'validation-request-m1', 1, 65, '0-100', 1, 0, 0,
     'SANDBOX', now()),
    (to_char(CURRENT_DATE - 1, 'YYYYMMDD')::integer, 1, 1, 3,
     'validation-rec-m2-1', 'validation-request-m2', 1, 50, '0-100', 0, 0, 0,
     'SANDBOX', now());

INSERT INTO analytics.fact_model_evaluation (
    source_evaluation_key, date_key, model_key, course_key, category_key,
    source_name, environment, ndcg_at_5, evaluated_profile_count, created_at
)
VALUES
    ('validation-eval-m0', to_char(CURRENT_DATE - 1, 'YYYYMMDD')::integer,
     1, 1, 1, 'VALIDATION', 'SANDBOX', 0.800000, 10, now()),
    ('validation-eval-m1', to_char(CURRENT_DATE - 1, 'YYYYMMDD')::integer,
     2, 2, 1, 'VALIDATION', 'SANDBOX', 0.600000, 5, now()),
    ('validation-eval-m2', to_char(CURRENT_DATE - 1, 'YYYYMMDD')::integer,
     3, NULL, NULL, 'VALIDATION', 'SANDBOX', NULL, 0, now());
