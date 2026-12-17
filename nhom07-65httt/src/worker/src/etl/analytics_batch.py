"""Transactional, idempotent OLTP-to-analytics batch loader.

The loader deliberately reads only source columns needed for analytics. Student
identifiers are HMAC-pseudonymized before they are written to the warehouse.
"""

from __future__ import annotations

import argparse
import calendar
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import hmac
import json
import logging
import os
from typing import Any, Callable, Iterable, Mapping, Sequence
from uuid import UUID, uuid4

try:
    from psycopg2.extras import RealDictCursor
except ModuleNotFoundError:  # Keep pure unit tests runnable without worker extras.
    RealDictCursor = None


logger = logging.getLogger("worker.analytics_etl")
_BATCH_LOCK_KEY = 721940113
_SOURCE_PREFIX = "smartedu"
_APPROVAL_STATUS = {
    "draft": "draft",
    "pending": "pending_review",
    "pending_review": "pending_review",
    "published": "approved",
    "approved": "approved",
    "rejected": "rejected",
    "archived": "rejected",
}
_ENROLLMENT_STATUS = {
    "active": "active",
    "completed": "completed",
    "cancelled": "cancelled",
    "canceled": "cancelled",
}
_PAID_STATUSES = {"completed"}


def student_digest(identity: str, secret: str) -> str:
    """Return a stable HMAC-SHA256 pseudonym with identity-domain separation."""
    if not isinstance(identity, str) or not identity.strip():
        raise ValueError("student identity must be a non-empty string")
    if not isinstance(secret, str) or len(secret.encode("utf-8")) < 32:
        raise ValueError("ANALYTICS_STUDENT_HASH_SECRET must contain at least 32 bytes")
    return hmac.new(
        secret.encode("utf-8"),
        f"{_SOURCE_PREFIX}:student:{identity.strip()}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def date_dimension_values(value: datetime | date) -> dict[str, object]:
    """Build a deterministic date dimension row for a source timestamp/date."""
    calendar_date = value.date() if isinstance(value, datetime) else value
    if not isinstance(calendar_date, date):
        raise ValueError("analytics date must be a date or datetime")
    if calendar_date.year < 2000 or calendar_date.year > 2099:
        raise ValueError("source date is outside the DimDate key range 2000–2099")
    return {
        "date_key": int(calendar_date.strftime("%Y%m%d")),
        "calendar_date": calendar_date,
        "day_of_month": calendar_date.day,
        "day_of_week": calendar_date.isoweekday(),
        "day_name": calendar_date.strftime("%A"),
        "day_of_year": calendar_date.timetuple().tm_yday,
        "week_of_year": calendar_date.isocalendar().week,
        "month_number": calendar_date.month,
        "month_name": calendar_date.strftime("%B"),
        "quarter_number": (calendar_date.month - 1) // 3 + 1,
        "year_number": calendar_date.year,
        "is_weekend": calendar_date.isoweekday() >= 6,
        "is_month_end": calendar_date.day == calendar.monthrange(
            calendar_date.year, calendar_date.month
        )[1],
    }


def _utc(value: datetime | None, field: str) -> datetime:
    if value is None or not isinstance(value, datetime):
        raise ValueError(f"required source timestamp {field} is missing or invalid")
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _decimal(value: object, field: str, *, minimum: Decimal = Decimal("0")) -> Decimal:
    if isinstance(value, bool) or value is None:
        raise ValueError(f"source value {field} must be numeric")
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError) as error:
        raise ValueError(f"source value {field} must be numeric") from error
    if not number.is_finite() or number < minimum:
        raise ValueError(f"source value {field} is outside the allowed range")
    return number


def _verify_cash_reconciliation(
    cash_before: Mapping[str, Any],
    existing_payments: Mapping[str, Any],
    cash_after: Mapping[str, Any],
    *,
    source_count: int,
    source_amount: int,
) -> None:
    """Check the before-to-after delta and the final source snapshot totals."""
    new_count = source_count - int(existing_payments["row_count"])
    expected_after_count = int(cash_before["row_count"]) + new_count
    expected_after_amount = (
        int(cash_before["amount"])
        + source_amount
        - int(existing_payments["amount"])
    )
    if (
        int(cash_after["row_count"]) != expected_after_count
        or int(cash_after["amount"]) != expected_after_amount
        or int(cash_after["row_count"]) != source_count
        or int(cash_after["amount"]) != source_amount
    ):
        raise ValueError("cash reconciliation failed: source and analytics payment totals differ")


def _environment(value: str | None) -> str:
    normalized = (value or "").strip().upper()
    if normalized not in {"REAL", "SANDBOX", "DEMO"}:
        raise ValueError("ANALYTICS_SOURCE_ENVIRONMENT must be REAL, SANDBOX, or DEMO")
    return normalized


def _model_version_key(version: str) -> tuple[str, str | None]:
    if len(version) <= 128:
        return version, None
    digest = hashlib.sha256(version.encode("utf-8")).hexdigest()
    return f"{version[:55]}~{digest}", f"Full source model version: {version}"


