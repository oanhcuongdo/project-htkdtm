"""ETL Pipeline Module - SmartEdu Data Warehouse (analytics schema).

Module 10: Batch ETL Idempotent & Kiem tra nap
Phu trach: Nguyen Van Tien (AI Goi y & Data Warehouse / BI)

Cac tinh nang cot loi:
1. Trích xuất (Extract) du lieu tu OLTP (public schema) va tai (Load) sang DW (analytics schema).
2. UPSERT theo khoa nguon (source natural keys) dam bao tinh luy nghiem (Idempotency).
   Chay lap lai nhieu lan khong lam tang so dem hay nhan doi doanh thu.
3. Ghi nhat ky chi tiet vao analytics.etl_batch_logs (batch_id, started_at, finished_at, status, rows).
4. Tu dong kiem tra toan ven khoa ngoai, mien gia tri va doi chieu tong tien (Financial Reconciliation)
   truoc va sau khi nap.
5. Co che Rollback: Bat ky loi nao xay ra se rollback toan bo du lieu va danh dau status = 'failed'.
"""

import argparse
import hashlib
import hmac
import logging
import os
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from uuid import uuid4

from sqlalchemy import (
    and_,
    create_engine,
    func,
    select,
)
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session, sessionmaker

# Resolve backend models both from the repository and from the packaged worker image.
ETL_ROOT = Path(__file__).resolve().parents[1]
BACKEND_ROOT = ETL_ROOT / "src" / "backend"
if not (BACKEND_ROOT / "app" / "models").is_dir():
    BACKEND_ROOT = ETL_ROOT
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

# Import cac model analytics va OLTP
from app.models.analytics import (  # noqa: E402
    DimCategory,
    DimCourse,
    DimDate,
    DimModel,
    DimStudent,
    EtlBatchLog,
    FactCashTransaction,
    FactEnrollment,
    FactLearningDaily,
    FactRecommendationEvent,
)
from app.models.category import Category  # noqa: E402
from app.models.course import Course  # noqa: E402
from app.models.course_content import QuizAttempt  # noqa: E402
from app.models.enrollment import Enrollment  # noqa: E402
from app.models.lesson_progress import LessonProgress  # noqa: E402
from app.models.material_progress import MaterialProgress  # noqa: E402
from app.models.payment import Payment  # noqa: E402
from app.models.user import User  # noqa: E402

try:
    from app.models.recommendation import RecommendationItem, RecommendationRun
except ImportError:
    RecommendationItem, RecommendationRun = None, None

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] [ETL] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("analytics_etl")


class FinancialReconciliationError(Exception):
    """Ngoai le khi tong tien nguon va dich khong khop sau khi chay batch."""
    pass


class IntegrityValidationError(Exception):
    """Ngoai le khi vi pham rang buoc toan ven khoa ngoai hoac mien gia tri."""
    pass


