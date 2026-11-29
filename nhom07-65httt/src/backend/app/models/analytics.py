from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


# PostgreSQL uses BIGINT/BIGSERIAL; SQLite requires INTEGER for autoincrement primary keys.
PK_BIGINT = BigInteger().with_variant(Integer(), "sqlite")


# ============================================================================
# 1. DIMENSIONS
# ============================================================================

class DimDate(Base):
    """Grain: 1 ngày lịch chuẩn hóa (Date dimension dùng chung toàn bộ các Fact)."""

    __tablename__ = "dim_date"
    __table_args__ = (
        CheckConstraint("date_key BETWEEN 20000101 AND 20991231", name="ck_dim_date_key_range"),
        Index("idx_dim_date_year_month", "year_number", "month_number"),
        {"schema": "analytics"},
    )

    date_key: Mapped[int] = mapped_column(Integer, primary_key=True)  # YYYYMMDD
    calendar_date: Mapped[date] = mapped_column(Date, unique=True, nullable=False, index=True)
    day_of_month: Mapped[int] = mapped_column(Integer, nullable=False)
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)
    day_name: Mapped[str] = mapped_column(String(16), nullable=False)
    day_of_year: Mapped[int] = mapped_column(Integer, nullable=False)
    week_of_year: Mapped[int] = mapped_column(Integer, nullable=False)
    month_number: Mapped[int] = mapped_column(Integer, nullable=False)
    month_name: Mapped[str] = mapped_column(String(16), nullable=False)
    quarter_number: Mapped[int] = mapped_column(Integer, nullable=False)
    year_number: Mapped[int] = mapped_column(Integer, nullable=False)
    is_weekend: Mapped[bool] = mapped_column(Boolean, nullable=False)
    is_month_end: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class DimStudent(Base):
    """Grain: 1 học viên duy nhất - Ẩn danh PII hoàn toàn (Không lưu name, email, credentials)."""

    __tablename__ = "dim_student"
    __table_args__ = (
        Index("idx_dim_student_cohort", "privacy_cohort"),
        {"schema": "analytics"},
    )

    student_key: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    student_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    privacy_cohort: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    registration_date_key: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("analytics.dim_date.date_key"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class DimCourse(Base):
    """Grain: 1 khóa học (hỗ trợ SCD Type 2 theo phiên bản snapshot)."""

    __tablename__ = "dim_course"
    __table_args__ = (
        CheckConstraint("offer_type IN ('INTERNAL', 'EXTERNAL_REFERENCE')", name="ck_dim_course_offer_type"),
        CheckConstraint(
            "approval_status IN ('draft', 'pending_review', 'approved', 'rejected')",
            name="ck_dim_course_approval",
        ),
        CheckConstraint(
            "environment IN ('REAL', 'SANDBOX', 'DEMO')",
            name="ck_dim_course_environment",
        ),
        CheckConstraint(
            "level IS NULL OR level IN ('BEGINNER', 'INTERMEDIATE', 'ADVANCED', 'ALL_LEVELS')",
            name="ck_dim_course_level",
        ),
        UniqueConstraint("course_natural_key", "effective_from", name="uq_dim_course_version"),
        Index("idx_dim_course_natural_current", "course_natural_key", "is_current"),
        Index("idx_dim_course_source_approval", "source_name", "approval_status"),
        {"schema": "analytics"},
    )

    course_key: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    course_natural_key: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    offer_type: Mapped[str] = mapped_column(String(32), default="INTERNAL", nullable=False)
    approval_status: Mapped[str] = mapped_column(String(32), default="approved", nullable=False)
    source_name: Mapped[str] = mapped_column(String(64), default="SmartEdu", nullable=False)
    environment: Mapped[str] = mapped_column(String(16), default="DEMO", nullable=False)
    description_present: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    provider: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    level: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    language: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    price_amount_minor: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    duration_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    required_hours_per_week: Mapped[Optional[float]] = mapped_column(Numeric(5, 2), nullable=True)
    effective_from: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    effective_to: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class DimCategory(Base):
    """Grain: 1 danh mục khóa học trong cây taxonomy."""

    __tablename__ = "dim_category"
    __table_args__ = (
        Index("idx_dim_category_parent", "parent_category_key"),
        {"schema": "analytics"},
    )

    category_key: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    category_natural_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    category_name: Mapped[str] = mapped_column(String(128), nullable=False)
    category_slug: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    parent_category_key: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("analytics.dim_category.category_key"), nullable=True
    )
    category_level: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

class DimSkill(Base):
    """Grain: 1 skill chuẩn hóa dùng cho độ phủ kỹ năng của khóa học."""

    __tablename__ = "dim_skill"
    __table_args__ = (
        {"schema": "analytics"},
    )

    skill_key: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    skill_natural_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    skill_name: Mapped[str] = mapped_column(String(128), nullable=False)