def _fetch(cursor: Any, sql: str, params: Sequence[object] = ()) -> list[dict[str, Any]]:
    cursor.execute(sql, params)
    return [dict(row) for row in cursor.fetchall()]


def _upsert_dates(cursor: Any, values: Iterable[datetime | date]) -> dict[date, int]:
    unique: dict[date, dict[str, object]] = {}
    for value in values:
        fields = date_dimension_values(value)
        unique[fields["calendar_date"]] = fields
    for fields in unique.values():
        cursor.execute(
            """INSERT INTO analytics.dim_date
               (date_key, calendar_date, day_of_month, day_of_week, day_name,
                day_of_year, week_of_year, month_number, month_name,
                quarter_number, year_number, is_weekend, is_month_end)
               VALUES (%(date_key)s, %(calendar_date)s, %(day_of_month)s,
                %(day_of_week)s, %(day_name)s, %(day_of_year)s, %(week_of_year)s,
                %(month_number)s, %(month_name)s, %(quarter_number)s, %(year_number)s,
                %(is_weekend)s, %(is_month_end)s)
               ON CONFLICT (date_key) DO UPDATE SET
                calendar_date = EXCLUDED.calendar_date,
                day_of_month = EXCLUDED.day_of_month,
                day_of_week = EXCLUDED.day_of_week,
                day_name = EXCLUDED.day_name,
                day_of_year = EXCLUDED.day_of_year,
                week_of_year = EXCLUDED.week_of_year,
                month_number = EXCLUDED.month_number,
                month_name = EXCLUDED.month_name,
                quarter_number = EXCLUDED.quarter_number,
                year_number = EXCLUDED.year_number,
                is_weekend = EXCLUDED.is_weekend,
                is_month_end = EXCLUDED.is_month_end""",
            fields,
        )
    return {
        day: fields["date_key"] for day, fields in unique.items()
    }


def _upsert_students(
    cursor: Any,
    students: Sequence[Mapping[str, Any]],
    registration_dates: Mapping[str, datetime | None],
    hash_secret: str,
    date_keys: Mapping[date, int],
) -> dict[str, int]:
    for row in students:
        user_id = str(row["id"])
        registered_at = row.get("created_at")
        registration_key = date_keys.get(_utc(registered_at, "users.created_at").date()) if registered_at else None
        cursor.execute(
            """INSERT INTO analytics.dim_student
               (student_hash, privacy_cohort, registration_date_key, created_at, updated_at)
               VALUES (%s, NULL, %s, now(), now())
               ON CONFLICT (student_hash) DO UPDATE SET
                 registration_date_key = COALESCE(EXCLUDED.registration_date_key,
                                                   analytics.dim_student.registration_date_key),
                 updated_at = now()""",
            (student_digest(f"user:{user_id}", hash_secret), registration_key),
        )
    for identity, registered_at in registration_dates.items():
        if identity.startswith("user:"):
            continue
        registration_key = date_keys.get(_utc(registered_at, "learner created_at").date()) if registered_at else None
        cursor.execute(
            """INSERT INTO analytics.dim_student
               (student_hash, privacy_cohort, registration_date_key, created_at, updated_at)
               VALUES (%s, NULL, %s, now(), now())
               ON CONFLICT (student_hash) DO UPDATE SET
                 registration_date_key = COALESCE(EXCLUDED.registration_date_key,
                                                   analytics.dim_student.registration_date_key),
                 updated_at = now()""",
            (student_digest(identity, hash_secret), registration_key),
        )
    cursor.execute("SELECT student_key, student_hash FROM analytics.dim_student")
    by_hash = {row["student_hash"]: row["student_key"] for row in cursor.fetchall()}
    identities = {f"user:{row['id']}": student_digest(f"user:{row['id']}", hash_secret) for row in students}
    identities.update({identity: student_digest(identity, hash_secret) for identity in registration_dates if not identity.startswith("user:")})
    return {identity: by_hash[digest] for identity, digest in identities.items()}