class AnalyticsETLEngine:
    """Loi thuc thi Batch ETL idempotent tu OLTP sang Data Warehouse (analytics)."""

    VALID_ENVIRONMENTS = frozenset({"REAL", "SANDBOX", "DEMO"})
    VALID_ENROLLMENT_STATUSES = frozenset({"active", "completed", "cancelled"})
    ELIGIBLE_PAYMENT_STATUSES = ("completed", "paid", "success")

    def __init__(
        self,
        engine,
        privacy_salt: Optional[str] = None,
    ) -> None:
        self.engine = engine
        configured_salt = privacy_salt or os.getenv("ANALYTICS_PII_HMAC_KEY")
        if not configured_salt or len(configured_salt.encode("utf-8")) < 32:
            raise ValueError(
                "ANALYTICS_PII_HMAC_KEY must be configured with at least 32 bytes"
            )
        self.privacy_salt = configured_salt.encode("utf-8")
        self.SessionLocal = sessionmaker(bind=self.engine, expire_on_commit=False)

    def anonymize_user_id(self, user_id: Any) -> str:
        """Bam an danh ID nguoi dung bang HMAC-SHA256, loai bo 100% PII."""
        user_str = str(user_id).strip().lower()
        return hmac.new(self.privacy_salt, user_str.encode("utf-8"), hashlib.sha256).hexdigest()

    def _count_source_rows(self, session: Session) -> int:
        """Return the number of source records examined by this batch."""
        source_models = [
            User,
            Course,
            Category,
            Payment,
            Enrollment,
            LessonProgress,
            MaterialProgress,
            QuizAttempt,
        ]
        if RecommendationRun is not None and RecommendationItem is not None:
            source_models.extend([RecommendationRun, RecommendationItem])
        return sum(
            session.scalar(select(func.count()).select_from(model)) or 0
            for model in source_models
        )

    def _validate_source_data(self, session: Session) -> None:
        """Reject invalid source values instead of silently normalizing or dropping rows."""
        invalid_payment = session.scalar(
            select(Payment.id)
            .where(
                Payment.payment_status.in_(self.ELIGIBLE_PAYMENT_STATUSES),
                Payment.amount_vnd <= 0,
            )
            .limit(1)
        )
        if invalid_payment is not None:
            raise IntegrityValidationError(
                f"Payment {invalid_payment} has a non-positive amount."
            )

        invalid_course = session.scalar(
            select(Course.id).where(Course.price_vnd < 0).limit(1)
        )
        if invalid_course is not None:
            raise IntegrityValidationError(
                f"Course {invalid_course} has a negative price."
            )

        invalid_enrollment = session.scalar(
            select(Enrollment.id)
            .where(
                (Enrollment.progress_percent < 0)
                | (Enrollment.progress_percent > 100)
                | (~Enrollment.status.in_(self.VALID_ENROLLMENT_STATUSES))
            )
            .limit(1)
        )
        if invalid_enrollment is not None:
            raise IntegrityValidationError(
                f"Enrollment {invalid_enrollment} has an invalid status or progress."
            )

    def _upsert_by_source_key(
        self,
        session: Session,
        model: Any,
        source_key: Dict[str, Any],
        values: Dict[str, Any],
        update_fields: Tuple[str, ...],
    ) -> Tuple[int, int]:
        """Atomically insert or update a row using its stable source key."""
        conditions = [
            getattr(model, field) == value for field, value in source_key.items()
        ]
        primary_key = next(iter(model.__table__.primary_key.columns))
        existed = (
            session.scalar(select(primary_key).where(and_(*conditions))) is not None
        )
        dialect_name = session.get_bind().dialect.name

        if dialect_name == "postgresql":
            insert_statement = postgresql_insert(model.__table__).values(**values)
        elif dialect_name == "sqlite":
            insert_statement = sqlite_insert(model.__table__).values(**values)
        else:
            row = session.scalar(select(model).where(and_(*conditions)))
            if row is None:
                session.add(model(**values))
            else:
                for field in update_fields:
                    setattr(row, field, values[field])
            return (0, 1) if existed else (1, 0)

        statement = insert_statement.on_conflict_do_update(
            index_elements=[
                model.__table__.c[field] for field in source_key
            ],
            set_={
                field: getattr(insert_statement.excluded, field)
                for field in update_fields
            },
        )
        session.execute(statement)
        return (0, 1) if existed else (1, 0)

    def _validate_fact_foreign_keys(self, session: Session) -> None:
        """Explicitly verify DW fact references before committing the batch."""
        checks = (
            (
                FactCashTransaction,
                (
                    (DimDate, FactCashTransaction.date_key == DimDate.date_key, DimDate.date_key),
                    (
                        DimStudent,
                        FactCashTransaction.student_key == DimStudent.student_key,
                        DimStudent.student_key,
                    ),
                    (
                        DimCourse,
                        FactCashTransaction.course_key == DimCourse.course_key,
                        DimCourse.course_key,
                    ),
                ),
            ),
            (
                FactEnrollment,
                (
                    (DimDate, FactEnrollment.date_key == DimDate.date_key, DimDate.date_key),
                    (
                        DimStudent,
                        FactEnrollment.student_key == DimStudent.student_key,
                        DimStudent.student_key,
                    ),
                    (
                        DimCourse,
                        FactEnrollment.course_key == DimCourse.course_key,
                        DimCourse.course_key,
                    ),
                ),
            ),
            (
                FactLearningDaily,
                (
                    (DimDate, FactLearningDaily.date_key == DimDate.date_key, DimDate.date_key),
                    (
                        DimStudent,
                        FactLearningDaily.student_key == DimStudent.student_key,
                        DimStudent.student_key,
                    ),
                    (
                        DimCourse,
                        FactLearningDaily.course_key == DimCourse.course_key,
                        DimCourse.course_key,
                    ),
                ),
            ),
            (
                FactRecommendationEvent,
                (
                    (
                        DimDate,
                        FactRecommendationEvent.date_key == DimDate.date_key,
                        DimDate.date_key,
                    ),
                    (
                        DimStudent,
                        FactRecommendationEvent.student_key == DimStudent.student_key,
                        DimStudent.student_key,
                    ),
                    (
                        DimCourse,
                        FactRecommendationEvent.course_key == DimCourse.course_key,
                        DimCourse.course_key,
                    ),
                    (
                        DimModel,
                        FactRecommendationEvent.model_key == DimModel.model_key,
                        DimModel.model_key,
                    ),
                ),
            ),
        )
        for fact_model, references in checks:
            for dimension_model, join_condition, dimension_key in references:
                orphan_count = session.scalar(
                    select(func.count())
                    .select_from(fact_model)
                    .outerjoin(dimension_model, join_condition)
                    .where(dimension_key.is_(None))
                )
                if orphan_count:
                    raise IntegrityValidationError(
                        f"{fact_model.__tablename__} has {orphan_count} orphaned "
                        f"reference(s) to {dimension_model.__tablename__}."
                    )

    def get_or_create_date_key(self, session: Session, dt: Optional[datetime | date]) -> int:
        """Lay date_key (YYYYMMDD) va dam bao DimDate da ton tai."""
        if not dt:
            dt = datetime.now(timezone.utc).date()
        elif isinstance(dt, datetime):
            dt = dt.date()

        date_key = dt.year * 10000 + dt.month * 100 + dt.day

        existing = session.get(DimDate, date_key)
        if not existing:
            dim_date = DimDate(
                date_key=date_key,
                calendar_date=dt,
                day_of_month=dt.day,
                day_of_week=dt.isoweekday(),
                day_name=dt.strftime("%A"),
                day_of_year=dt.timetuple().tm_yday,
                week_of_year=int(dt.strftime("%V")),
                month_number=dt.month,
                month_name=dt.strftime("%B"),
                quarter_number=((dt.month - 1) // 3) + 1,
                year_number=dt.year,
                is_weekend=dt.isoweekday() in (6, 7),
                is_month_end=(dt.month != (dt.replace(day=28) if dt.day < 28 else dt).month),
            )
            session.add(dim_date)
            session.flush()

        return date_key

    # ------------------------------------------------------------------------
    # 1. SYNCHRONIZE DIMENSIONS
    # ------------------------------------------------------------------------

    def sync_dim_students(self, session: Session) -> Tuple[int, int]:
        """Dong bo hoc vien sang DimStudent (An danh hoa PII bang HMAC-SHA256)."""
        users = session.scalars(select(User).where(User.role == "student")).all()
        inserted, updated = 0, 0

        for user in users:
            student_hash = self.anonymize_user_id(user.id)
            reg_date_key = self.get_or_create_date_key(session, user.created_at)

            dim_student = session.scalar(
                select(DimStudent).where(DimStudent.student_hash == student_hash)
            )
            cohort = f"role_{user.role}" if user.role else "general_student"

            if not dim_student:
                new_student = DimStudent(
                    student_hash=student_hash,
                    privacy_cohort=cohort,
                    registration_date_key=reg_date_key,
                    created_at=user.created_at or datetime.now(timezone.utc),
                    updated_at=datetime.now(timezone.utc),
                )
                session.add(new_student)
                inserted += 1
            else:
                dim_student.privacy_cohort = cohort
                dim_student.updated_at = datetime.now(timezone.utc)
                updated += 1

        session.flush()
        return inserted, updated

    def sync_dim_courses(self, session: Session) -> Tuple[int, int]:
        """Dong bo danh muc khoa hoc sang DimCourse (Ho tro SCD Type 2)."""
        courses = session.scalars(select(Course)).all()
        inserted, updated = 0, 0

        for course in courses:
            natural_key = str(course.id)
            dim_course = session.scalar(
                select(DimCourse).where(
                    (DimCourse.course_natural_key == natural_key) & (DimCourse.is_current.is_(True))
                )
            )

            # Map cac thuoc tinh
            offer_type = getattr(course, "offer_type", "INTERNAL") or "INTERNAL"
            approval_status = "approved" if getattr(course, "is_published", True) else "draft"
            price_minor = int(course.price_vnd) if getattr(course, "price_vnd", None) is not None else 0

            if not dim_course:
                new_course = DimCourse(
                    course_natural_key=natural_key,
                    title=course.title or "Untitled Course",
                    offer_type=offer_type,
                    approval_status=approval_status,
                    source_name="SmartEdu",
                    price_amount_minor=price_minor,
                    effective_from=datetime.now(timezone.utc),
                    is_current=True,
                )
                session.add(new_course)
                inserted += 1
            else:
                # Neu thong tin thay doi -> Cap nhat ban ghi hien tai hoac phien ban hoa
                dim_course.title = course.title or dim_course.title
                dim_course.price_amount_minor = price_minor
                dim_course.offer_type = offer_type
                dim_course.approval_status = approval_status
                updated += 1

        session.flush()
        return inserted, updated

    def sync_dim_categories(self, session: Session) -> Tuple[int, int]:
        """Dong bo danh muc sang DimCategory."""
        categories = session.scalars(select(Category)).all()
        inserted, updated = 0, 0

        for cat in categories:
            natural_key = str(cat.id)
            dim_cat = session.scalar(
                select(DimCategory).where(DimCategory.category_natural_key == natural_key)
            )
            if not dim_cat:
                new_cat = DimCategory(
                    category_natural_key=natural_key,
                    category_name=cat.name,
                    category_slug=getattr(cat, "slug", None),
                    category_level=1,
                )
                session.add(new_cat)
                inserted += 1
            else:
                dim_cat.category_name = cat.name
                dim_cat.category_slug = getattr(cat, "slug", None)
                updated += 1

        session.flush()
        return inserted, updated

    def sync_dim_models(self, session: Session) -> Tuple[int, int]:
        """Khoi tao cac mo hinh AI trong DimModel."""
        standard_models = [
            ("M0", "m0-tfidf-v1.0", "0-100", "Baseline TF-IDF cosine similarity"),
            ("M1", "m1-minilm-v1.0", "0-100", "Semantic embedding ranking"),
            ("M2", "m2-hybrid-v1.0", "0-100", "Hybrid ranker combining S, G, L"),
            ("PopularityFallback", "fallback-pop-v1.0", "0-100", "Cold-start popularity fallback"),
        ]
        inserted, updated = 0, 0
        for name, version, scale, desc in standard_models:
            model = session.scalar(
                select(DimModel).where(
                    (DimModel.model_name == name) & (DimModel.model_version == version)
                )
            )
            if not model:
                session.add(
                    DimModel(
                        model_name=name,
                        model_version=version,
                        score_scale=scale,
                        description=desc,
                        created_at=datetime.now(timezone.utc),
                    )
                )
                inserted += 1
            else:
                model.description = desc
                updated += 1

        session.flush()
        return inserted, updated

    # ------------------------------------------------------------------------
    # 2. SYNCHRONIZE FACTS
    # ------------------------------------------------------------------------

    def sync_fact_cash_transactions(
        self, session: Session, environment: str = "SANDBOX"
    ) -> Tuple[int, int]:
        """Nap FactCashTransaction tu OLTP payments voi grain: 1 khoan thu/hoan theo dong don."""
        payments = session.scalars(
            select(Payment).where(Payment.payment_status.in_(self.ELIGIBLE_PAYMENT_STATUSES))
        ).all()
        inserted, updated = 0, 0

        for pay in payments:
            # Tra cuu khoa Dimension
            student_hash = self.anonymize_user_id(pay.student_id)
            dim_student = session.scalar(
                select(DimStudent).where(DimStudent.student_hash == student_hash)
            )
            dim_course = session.scalar(
                select(DimCourse).where(
                    (DimCourse.course_natural_key == str(pay.course_id)) & (DimCourse.is_current.is_(True))
                )
            )
            date_key = self.get_or_create_date_key(session, pay.paid_at or pay.created_at)

            # Rang buoc khoa ngoai
            if not dim_student or not dim_course:
                raise IntegrityValidationError(
                    f"Payment {pay.id} references a missing student or course dimension."
                )

            line_key = f"pay_{pay.id}"
            signed_amount = int(pay.amount_vnd)
            txn_type = "PAYMENT" if signed_amount >= 0 else "REFUND"
            values = {
                "date_key": date_key,
                "student_key": dim_student.student_key,
                "course_key": dim_course.course_key,
                "source_transaction_line_key": line_key,
                "transaction_type": txn_type,
                "signed_amount_minor": signed_amount,
                "currency_code": "VND",
                "environment": environment,
                "payment_method": pay.payment_method or "SANDBOX_MOCK",
                "created_at": pay.paid_at or pay.created_at or datetime.now(timezone.utc),
            }
            ins, upd = self._upsert_by_source_key(
                session,
                FactCashTransaction,
                {"source_transaction_line_key": line_key},
                values,
                (
                    "date_key",
                    "student_key",
                    "course_key",
                    "transaction_type",
                    "signed_amount_minor",
                    "currency_code",
                    "environment",
                    "payment_method",
                ),
            )
            inserted += ins
            updated += upd

        session.flush()
        return inserted, updated

    def sync_fact_enrollments(
        self, session: Session, environment: str = "SANDBOX"
    ) -> Tuple[int, int]:
        """Nap FactEnrollment voi grain: 1 luot ghi danh vao 1 khoa hoc. TUYET DOI KHONG LUU TIEN."""
        enrollments = session.scalars(select(Enrollment)).all()
        inserted, updated = 0, 0

        for enr in enrollments:
            student_hash = self.anonymize_user_id(enr.student_id)
            dim_student = session.scalar(
                select(DimStudent).where(DimStudent.student_hash == student_hash)
            )
            dim_course = session.scalar(
                select(DimCourse).where(
                    (DimCourse.course_natural_key == str(enr.course_id)) & (DimCourse.is_current.is_(True))
                )
            )
            enrolled_date_key = self.get_or_create_date_key(session, enr.enrolled_at)
            completed_date_key = (
                self.get_or_create_date_key(session, enr.completed_at) if enr.completed_at else None
            )

            if not dim_student or not dim_course:
                raise IntegrityValidationError(
                    f"Enrollment {enr.id} references a missing student or course dimension."
                )

            source_key = f"enr_{enr.id}"
            progress_val = float(getattr(enr, "progress_percent", 0.0) or 0.0)
            status_val = str(getattr(enr, "status", "active") or "active").lower()
            values = {
                "date_key": enrolled_date_key,
                "student_key": dim_student.student_key,
                "course_key": dim_course.course_key,
                "completed_date_key": completed_date_key,
                "source_enrollment_key": source_key,
                "enrollment_status": status_val,
                "progress_pct": progress_val,
                "enrolled_count": 1,
                "environment": environment,
                "created_at": enr.enrolled_at or datetime.now(timezone.utc),
            }
            ins, upd = self._upsert_by_source_key(
                session,
                FactEnrollment,
                {"source_enrollment_key": source_key},
                values,
                (
                    "date_key",
                    "student_key",
                    "course_key",
                    "completed_date_key",
                    "enrollment_status",
                    "progress_pct",
                    "enrolled_count",
                    "environment",
                ),
            )
            inserted += ins
            updated += upd

        session.flush()
        return inserted, updated

    def sync_fact_learning_daily(self, session: Session) -> Tuple[int, int]:
        """Nap FactLearningDaily tu tien do bai hoc va quiz attempts theo grain: (enrollment, date)."""
        enrollments = session.scalars(select(Enrollment)).all()
        inserted, updated = 0, 0

        for enr in enrollments:
            student_hash = self.anonymize_user_id(enr.student_id)
            dim_student = session.scalar(
                select(DimStudent).where(DimStudent.student_hash == student_hash)
            )
            dim_course = session.scalar(
                select(DimCourse).where(
                    (DimCourse.course_natural_key == str(enr.course_id)) & (DimCourse.is_current.is_(True))
                )
            )
            if not dim_student or not dim_course:
                raise IntegrityValidationError(
                    f"Enrollment {enr.id} references a missing student or course dimension."
                )

            # Tong hop tien do theo ngay
            activity_date = enr.last_accessed_at or enr.enrolled_at or datetime.now(timezone.utc)
            date_key = self.get_or_create_date_key(session, activity_date)

            source_enrollment_key = f"enr_{enr.id}"

            # Tinh toan tien do thuc te tu lesson progress
            lessons_done = session.scalar(
                select(func.count(LessonProgress.id)).where(
                    (LessonProgress.enrollment_id == enr.id) & (LessonProgress.completed.is_(True))
                )
            ) or 0

            # Quiz attempts
            quiz_count = session.scalar(
                select(func.count(QuizAttempt.id)).where(QuizAttempt.enrollment_id == enr.id)
            ) or 0
            quiz_sum = session.scalar(
                select(func.sum(QuizAttempt.score)).where(QuizAttempt.enrollment_id == enr.id)
            ) or 0.0

            # Uoc tinh thoi luong hoc hop le: 15 phut moi bai hoan thanh
            est_minutes = float(lessons_done * 15.0)

            values = {
                "date_key": date_key,
                "student_key": dim_student.student_key,
                "course_key": dim_course.course_key,
                "source_enrollment_key": source_enrollment_key,
                "learning_minutes": est_minutes,
                "lessons_completed": lessons_done,
                "materials_completed": 0,
                "quiz_attempt_count": quiz_count,
                "quiz_score_sum": float(quiz_sum),
                "quiz_score_count": quiz_count,
                "created_at": datetime.now(timezone.utc),
            }
            ins, upd = self._upsert_by_source_key(
                session,
                FactLearningDaily,
                {
                    "source_enrollment_key": source_enrollment_key,
                    "date_key": date_key,
                },
                values,
                (
                    "student_key",
                    "course_key",
                    "learning_minutes",
                    "lessons_completed",
                    "materials_completed",
                    "quiz_attempt_count",
                    "quiz_score_sum",
                    "quiz_score_count",
                ),
            )
            inserted += ins
            updated += upd

        session.flush()
        return inserted, updated

    def sync_fact_recommendation_events(self, session: Session) -> Tuple[int, int]:
        """Nap FactRecommendationEvent tu recommendation runs/items."""
        if not RecommendationRun or not RecommendationItem:
            return 0, 0

        runs = session.scalars(select(RecommendationRun)).all()
        inserted, updated = 0, 0

        for run in runs:
            dim_model = session.scalar(
                select(DimModel).where(
                    (DimModel.model_name == run.model_name)
                    & (DimModel.model_version == run.model_version)
                )
            )
            if not dim_model:
                raise IntegrityValidationError(
                    f"Recommendation run {run.id} references a missing model dimension."
                )

            date_key = self.get_or_create_date_key(session, run.created_at)

            # Student dimension
            if run.student_id:
                s_hash = self.anonymize_user_id(run.student_id)
                s_dim = session.scalar(select(DimStudent).where(DimStudent.student_hash == s_hash))
            else:
                s_dim = session.get(DimStudent, 1)
            if not s_dim:
                raise IntegrityValidationError(
                    f"Recommendation run {run.id} references a missing student dimension."
                )
            student_key = s_dim.student_key

            items = session.scalars(
                select(RecommendationItem).where(RecommendationItem.run_id == run.id)
            ).all()

            for item in items:
                dim_course = session.scalar(
                    select(DimCourse).where(
                        (DimCourse.course_natural_key == str(item.course_id))
                        & (DimCourse.is_current.is_(True))
                    )
                )
                if not dim_course:
                    raise IntegrityValidationError(
                        f"Recommendation item {item.id} references a missing course dimension."
                    )

                item_key = f"rec_item_{item.id}"
                comps = item.score_components or {}
                s_val = comps.get("S")
                g_val = comps.get("G")
                l_val = comps.get("L")
                values = {
                    "date_key": date_key,
                    "student_key": student_key,
                    "course_key": dim_course.course_key,
                    "model_key": dim_model.model_key,
                    "dataset_version_key": None,
                    "source_recommendation_item_key": item_key,
                    "request_id": str(run.request_id),
                    "rank_position": item.rank,
                    "score": float(item.score),
                    "score_scale": item.score_scale or "0-100",
                    "score_component_s": float(s_val) if s_val is not None else None,
                    "score_component_g": float(g_val) if g_val is not None else None,
                    "score_component_l": float(l_val) if l_val is not None else None,
                    "impression_count": 1,
                    "click_count": 0,
                    "enrollment_count": 0,
                    "created_at": run.created_at or datetime.now(timezone.utc),
                }
                ins, upd = self._upsert_by_source_key(
                    session,
                    FactRecommendationEvent,
                    {"source_recommendation_item_key": item_key},
                    values,
                    (
                        "date_key",
                        "student_key",
                        "course_key",
                        "model_key",
                        "dataset_version_key",
                        "request_id",
                        "rank_position",
                        "score",
                        "score_scale",
                        "score_component_s",
                        "score_component_g",
                        "score_component_l",
                        "impression_count",
                        "click_count",
                        "enrollment_count",
                    ),
                )
                inserted += ins
                updated += upd

        session.flush()
        return inserted, updated

    # ------------------------------------------------------------------------
    # 3. FINANCIAL RECONCILIATION & VALIDATION
    # ------------------------------------------------------------------------

    def reconcile_financial_data(
        self,
        session: Session,
        environment: str = "SANDBOX",
        expected_source_total: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Kiem tra doi chieu toan ven tong tien giua OLTP (nguon) va DW (dich)."""
        source_total = expected_source_total
        if source_total is None:
            source_total = session.scalar(
                select(func.coalesce(func.sum(Payment.amount_vnd), 0)).where(
                    Payment.payment_status.in_(self.ELIGIBLE_PAYMENT_STATUSES)
                )
            ) or 0

        dw_total = session.scalar(
            select(func.coalesce(func.sum(FactCashTransaction.signed_amount_minor), 0)).where(
                (FactCashTransaction.environment == environment)
                & (FactCashTransaction.transaction_type == "PAYMENT")
            )
        ) or 0

        diff = abs(int(source_total) - int(dw_total))
        logger.info(
            f"Financial Reconciliation: OLTP Source={source_total:,} VND, DW Target={dw_total:,} VND (Diff={diff})"
        )

        if diff != 0:
            raise FinancialReconciliationError(
                f"Lech doanh thu giua OLTP ({source_total:,} VND) va Data Warehouse ({dw_total:,} VND)! "
                f"Sai lech: {diff:,} VND."
            )

        return {
            "source_total_vnd": int(source_total),
            "dw_total_minor": int(dw_total),
            "reconciliation_status": "MATCHED",
            "difference": 0,
        }

    # ------------------------------------------------------------------------
    # 4. MAIN BATCH EXECUTION WITH ROLLBACK & AUDIT LOGGING
    # ------------------------------------------------------------------------

    def run_batch(
        self,
        batch_uuid: Optional[str] = None,
        source_name: str = "PostgreSQL_OLTP",
        dataset_version: Optional[str] = None,
        environment: str = "SANDBOX",
        dry_run: bool = False,
    ) -> Dict[str, Any]:
        """Thuc thi toan bo Batch ETL: khoi tao log, sync dimensions, sync facts, doi chieu va commit/rollback."""
        batch_uuid = batch_uuid or f"batch_{uuid4().hex[:12]}"
        logger.info(f"Bat dau thuc thi Batch ETL: {batch_uuid} (Environment={environment})")

        # 1. Create or reset the batch log outside the data transaction so failures remain auditable.
        with self.SessionLocal() as audit_session:
            log_record = audit_session.scalar(
                select(EtlBatchLog).where(EtlBatchLog.batch_uuid == batch_uuid)
            )
            if log_record is None:
                log_record = EtlBatchLog(
                    batch_uuid=batch_uuid,
                    source_name=source_name,
                    dataset_version=dataset_version,
                )
                audit_session.add(log_record)
            log_record.source_name = source_name
            log_record.environment = environment
            log_record.dataset_version = dataset_version
            log_record.started_at = datetime.now(timezone.utc)
            log_record.finished_at = None
            log_record.status = "running"
            log_record.rows_read = 0
            log_record.rows_inserted = 0
            log_record.rows_updated = 0
            log_record.rows_rejected = 0
            log_record.error_summary = None
            audit_session.commit()

        total_inserted = 0
        total_updated = 0
        total_read = 0
        total_rejected = 0

        # 2. Thuc thi ETL trong Transaction chinh
        with self.SessionLocal() as session:
            try:
                if environment not in self.VALID_ENVIRONMENTS:
                    raise IntegrityValidationError(
                        f"Unsupported analytics environment: {environment}."
                    )

                total_read = self._count_source_rows(session)
                self._validate_source_data(session)
                source_total_before = session.scalar(
                    select(func.coalesce(func.sum(Payment.amount_vnd), 0)).where(
                        Payment.payment_status.in_(self.ELIGIBLE_PAYMENT_STATUSES)
                    )
                ) or 0

                # 2.1 Sync Dimensions
                ins, upd = self.sync_dim_students(session)
                total_inserted += ins
                total_updated += upd

                ins, upd = self.sync_dim_courses(session)
                total_inserted += ins
                total_updated += upd

                ins, upd = self.sync_dim_categories(session)
                total_inserted += ins
                total_updated += upd

                ins, upd = self.sync_dim_models(session)
                total_inserted += ins
                total_updated += upd

                # 2.2 Sync Facts
                ins, upd = self.sync_fact_cash_transactions(session, environment=environment)
                total_inserted += ins
                total_updated += upd

                ins, upd = self.sync_fact_enrollments(session, environment=environment)
                total_inserted += ins
                total_updated += upd

                ins, upd = self.sync_fact_learning_daily(session)
                total_inserted += ins
                total_updated += upd

                ins, upd = self.sync_fact_recommendation_events(session)
                total_inserted += ins
                total_updated += upd

                # 2.3 Validate fact references, then reconcile the pre-load source snapshot.
                self._validate_fact_foreign_keys(session)
                recon_res = self.reconcile_financial_data(
                    session,
                    environment=environment,
                    expected_source_total=int(source_total_before),
                )

                if dry_run:
                    logger.info("Che do DRY-RUN: Rollback toan bo thay doi theo yeu cau.")
                    session.rollback()
                    with self.SessionLocal() as audit_session:
                        db_log = audit_session.scalar(
                            select(EtlBatchLog).where(EtlBatchLog.batch_uuid == batch_uuid)
                        )
                        if db_log:
                            db_log.status = "success"
                            db_log.finished_at = datetime.now(timezone.utc)
                            db_log.rows_read = total_read
                            db_log.rows_inserted = total_inserted
                            db_log.rows_updated = total_updated
                            db_log.rows_rejected = total_rejected
                            audit_session.commit()
                else:
                    db_log = session.scalar(
                        select(EtlBatchLog).where(EtlBatchLog.batch_uuid == batch_uuid)
                    )
                    if db_log:
                        db_log.status = "success"
                        db_log.finished_at = datetime.now(timezone.utc)
                        db_log.rows_read = total_read
                        db_log.rows_inserted = total_inserted
                        db_log.rows_updated = total_updated
                        db_log.rows_rejected = total_rejected
                    session.commit()
                    logger.info(f"Batch ETL {batch_uuid} COMMIT thanh cong!")

                return {
                    "batch_uuid": batch_uuid,
                    "status": "success",
                    "dry_run": dry_run,
                    "rows_read": total_read,
                    "rows_inserted": total_inserted,
                    "rows_updated": total_updated,
                    "rows_rejected": total_rejected,
                    "reconciliation": recon_res,
                }

            except Exception as exc:
                # 2.4 ROLLBACK TOAN BO khi co bat ky loi nao xay ra
                session.rollback()
                if isinstance(exc, IntegrityValidationError):
                    total_rejected = 1
                logger.error(
                    f"Loi nghiem trong trong Batch ETL {batch_uuid}: {str(exc)} -> ROLLBACK!",
                    exc_info=True,
                )

                # Cap nhat log status = 'failed'
                with self.SessionLocal() as audit_session:
                    db_log = audit_session.scalar(
                        select(EtlBatchLog).where(EtlBatchLog.batch_uuid == batch_uuid)
                    )
                    if db_log:
                        db_log.status = "failed"
                        db_log.finished_at = datetime.now(timezone.utc)
                        db_log.rows_read = total_read
                        db_log.rows_inserted = 0
                        db_log.rows_updated = 0
                        db_log.rows_rejected = total_rejected
                        db_log.error_summary = str(exc)
                        audit_session.commit()

                raise


# ============================================================================
# CLI ENTRY POINT
# ============================================================================

def main():
    parser = argparse.ArgumentParser(description="SmartEdu Batch ETL Pipeline to Data Warehouse (analytics)")
    parser.add_argument("--env", default="SANDBOX", choices=["REAL", "SANDBOX", "DEMO"], help="Target environment")
    parser.add_argument("--batch-id", default=None, help="Optional custom batch UUID")
    parser.add_argument("--dry-run", action="store_true", help="Run without committing changes")
    parser.add_argument("--db-url", default=None, help="Database connection URL")

    args = parser.parse_args()

    db_url = args.db_url or os.getenv("DATABASE_URL", "postgresql+asyncpg://postgres:postgres@localhost:5432/ai_learning_hub")
    # Postgres engine sync
    sync_db_url = db_url.replace("+asyncpg", "")

    engine = create_engine(sync_db_url)
    etl = AnalyticsETLEngine(engine)

    try:
        result = etl.run_batch(
            batch_uuid=args.batch_id,
            environment=args.env,
            dry_run=args.dry_run,
        )
        print(f"ETL Batch Completed Successfully: {result}")
    except Exception as e:
        print(f"ETL Batch Failed: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