class BridgeCourseSkill(Base):
    """Grain: 1 cặp khóa học-kỹ năng; inferred skills require explicit review."""

    __tablename__ = "bridge_course_skill"
    __table_args__ = (
        CheckConstraint(
            "source_kind IN ('DIRECT', 'INFERRED', 'REVIEWED')",
            name="ck_bridge_course_skill_source",
        ),
        {"schema": "analytics"},
    )

    course_key: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("analytics.dim_course.course_key", ondelete="CASCADE"), primary_key=True
    )
    skill_key: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("analytics.dim_skill.skill_key", ondelete="CASCADE"), primary_key=True
    )
    source_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

class DimModel(Base):
    """Grain: 1 phiên bản mô hình AI gợi ý."""

    __tablename__ = "dim_model"
    __table_args__ = (
        UniqueConstraint("model_name", "model_version", name="uq_dim_model_name_version"),
        {"schema": "analytics"},
    )

    model_key: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    model_name: Mapped[str] = mapped_column(String(32), nullable=False)
    model_version: Mapped[str] = mapped_column(String(128), nullable=False)
    embedding_model_version: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    score_scale: Mapped[str] = mapped_column(String(32), default="0-100", nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class DimDatasetVersion(Base):
    """Grain: 1 phiên bản bộ dữ liệu phát hành (Release)."""

    __tablename__ = "dim_dataset_version"
    __table_args__ = (
        CheckConstraint("status IN ('draft', 'published', 'retired')", name="ck_dim_dataset_version_status"),
        {"schema": "analytics"},
    )

    dataset_version_key: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    version: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    schema_version: Mapped[str] = mapped_column(String(32), default="1.0", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="published", nullable=False)
    record_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class BridgeCourseCategory(Base):
    """Grain: 1 cặp Khóa học - Danh mục (Bridge table chống nhân đôi dòng Fact)."""

    __tablename__ = "bridge_course_category"
    __table_args__ = (
        Index("idx_bridge_course_cat_category", "category_key"),
        {"schema": "analytics"},
    )

    course_key: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("analytics.dim_course.course_key", ondelete="CASCADE"), primary_key=True
    )
    category_key: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("analytics.dim_category.category_key", ondelete="CASCADE"), primary_key=True
    )
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


# ============================================================================
# 2. FACT TABLES
# ============================================================================