def _load_and_upsert(cursor: Any, *, environment: str, hash_secret: str) -> dict[str, int]:
    """Extract source snapshots, validate, and UPSERT all supported analytics facts."""
    categories = _fetch(cursor, "SELECT id, name, slug, parent_id FROM categories ORDER BY id")
    courses = _fetch(
        cursor,
        """SELECT id, category_id, title, description, status, price_vnd, level,
                  language, created_at, updated_at
             FROM courses ORDER BY id""",
    )
    enrollments = _fetch(
        cursor,
        """SELECT id, student_id, course_id, status, progress_percent,
                  enrolled_at, completed_at
             FROM enrollments ORDER BY id""",
    )
    payments = _fetch(
        cursor,
        """SELECT id, student_id, course_id, amount_vnd, payment_method,
                  payment_status, paid_at
             FROM payments WHERE lower(payment_status) = ANY(%s)
                  AND amount_vnd > 0
                  AND paid_at IS NOT NULL ORDER BY id""",
        (list(_PAID_STATUSES),),
    )
    recommendation_rows = _fetch(
        cursor,
        """SELECT run.id AS run_id, run.request_id, run.student_id,
                  run.learner_key, run.model_name, run.model_version,
                  run.dataset_version_id, run.created_at AS run_created_at,
                  run.model_config, item.id AS item_id, item.course_id,
                  item.rank, item.score, item.score_scale, item.score_components
             FROM recommendation_runs AS run
             JOIN recommendation_items AS item
               ON item.recommendation_run_id = run.id
             ORDER BY run.created_at, item.rank""",
    )
    activity_rows = _fetch(
        cursor,
        """SELECT enrollment_id, activity_at, activity_kind, source_id, score
             FROM (
               SELECT enrollment_id, completed_at AS activity_at, 'material' AS activity_kind,
                      id::text AS source_id, NULL::numeric AS score
                 FROM material_progress WHERE completed = true AND completed_at IS NOT NULL
               UNION ALL
               SELECT enrollment_id, completed_at AS activity_at, 'lesson' AS activity_kind,
                      id::text AS source_id, NULL::numeric AS score
                 FROM lesson_progress WHERE completed = true AND completed_at IS NOT NULL
               UNION ALL
               SELECT enrollment_id, COALESCE(completed_at, started_at) AS activity_at,
                      'quiz' AS activity_kind, id::text AS source_id, score::numeric AS score
                 FROM quiz_attempts WHERE COALESCE(completed_at, started_at) IS NOT NULL
             ) AS learning_activity
            ORDER BY enrollment_id, activity_at, source_id""",
    )

    student_ids = {
        str(row[key])
        for row in (*enrollments, *payments, *recommendation_rows)
        for key in ("student_id",)
        if row.get(key) is not None
    }
    users = _fetch(
        cursor,
        "SELECT id, role, created_at FROM users WHERE id = ANY(%s::uuid[]) ORDER BY id",
        (list(student_ids),),
    ) if student_ids else []
    user_ids = {str(row["id"]) for row in users if str(row.get("role", "")).lower() == "student"}
    missing_users = student_ids - user_ids
    if missing_users:
        raise ValueError("source facts reference a missing or non-student user")

    course_ids = {str(row["id"]) for row in courses}
    category_ids = {str(row["id"]) for row in categories}
    for row in courses:
        if row.get("category_id") is not None and str(row["category_id"]) not in category_ids:
            raise ValueError("source course references a missing category")

    status_by_course: dict[str, str] = {}
    course_effective_at: dict[str, datetime] = {}
    all_dates: list[datetime | date] = []
    for row in courses:
        course_id = str(row["id"])
        raw_status = str(row.get("status") or "").strip().lower()
        if raw_status not in _APPROVAL_STATUS:
            raise ValueError("source course contains an unsupported status")
        status_by_course[course_id] = _APPROVAL_STATUS[raw_status]
        course_effective_at[course_id] = _utc(row.get("updated_at") or row.get("created_at"), "courses.updated_at")
        if row.get("price_vnd") is not None:
            _decimal(row["price_vnd"], "courses.price_vnd")
        all_dates.append(course_effective_at[course_id])
    registration_dates: dict[str, datetime | None] = {}
    for user in users:
        if user.get("created_at"):
            all_dates.append(_utc(user["created_at"], "users.created_at"))
    for row in enrollments:
        row["enrolled_at"] = _utc(row.get("enrolled_at"), "enrollments.enrolled_at")
        row["completed_at"] = _utc(row["completed_at"], "enrollments.completed_at") if row.get("completed_at") else None
        raw_status = str(row.get("status") or "").strip().lower()
        if raw_status not in _ENROLLMENT_STATUS:
            raise ValueError("source enrollment contains an unsupported status")
        row["analytics_status"] = _ENROLLMENT_STATUS[raw_status]
        progress = _decimal(row.get("progress_percent"), "enrollments.progress_percent")
        if progress > 100:
            raise ValueError("enrollment progress_percent must be between 0 and 100")
        row["analytics_progress"] = progress
        if str(row["course_id"]) not in course_ids:
            raise ValueError("source enrollment references a missing course")
        if str(row["student_id"]) not in user_ids:
            raise ValueError("source enrollment references a missing student")
        all_dates.append(row["enrolled_at"])
        if row["completed_at"]:
            all_dates.append(row["completed_at"])
    for row in payments:
        row["paid_at"] = _utc(row.get("paid_at"), "payments.paid_at")
        amount = _decimal(row.get("amount_vnd"), "payments.amount_vnd", minimum=Decimal("1"))
        if amount != amount.to_integral_value():
            raise ValueError("payment amount_vnd must be an integer VND amount")
        row["analytics_amount"] = int(amount)
        if str(row["course_id"]) not in course_ids or str(row["student_id"]) not in user_ids:
            raise ValueError("source payment references a missing course or student")
        all_dates.append(row["paid_at"])
    for row in recommendation_rows:
        row["run_created_at"] = _utc(row.get("run_created_at"), "recommendation_runs.created_at")
        if str(row["course_id"]) not in course_ids:
            raise ValueError("recommendation item references a course outside the OLTP catalog")
        if row.get("score") is None:
            raise ValueError("recommendation item score is null and cannot be represented in the current fact schema")
        score = _decimal(row["score"], "recommendation_items.score")
        scale = row.get("score_scale")
        upper = Decimal("1") if scale == "0-1" else Decimal("100") if scale == "0-100" else None
        if upper is None or score > upper:
            raise ValueError("recommendation score or score_scale is invalid")
        row["analytics_score"] = score
        row["model_config"] = row.get("model_config") or {}
        all_dates.append(row["run_created_at"])
    enrollment_by_id = {str(row["id"]): row for row in enrollments}
    for row in activity_rows:
        row["activity_at"] = _utc(row.get("activity_at"), "learning activity timestamp")
        if str(row["enrollment_id"]) not in enrollment_by_id:
            raise ValueError("learning activity references a missing enrollment")
        if row["activity_kind"] == "quiz" and row["score"] is not None:
            row["score"] = _decimal(row["score"], "quiz_attempts.score")
        all_dates.append(row["activity_at"])

    date_keys = _upsert_dates(cursor, all_dates)
    _upsert_students(cursor, users, registration_dates, hash_secret, date_keys)

    enrollment_source_keys = [
        f"{_SOURCE_PREFIX}:enrollment:{row['id']}" for row in enrollments
    ]
    cursor.execute(
        """SELECT count(*) AS row_count FROM analytics.fact_enrollment
            WHERE source_enrollment_key = ANY(%s::varchar[])""",
        (enrollment_source_keys,),
    )
    enrollment_updates = int(cursor.fetchone()["row_count"])

    for row in categories:
        cursor.execute(
            """INSERT INTO analytics.dim_category
               (category_natural_key, category_name, category_slug, parent_category_key, category_level)
               VALUES (%s, %s, %s, NULL, 1)
               ON CONFLICT (category_natural_key) DO UPDATE SET
                 category_name = EXCLUDED.category_name,
                 category_slug = EXCLUDED.category_slug""",
            (str(row["id"]), row["name"], row.get("slug")),
        )
    cursor.execute("SELECT category_key, category_natural_key FROM analytics.dim_category")
    category_keys = {str(row["category_natural_key"]): row["category_key"] for row in cursor.fetchall()}
    for row in categories:
        parent_id = str(row["parent_id"]) if row.get("parent_id") is not None else None
        parent_key = category_keys.get(parent_id) if parent_id else None
        if parent_id and parent_key is None:
            raise ValueError("source category references a missing parent category")
        cursor.execute(
            "UPDATE analytics.dim_category SET parent_category_key = %s WHERE category_key = %s",
            (parent_key, category_keys[str(row["id"])]),
        )

    for row in courses:
        course_id = str(row["id"])
        status = status_by_course[course_id]
        price = int(row["price_vnd"]) if row.get("price_vnd") is not None else None
        cursor.execute(
            """INSERT INTO analytics.dim_course
               (course_natural_key, title, offer_type, approval_status, source_name,
                environment, description_present, level, language, price_amount_minor,
                effective_from, effective_to, is_current)
               VALUES (%s, %s, 'INTERNAL', %s, 'SmartEdu', %s, %s, %s, %s, %s, %s, NULL, true)
               ON CONFLICT (course_natural_key, effective_from) DO UPDATE SET
                title = EXCLUDED.title,
                approval_status = EXCLUDED.approval_status,
                environment = EXCLUDED.environment,
                description_present = EXCLUDED.description_present,
                level = EXCLUDED.level,
                language = EXCLUDED.language,
                price_amount_minor = EXCLUDED.price_amount_minor,
                is_current = true
               RETURNING course_key""",
            (
                course_id,
                str(row["title"])[:255],
                status,
                environment,
                bool(row.get("description")),
                _course_level(row.get("level")),
                str(row["language"])[:16] if row.get("language") else None,
                price,
                course_effective_at[course_id],
            ),
        )
        current_course_key = cursor.fetchone()["course_key"]
        cursor.execute(
            "UPDATE analytics.dim_course SET is_current = (course_key = %s) WHERE course_natural_key = %s",
            (current_course_key, course_id),
        )
        category_id = str(row["category_id"]) if row.get("category_id") else None
        if category_id:
            cursor.execute(
                """INSERT INTO analytics.bridge_course_category (course_key, category_key, is_primary)
                   VALUES (%s, %s, true)
                   ON CONFLICT (course_key, category_key) DO UPDATE SET is_primary = true""",
                (current_course_key, category_keys[category_id]),
            )

    cursor.execute(
        "SELECT course_key, course_natural_key FROM analytics.dim_course WHERE is_current = true"
    )
    course_keys = {str(row["course_natural_key"]): row["course_key"] for row in cursor.fetchall()}
    cursor.execute("SELECT student_key, student_hash FROM analytics.dim_student")
    student_key_by_hash = {row["student_hash"]: row["student_key"] for row in cursor.fetchall()}
    student_keys = {
        str(row["id"]): student_key_by_hash[student_digest(f"user:{row['id']}", hash_secret)]
        for row in users
    }

    for row in enrollments:
        enrollment_id = str(row["id"])
        enrolled_at = row["enrolled_at"]
        cursor.execute(
            """INSERT INTO analytics.fact_enrollment
               (date_key, student_key, course_key, completed_date_key, source_enrollment_key,
                enrollment_status, progress_pct, enrolled_count, environment)
               VALUES (%s, %s, %s, %s, %s, %s, %s, 1, %s)
               ON CONFLICT (source_enrollment_key) DO UPDATE SET
                date_key = EXCLUDED.date_key,
                student_key = EXCLUDED.student_key,
                course_key = EXCLUDED.course_key,
                completed_date_key = EXCLUDED.completed_date_key,
                enrollment_status = EXCLUDED.enrollment_status,
                progress_pct = EXCLUDED.progress_pct,
                environment = EXCLUDED.environment""",
            (
                date_keys[enrolled_at.date()],
                student_keys[str(row["student_id"])],
                course_keys[str(row["course_id"])],
                date_keys[row["completed_at"].date()] if row["completed_at"] else None,
                f"{_SOURCE_PREFIX}:enrollment:{enrollment_id}",
                row["analytics_status"],
                row["analytics_progress"],
                environment,
            ),
        )
    cursor.execute(
        """SELECT count(*) AS row_count FROM analytics.fact_enrollment
            WHERE source_enrollment_key LIKE %s""",
        (f"{_SOURCE_PREFIX}:enrollment:%",),
    )
    enrollment_after_count = int(cursor.fetchone()["row_count"])
    if enrollment_after_count != len(enrollments):
        raise ValueError("enrollment reconciliation failed: source and analytics counts differ")

    payment_expected_amount = sum(row["analytics_amount"] for row in payments)
    payment_source_keys = [f"{_SOURCE_PREFIX}:payment:{row['id']}" for row in payments]
    cursor.execute(
        """SELECT count(*) AS row_count, COALESCE(sum(signed_amount_minor), 0) AS amount
             FROM analytics.fact_cash_transaction
            WHERE source_transaction_line_key LIKE %s AND environment = %s""",
        (f"{_SOURCE_PREFIX}:payment:%", environment),
    )
    cash_before = cursor.fetchone()
    if payment_source_keys:
        cursor.execute(
            """SELECT count(*) AS row_count, COALESCE(sum(signed_amount_minor), 0) AS amount
                 FROM analytics.fact_cash_transaction
                WHERE source_transaction_line_key = ANY(%s::varchar[]) AND environment = %s""",
            (payment_source_keys, environment),
        )
        existing_payments = cursor.fetchone()
    else:
        cursor.execute(
            """SELECT count(*) AS row_count, COALESCE(sum(signed_amount_minor), 0) AS amount
                 FROM analytics.fact_cash_transaction WHERE false""",
        )
        existing_payments = cursor.fetchone()
    for row in payments:
        payment_method = str(row.get("payment_method") or "unknown")[:32]
        cursor.execute(
            """INSERT INTO analytics.fact_cash_transaction
               (date_key, student_key, course_key, source_transaction_line_key,
                transaction_type, signed_amount_minor, currency_code, environment,
                payment_method)
               VALUES (%s, %s, %s, %s, 'PAYMENT', %s, 'VND', %s, %s)
               ON CONFLICT (source_transaction_line_key) DO UPDATE SET
                date_key = EXCLUDED.date_key,
                student_key = EXCLUDED.student_key,
                course_key = EXCLUDED.course_key,
                transaction_type = EXCLUDED.transaction_type,
                signed_amount_minor = EXCLUDED.signed_amount_minor,
                currency_code = EXCLUDED.currency_code,
                environment = EXCLUDED.environment,
                payment_method = EXCLUDED.payment_method""",
            (
                date_keys[row["paid_at"].date()],
                student_keys[str(row["student_id"])],
                course_keys[str(row["course_id"])],
                f"{_SOURCE_PREFIX}:payment:{row['id']}",
                row["analytics_amount"],
                environment,
                payment_method,
            ),
        )
    cursor.execute(
        """SELECT count(*) AS row_count, COALESCE(sum(signed_amount_minor), 0) AS amount
             FROM analytics.fact_cash_transaction
            WHERE source_transaction_line_key LIKE %s AND environment = %s""",
        (f"{_SOURCE_PREFIX}:payment:%", environment),
    )
    after_cash = cursor.fetchone()
    _verify_cash_reconciliation(
        cash_before,
        existing_payments,
        after_cash,
        source_count=len(payments),
        source_amount=payment_expected_amount,
    )

    learning_daily: dict[tuple[str, date], dict[str, Any]] = {}
    for row in activity_rows:
        enrollment_id = str(row["enrollment_id"])
        activity_day = row["activity_at"].date()
        entry = learning_daily.setdefault(
            (enrollment_id, activity_day),
            {"learning_minutes": Decimal("0"), "lessons_completed": 0,
             "materials_completed": 0, "quiz_attempt_count": 0,
             "quiz_score_sum": Decimal("0"), "quiz_score_count": 0},
        )
        if row["activity_kind"] == "material":
            entry["materials_completed"] += 1
        elif row["activity_kind"] == "lesson":
            entry["lessons_completed"] += 1
        else:
            entry["quiz_attempt_count"] += 1
            if row["score"] is not None:
                entry["quiz_score_sum"] += row["score"]
                entry["quiz_score_count"] += 1
    learning_keys = [
        (f"{_SOURCE_PREFIX}:enrollment:{enrollment_id}", date_keys[activity_day])
        for enrollment_id, activity_day in learning_daily
    ]
    if learning_keys:
        cursor.execute(
            """SELECT count(*) AS row_count FROM analytics.fact_learning_daily
                WHERE (source_enrollment_key, date_key) IN %s""",
            (tuple(learning_keys),),
        )
        learning_updates = int(cursor.fetchone()["row_count"])
    else:
        learning_updates = 0
    for (enrollment_id, activity_day), values in learning_daily.items():
        enrollment = enrollment_by_id[enrollment_id]
        cursor.execute(
            """INSERT INTO analytics.fact_learning_daily
               (date_key, student_key, course_key, source_enrollment_key,
                learning_minutes, lessons_completed, materials_completed,
                quiz_attempt_count, quiz_score_sum, quiz_score_count)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
               ON CONFLICT (source_enrollment_key, date_key) DO UPDATE SET
                student_key = EXCLUDED.student_key,
                course_key = EXCLUDED.course_key,
                learning_minutes = EXCLUDED.learning_minutes,
                lessons_completed = EXCLUDED.lessons_completed,
                materials_completed = EXCLUDED.materials_completed,
                quiz_attempt_count = EXCLUDED.quiz_attempt_count,
                quiz_score_sum = EXCLUDED.quiz_score_sum,
                quiz_score_count = EXCLUDED.quiz_score_count""",
            (
                date_keys[activity_day],
                student_keys[str(enrollment["student_id"])],
                course_keys[str(enrollment["course_id"])],
                f"{_SOURCE_PREFIX}:enrollment:{enrollment_id}",
                values["learning_minutes"],
                values["lessons_completed"],
                values["materials_completed"],
                values["quiz_attempt_count"],
                values["quiz_score_sum"],
                values["quiz_score_count"],
            ),
        )
    cursor.execute(
        """SELECT count(*) AS row_count FROM analytics.fact_learning_daily
            WHERE source_enrollment_key LIKE %s""",
        (f"{_SOURCE_PREFIX}:enrollment:%",),
    )
    learning_after_count = int(cursor.fetchone()["row_count"])
    if learning_after_count != len(learning_daily):
        raise ValueError("learning reconciliation failed: source and analytics counts differ")

    recommendation_source_keys = [
        f"{_SOURCE_PREFIX}:recommendation-item:{row['item_id']}"
        for row in recommendation_rows
    ]
    if recommendation_source_keys:
        cursor.execute(
            """SELECT count(*) AS row_count FROM analytics.fact_recommendation_event
                WHERE source_recommendation_item_key = ANY(%s::varchar[])""",
            (recommendation_source_keys,),
        )
        recommendation_updates = int(cursor.fetchone()["row_count"])
    else:
        recommendation_updates = 0

    for row in recommendation_rows:
        if row.get("student_id"):
            identity = f"user:{row['student_id']}"
        elif row.get("learner_key"):
            identity = f"learner:{row['learner_key']}"
        else:
            identity = f"anonymous-run:{row['run_id']}"
        digest = student_digest(identity, hash_secret)
        if digest not in student_key_by_hash:
            cursor.execute(
                """INSERT INTO analytics.dim_student (student_hash, privacy_cohort)
                   VALUES (%s, NULL) ON CONFLICT (student_hash) DO NOTHING""",
            (digest,),
            )
            cursor.execute("SELECT student_key FROM analytics.dim_student WHERE student_hash = %s", (digest,))
            student_key_by_hash[digest] = cursor.fetchone()["student_key"]
        model_name = str(row["model_name"])
        version, version_note = _model_version_key(str(row["model_version"]))
        model_config = row["model_config"]
        if isinstance(model_config, str):
            model_config = json.loads(model_config)
        embedding_version = model_config.get("embedding_model") or model_config.get("embedding_revision")
        cursor.execute(
            """INSERT INTO analytics.dim_model
               (model_name, model_version, embedding_model_version, score_scale, description)
               VALUES (%s, %s, %s, %s, %s)
               ON CONFLICT (model_name, model_version) DO UPDATE SET
                 embedding_model_version = EXCLUDED.embedding_model_version,
                 score_scale = EXCLUDED.score_scale,
                 description = COALESCE(EXCLUDED.description, analytics.dim_model.description)""",
            (model_name, version, str(embedding_version)[:128] if embedding_version else None,
             row["score_scale"], version_note),
        )
        cursor.execute("SELECT model_key FROM analytics.dim_model WHERE model_name = %s AND model_version = %s", (model_name, version))
        model_key = cursor.fetchone()["model_key"]
        dataset_version = str(row["dataset_version_id"])
        cursor.execute(
            """INSERT INTO analytics.dim_dataset_version (version, status)
               VALUES (%s, 'published') ON CONFLICT (version) DO NOTHING""",
            (dataset_version,),
        )
        cursor.execute("SELECT dataset_version_key FROM analytics.dim_dataset_version WHERE version = %s", (dataset_version,))
        dataset_key = cursor.fetchone()["dataset_version_key"]
        score_components = row.get("score_components") or {}
        if isinstance(score_components, str):
            score_components = json.loads(score_components)
        values = []
        for component in ("S", "G", "L"):
            value = score_components.get(component)
            if value is None:
                values.append(None)
            else:
                normalized = _decimal(value, f"score_components.{component}")
                if normalized > 1:
                    raise ValueError(f"score component {component} must be between 0 and 1")
                values.append(normalized)
        course_key = course_keys[str(row["course_id"])]
        cursor.execute(
            """INSERT INTO analytics.fact_recommendation_event
               (date_key, student_key, course_key, model_key, dataset_version_key,
                source_recommendation_item_key, request_id, rank_position, score,
                score_scale, score_component_s, score_component_g, score_component_l,
                impression_count, click_count, enrollment_count, environment)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 0, 0, 0, %s)
               ON CONFLICT (source_recommendation_item_key) DO UPDATE SET
                date_key = EXCLUDED.date_key,
                student_key = EXCLUDED.student_key,
                course_key = EXCLUDED.course_key,
                model_key = EXCLUDED.model_key,
                dataset_version_key = EXCLUDED.dataset_version_key,
                request_id = EXCLUDED.request_id,
                rank_position = EXCLUDED.rank_position,
                score = EXCLUDED.score,
                score_scale = EXCLUDED.score_scale,
                score_component_s = EXCLUDED.score_component_s,
                score_component_g = EXCLUDED.score_component_g,
                score_component_l = EXCLUDED.score_component_l,
                environment = EXCLUDED.environment""",
            (
                date_keys[row["run_created_at"].date()],
                student_key_by_hash[digest],
                course_key,
                model_key,
                dataset_key,
                f"{_SOURCE_PREFIX}:recommendation-item:{row['item_id']}",
                str(row["request_id"]),
                int(row["rank"]),
                row["analytics_score"],
                row["score_scale"],
                *values,
                environment,
            ),
        )
    cursor.execute(
        """SELECT count(*) AS row_count FROM analytics.fact_recommendation_event
            WHERE source_recommendation_item_key LIKE %s""",
        (f"{_SOURCE_PREFIX}:recommendation-item:%",),
    )
    recommendation_after_count = int(cursor.fetchone()["row_count"])
    if recommendation_after_count != len(recommendation_rows):
        raise ValueError("recommendation reconciliation failed: source and analytics counts differ")

    read_count = len(categories) + len(courses) + len(enrollments) + len(payments) + len(recommendation_rows) + len(activity_rows)
    fact_rows = len(enrollments) + len(payments) + len(learning_daily) + len(recommendation_rows)
    updated_rows = (
        enrollment_updates
        + int(existing_payments["row_count"])
        + learning_updates
        + recommendation_updates
    )
    return {
        "rows_read": read_count,
        "rows_inserted": fact_rows - updated_rows,
        "rows_updated": updated_rows,
        "rows_rejected": 0,
        "cash_before_count": int(cash_before["row_count"]),
        "cash_before_amount_minor": int(cash_before["amount"]),
        "cash_after_count": int(after_cash["row_count"]),
        "cash_after_amount_minor": int(after_cash["amount"]),
        "source_payment_count": len(payments),
        "source_payment_amount_minor": payment_expected_amount,
    }