class FactCashTransaction(Base):
    """Grain: ĐÚNG 1 KHOẢN THU HOẶC HOÀN TIỀN GẮN VỚI 1 DÒNG ĐƠN HÀNG / GIAO DỊCH."""

    __tablename__ = "fact_cash_transaction"
    __table_args__ = (
        CheckConstraint("transaction_type IN ('PAYMENT', 'REFUND')", name="ck_fact_cash_type"),
        CheckConstraint(
            "(transaction_type = 'PAYMENT' AND signed_amount_minor > 0) OR "
            "(transaction_type = 'REFUND' AND signed_amount_minor < 0)",
            name="ck_fact_cash_amount_sign",
        ),
        CheckConstraint("environment IN ('REAL', 'SANDBOX', 'DEMO')", name="ck_fact_cash_env"),
        Index("idx_fact_cash_date", "date_key"),
        Index("idx_fact_cash_course", "course_key"),
        Index("idx_fact_cash_student", "student_key"),
        Index("idx_fact_cash_env", "environment"),
        {"schema": "analytics"},
    )

    cash_transaction_key: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    date_key: Mapped[int] = mapped_column(Integer, ForeignKey("analytics.dim_date.date_key"), nullable=False)
    student_key: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("analytics.dim_student.student_key"), nullable=False
    )
    course_key: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("analytics.dim_course.course_key"), nullable=False
    )
    source_transaction_line_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    transaction_type: Mapped[str] = mapped_column(String(32), nullable=False)
    signed_amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), default="VND", nullable=False)
    environment: Mapped[str] = mapped_column(String(16), default="SANDBOX", nullable=False)
    payment_method: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class FactEnrollment(Base):
    """Grain: ĐÚNG 1 LƯỢT GHI DANH VÀO 1 KHÓA HỌC.

    TUYỆT ĐỐI KHÔNG CHỨA MEASURE DOANH THU ĐỂ TRÁNH NHÂN ĐÔI DOANH THU.
    """

    __tablename__ = "fact_enrollment"
    __table_args__ = (
        CheckConstraint("enrolled_count = 1", name="ck_fact_enrollment_count"),
        CheckConstraint("progress_pct >= 0 AND progress_pct <= 100", name="ck_fact_enrollment_progress"),
        CheckConstraint(
            "enrollment_status IN ('active', 'completed', 'cancelled')",
            name="ck_fact_enrollment_status",
        ),
        CheckConstraint("environment IN ('REAL', 'SANDBOX', 'DEMO')", name="ck_fact_enrollment_env"),
        Index("idx_fact_enrollment_date", "date_key"),
        Index("idx_fact_enrollment_course", "course_key"),
        Index("idx_fact_enrollment_student", "student_key"),
        Index("idx_fact_enrollment_status", "enrollment_status"),
        {"schema": "analytics"},
    )

    enrollment_fact_key: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    date_key: Mapped[int] = mapped_column(Integer, ForeignKey("analytics.dim_date.date_key"), nullable=False)
    student_key: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("analytics.dim_student.student_key"), nullable=False
    )
    course_key: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("analytics.dim_course.course_key"), nullable=False
    )
    completed_date_key: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("analytics.dim_date.date_key"), nullable=True
    )
    source_enrollment_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    enrollment_status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    progress_pct: Mapped[float] = mapped_column(Numeric(5, 2), default=0.0, nullable=False)
    enrolled_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    environment: Mapped[str] = mapped_column(String(16), default="SANDBOX", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class FactLearningDaily(Base):
    """Grain: ĐÚNG 1 HỌC VIÊN x 1 GHI DANH/KHÓA HỌC x 1 NGÀY HOẠT ĐỘNG.

    KHÔNG CHỨA DOANH THU.
    """

    __tablename__ = "fact_learning_daily"
    __table_args__ = (
        CheckConstraint("learning_minutes >= 0", name="ck_fact_learning_minutes"),
        CheckConstraint("lessons_completed >= 0", name="ck_fact_learning_lessons"),
        CheckConstraint("materials_completed >= 0", name="ck_fact_learning_materials"),
        CheckConstraint(
            "quiz_attempt_count >= 0 AND quiz_score_count >= 0",
            name="ck_fact_learning_quiz_counts",
        ),
        CheckConstraint("quiz_score_sum >= 0", name="ck_fact_learning_quiz_scores"),
        UniqueConstraint("source_enrollment_key", "date_key", name="uq_fact_learning_grain"),
        Index("idx_fact_learning_date", "date_key"),
        Index("idx_fact_learning_course", "course_key"),
        Index("idx_fact_learning_student", "student_key"),
        {"schema": "analytics"},
    )

    learning_daily_key: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    date_key: Mapped[int] = mapped_column(Integer, ForeignKey("analytics.dim_date.date_key"), nullable=False)
    student_key: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("analytics.dim_student.student_key"), nullable=False
    )
    course_key: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("analytics.dim_course.course_key"), nullable=False
    )
    source_enrollment_key: Mapped[str] = mapped_column(String(128), nullable=False)
    learning_minutes: Mapped[float] = mapped_column(Numeric(8, 2), default=0.0, nullable=False)
    lessons_completed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    materials_completed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    quiz_attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    quiz_score_sum: Mapped[float] = mapped_column(Numeric(10, 2), default=0.0, nullable=False)
    quiz_score_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class FactRecommendationEvent(Base):
    """Grain: ĐÚNG 1 LƯỢT GỢI Ý - KHÓA HỌC HIỂN THỊ TRONG 1 REQUEST / RUN."""

    __tablename__ = "fact_recommendation_event"
    __table_args__ = (
        CheckConstraint("rank_position >= 1", name="ck_fact_rec_rank"),
        CheckConstraint("impression_count IN (0, 1)", name="ck_fact_rec_impression"),
        CheckConstraint("click_count IN (0, 1)", name="ck_fact_rec_click"),
        CheckConstraint("enrollment_count IN (0, 1)", name="ck_fact_rec_enrollment"),
        CheckConstraint(
            "(score_component_s IS NULL OR (score_component_s >= 0 AND score_component_s <= 1)) AND "
            "(score_component_g IS NULL OR (score_component_g >= 0 AND score_component_g <= 1)) AND "
            "(score_component_l IS NULL OR (score_component_l >= 0 AND score_component_l <= 1))",
            name="ck_fact_rec_components",
        ),
        Index("idx_fact_rec_date", "date_key"),
        Index("idx_fact_rec_course", "course_key"),
        Index("idx_fact_rec_model", "model_key"),
        Index("idx_fact_rec_student", "student_key"),
        Index("idx_fact_rec_request", "request_id"),

        CheckConstraint("environment IN ('REAL', 'SANDBOX', 'DEMO')", name="ck_fact_rec_env"),
        {"schema": "analytics"},
    )

    recommendation_event_key: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    date_key: Mapped[int] = mapped_column(Integer, ForeignKey("analytics.dim_date.date_key"), nullable=False)
    student_key: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("analytics.dim_student.student_key"), nullable=False
    )
    course_key: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("analytics.dim_course.course_key"), nullable=False
    )
    model_key: Mapped[int] = mapped_column(BigInteger, ForeignKey("analytics.dim_model.model_key"), nullable=False)
    dataset_version_key: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("analytics.dim_dataset_version.dataset_version_key"), nullable=True
    )
    source_recommendation_item_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    request_id: Mapped[str] = mapped_column(String(64), nullable=False)
    rank_position: Mapped[int] = mapped_column(Integer, nullable=False)
    score: Mapped[float] = mapped_column(Numeric(8, 4), nullable=False)
    score_scale: Mapped[str] = mapped_column(String(32), default="0-100", nullable=False)
    score_component_s: Mapped[Optional[float]] = mapped_column(Numeric(6, 4), nullable=True)
    score_component_g: Mapped[Optional[float]] = mapped_column(Numeric(6, 4), nullable=True)
    score_component_l: Mapped[Optional[float]] = mapped_column(Numeric(6, 4), nullable=True)
    impression_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    click_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    enrollment_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    environment: Mapped[str] = mapped_column(String(16), default="DEMO", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class FactCourseViewEvent(Base):
    """Grain: 1 course view event; student_key links only to anonymized DimStudent."""

    __tablename__ = "fact_course_view_event"
    __table_args__ = (
        CheckConstraint("environment IN ('REAL', 'SANDBOX', 'DEMO')", name="ck_fact_course_view_env"),
        Index("idx_fact_course_view_date_course", "date_key", "course_key"),
        Index("idx_fact_course_view_student_course", "student_key", "course_key"),
        {"schema": "analytics"},
    )

    course_view_event_key: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    date_key: Mapped[int] = mapped_column(Integer, ForeignKey("analytics.dim_date.date_key"), nullable=False)
    course_key: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("analytics.dim_course.course_key"), nullable=False
    )
    student_key: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("analytics.dim_student.student_key"), nullable=True
    )
    source_view_event_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    environment: Mapped[str] = mapped_column(String(16), default="DEMO", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class FactModelEvaluation(Base):
    """Grain: 1 model evaluation run and its optional course/category slice."""

    __tablename__ = "fact_model_evaluation"
    __table_args__ = (
        CheckConstraint("environment IN ('REAL', 'SANDBOX', 'DEMO')", name="ck_fact_model_evaluation_env"),
        CheckConstraint(
            "ndcg_at_5 IS NULL OR (ndcg_at_5 >= 0 AND ndcg_at_5 <= 1)",
            name="ck_fact_model_evaluation_ndcg",
        ),
        CheckConstraint(
            "(evaluated_profile_count = 0 AND ndcg_at_5 IS NULL) OR "
            "(evaluated_profile_count > 0 AND ndcg_at_5 IS NOT NULL)",
            name="ck_fact_model_evaluation_sample",
        ),
        Index("idx_fact_model_evaluation_date_model", "date_key", "model_key"),
        {"schema": "analytics"},
    )

    model_evaluation_key: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    source_evaluation_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    date_key: Mapped[int] = mapped_column(Integer, ForeignKey("analytics.dim_date.date_key"), nullable=False)
    model_key: Mapped[int] = mapped_column(BigInteger, ForeignKey("analytics.dim_model.model_key"), nullable=False)
    dataset_version_key: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("analytics.dim_dataset_version.dataset_version_key"), nullable=True
    )
    course_key: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("analytics.dim_course.course_key"), nullable=True
    )
    category_key: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("analytics.dim_category.category_key"), nullable=True
    )
    source_name: Mapped[str] = mapped_column(String(64), nullable=False)
    environment: Mapped[str] = mapped_column(String(16), default="DEMO", nullable=False)
    ndcg_at_5: Mapped[Optional[float]] = mapped_column(Numeric(8, 6), nullable=True)
    evaluated_profile_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


# ============================================================================
# 3. ETL CONTROL LOG
# ============================================================================

class EtlBatchLog(Base):
    """Grain: 1 lần thực thi tiến trình Batch ETL."""

    __tablename__ = "etl_batch_logs"
    __table_args__ = (
        CheckConstraint("status IN ('running', 'success', 'failed')", name="ck_etl_batch_status"),
        CheckConstraint("environment IN ('REAL', 'SANDBOX', 'DEMO')", name="ck_etl_batch_env"),
        {"schema": "analytics"},
    )

    batch_id: Mapped[int] = mapped_column(PK_BIGINT, primary_key=True, autoincrement=True)
    batch_uuid: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    source_name: Mapped[str] = mapped_column(String(64), nullable=False)
    environment: Mapped[str] = mapped_column(String(16), default="SANDBOX", nullable=False)
    dataset_version: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    dataset_version: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    environment: Mapped[str] = mapped_column(String(16), default="SANDBOX", nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="running", nullable=False)
    rows_read: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rows_inserted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rows_updated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rows_rejected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