def _course_level(value: object) -> str | None:
    if value is None:
        return None
    normalized = str(value).strip().upper().replace(" ", "_")
    aliases = {"ALL": "ALL_LEVELS", "ALL_LEVEL": "ALL_LEVELS", "ALL_LEVELS": "ALL_LEVELS"}
    normalized = aliases.get(normalized, normalized)
    if normalized not in {"BEGINNER", "INTERMEDIATE", "ADVANCED", "ALL_LEVELS"}:
        raise ValueError("source course contains an unsupported level")
    return normalized


def _write_failed_batch(
    connect: Callable[[], Any], *, batch_id: str, environment: str, error: Exception,
) -> None:
    """Persist a failure marker outside the failed fact transaction."""
    connection = None
    try:
        connection = connect()
        with connection.cursor() as cursor:
            cursor.execute(
                """INSERT INTO analytics.etl_batch_logs
                   (batch_uuid, source_name, environment, started_at, finished_at,
                    status, rows_read, rows_inserted, rows_updated, rows_rejected, error_summary)
                   VALUES (%s, %s, %s, now(), now(), 'failed', 0, 0, 0, 0, %s)
                   ON CONFLICT (batch_uuid) DO UPDATE SET
                    finished_at = now(), status = 'failed',
                    error_summary = EXCLUDED.error_summary
                   WHERE analytics.etl_batch_logs.status <> 'success'""",
                (batch_id, _SOURCE_PREFIX, environment, f"Batch rolled back ({type(error).__name__})"),
            )
        connection.commit()
    except Exception:
        if connection:
            connection.rollback()
        logger.exception("Could not persist failed analytics ETL status")
    finally:
        if connection:
            connection.close()


def run_analytics_batch(
    *,
    batch_id: str | None = None,
    environment: str | None = None,
    hash_secret: str | None = None,
    connection_factory: Callable[[], Any] | None = None,
) -> dict[str, Any]:
    """Load one atomic source snapshot; reusing a successful batch ID is a no-op."""
    selected_batch = str(UUID(batch_id)) if batch_id else str(uuid4())
    selected_environment = _environment(environment or os.getenv("ANALYTICS_SOURCE_ENVIRONMENT"))
    selected_hash_secret = hash_secret if hash_secret is not None else os.getenv("ANALYTICS_STUDENT_HASH_SECRET", "")
    if len(selected_hash_secret.encode("utf-8")) < 32:
        raise ValueError("ANALYTICS_STUDENT_HASH_SECRET must contain at least 32 bytes")
    if connection_factory is None:
        from src.utils.database import connect_db

        connection_factory = connect_db

    connection = connection_factory()
    try:
        connection.set_session(isolation_level="REPEATABLE READ")
        cursor_context = (
            connection.cursor(cursor_factory=RealDictCursor)
            if RealDictCursor is not None
            else connection.cursor()
        )
        with cursor_context as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(%s)", (_BATCH_LOCK_KEY,))
            cursor.execute(
                "SELECT batch_id, status FROM analytics.etl_batch_logs WHERE batch_uuid = %s FOR UPDATE",
                (selected_batch,),
            )
            previous = cursor.fetchone()
            if previous and previous["status"] == "success":
                connection.commit()
                return {"batch_id": selected_batch, "status": "success", "already_succeeded": True}
            if previous:
                cursor.execute(
                    """UPDATE analytics.etl_batch_logs SET source_name = %s, environment = %s,
                       started_at = now(), finished_at = NULL, status = 'running',
                       rows_read = 0, rows_inserted = 0, rows_updated = 0,
                       rows_rejected = 0, error_summary = NULL WHERE batch_uuid = %s""",
                    (_SOURCE_PREFIX, selected_environment, selected_batch),
                )
            else:
                cursor.execute(
                    """INSERT INTO analytics.etl_batch_logs
                       (batch_uuid, source_name, environment, started_at, status)
                       VALUES (%s, %s, %s, now(), 'running')""",
                    (selected_batch, _SOURCE_PREFIX, selected_environment),
                )
            metrics = _load_and_upsert(
                cursor,
                environment=selected_environment,
                hash_secret=selected_hash_secret,
            )
            cursor.execute(
                """UPDATE analytics.etl_batch_logs SET finished_at = now(), status = 'success',
                   rows_read = %s, rows_inserted = %s, rows_updated = %s,
                   rows_rejected = %s, error_summary = NULL WHERE batch_uuid = %s""",
                (metrics["rows_read"], metrics["rows_inserted"], metrics["rows_updated"],
                 metrics["rows_rejected"], selected_batch),
            )
        connection.commit()
        return {"batch_id": selected_batch, "status": "success", **metrics}
    except Exception as error:
        connection.rollback()
        _write_failed_batch(
            connection_factory,
            batch_id=selected_batch,
            environment=selected_environment,
            error=error,
        )
        raise
    finally:
        connection.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch-id", help="Optional UUID to make a manual retry idempotent")
    parser.add_argument(
        "--environment",
        choices=("REAL", "SANDBOX", "DEMO"),
        default=os.getenv("ANALYTICS_SOURCE_ENVIRONMENT"),
        help="Explicit provenance label; no environment is inferred from payment method",
    )
    args = parser.parse_args()
    result = run_analytics_batch(batch_id=args.batch_id, environment=args.environment)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
