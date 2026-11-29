from datetime import date, datetime, timezone
import pytest
from sqlalchemy import (
    CheckConstraint,
    create_engine,
    event,
    inspect,
    select,
    func,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import Base
from app.models.analytics import (
    BridgeCourseCategory,
    BridgeCourseSkill,
    DimCategory,
    DimCourse,
    DimDate,
    DimDatasetVersion,
    DimModel,
    DimSkill,
    DimStudent,
    EtlBatchLog,
    FactCashTransaction,
    FactCourseViewEvent,
    FactEnrollment,
    FactLearningDaily,
    FactModelEvaluation,
    FactRecommendationEvent,
)


@pytest.fixture
def analytics_db_session():
    """Create an in-memory SQLite database with attached analytics schema."""
    engine = create_engine("sqlite:///:memory:")

    @event.listens_for(engine, "connect")
    def attach_analytics_schema(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("ATTACH DATABASE '' AS analytics")
        cursor.close()

    Base.metadata.create_all(
        engine,
        tables=[
            DimDate.__table__,
            DimStudent.__table__,
            DimCourse.__table__,
            DimCategory.__table__,
            DimModel.__table__,
            DimDatasetVersion.__table__,
            BridgeCourseCategory.__table__,
            FactCashTransaction.__table__,
            FactEnrollment.__table__,
            FactLearningDaily.__table__,
            FactRecommendationEvent.__table__,
            DimSkill.__table__,
            BridgeCourseSkill.__table__,
            FactCourseViewEvent.__table__,
            FactModelEvaluation.__table__,
            EtlBatchLog.__table__,
        ],
    )

    with Session(engine) as session:
        yield session

    engine.dispose()


# ============================================================================
# 1. KIỂM THỬ TỒN TẠI VÀ KHỞI TẠO BẢNG
# ============================================================================

def test_analytics_tables_created_successfully(analytics_db_session):
    engine = analytics_db_session.bind
    inspector = inspect(engine)
    tables = inspector.get_table_names(schema="analytics")

    expected_tables = {
        "dim_date",
        "dim_student",
        "dim_course",
        "dim_category",
        "dim_model",
        "dim_dataset_version",
        "bridge_course_category",
        "fact_cash_transaction",
        "fact_enrollment",
        "fact_learning_daily",
        "fact_recommendation_event",
        "dim_skill",
        "bridge_course_skill",
        "fact_course_view_event",
        "fact_model_evaluation",
        "etl_batch_logs",
    }
    assert expected_tables.issubset(set(tables))


# ============================================================================
# 2. KIỂM THỬ BẢO MẬT & ẨN DANH PII TRÊN DIM_STUDENT
# ============================================================================

def test_dim_student_contains_no_pii_fields():
    column_names = {col.name for col in DimStudent.__table__.columns}

    # Bắt buộc KHÔNG được chứa các thông tin định danh trực tiếp PII
    forbidden_pii = {"email", "full_name", "first_name", "last_name", "phone", "password_hash", "avatar_url"}
    assert not forbidden_pii.intersection(column_names), f"DimStudent chứa PII: {forbidden_pii.intersection(column_names)}"

    # Bắt buộc phải có trường băm student_hash và cohort
    assert "student_hash" in column_names
    assert "privacy_cohort" in column_names
    assert DimStudent.__table__.columns["student_hash"].unique is True


def test_dim_course_environment_is_limited_to_supported_sources():
    constraints = {
        constraint.name: str(constraint.sqltext)
        for constraint in DimCourse.__table__.constraints
        if isinstance(constraint, CheckConstraint)
    }
    assert constraints["ck_dim_course_environment"] == (
        "environment IN ('REAL', 'SANDBOX', 'DEMO')"
    )


def test_dim_course_rejects_unknown_environment(analytics_db_session):
    analytics_db_session.add(
        DimCourse(
            course_natural_key="course-invalid-environment",
            title="Invalid environment course",
            environment="TEST",
        )
    )
    with pytest.raises(IntegrityError):
        analytics_db_session.flush()


# ============================================================================
# 3. KIỂM THỬ GRAIN VÀ KHÔNG CHỨA DOANH THU TRÊN FACT HỌC TẬP & GHI DANH
# ============================================================================

def test_fact_enrollment_and_learning_have_no_monetary_measures():
    enrollment_cols = {col.name for col in FactEnrollment.__table__.columns}
    learning_cols = {col.name for col in FactLearningDaily.__table__.columns}

    # Tuyệt đối không được chứa measure tiền bạc gây nhân đôi doanh thu
    monetary_keywords = {"price", "amount", "revenue", "paid_amount", "signed_amount_minor"}

    assert not monetary_keywords.intersection(enrollment_cols), "FactEnrollment không được chứa cột doanh thu/tiền!"
    assert not monetary_keywords.intersection(learning_cols), "FactLearningDaily không được chứa cột doanh thu/tiền!"


def test_fact_learning_daily_grain_uniqueness():
    """Grain: (source_enrollment_key, date_key) phải là duy nhất."""
    constraints = FactLearningDaily.__table__.constraints
    unique_constraints = [c for c in constraints if hasattr(c, "columns") and len(c.columns) == 2]

    grain_found = any(
        {"source_enrollment_key", "date_key"} == {col.name for col in c.columns}
        for c in unique_constraints
    )
    assert grain_found, "FactLearningDaily phải có UniqueConstraint trên grain (source_enrollment_key, date_key)"


# ============================================================================
# 4. KIỂM THỬ CHỐNG NHÂN ĐÔI DOANH THU (ANTI-CHASM TRAP / FAN-OUT PREVENTION)
# ============================================================================

def test_anti_duplication_financial_and_learning_facts(analytics_db_session):
    """
    Kịch bản thực tế:
    - 1 Học viên mua khóa học trị giá 1,000,000 VND (1 bản ghi trong FactCashTransaction).
    - Học viên này học trong 5 ngày khác nhau (5 bản ghi trong FactLearningDaily).
    
    Xác minh:
    1. Nếu JOIN trực tiếp 2 Fact table: Doanh thu bị nhân 5 lần lên thành 5,000,000 VND (SAI!).
    2. Nếu tổng hợp riêng qua conformed dimension (DimCourse) bằng CTE: Doanh thu bảo toàn đúng 1,000,000 VND (ĐÚNG!).
    """
    session = analytics_db_session

    # Seed DimDate
    for day in range(1, 6):
        session.add(
            DimDate(
                date_key=20261100 + day,
                calendar_date=date(2026, 11, day),
                day_of_month=day,
                day_of_week=day,
                day_name="Weekday",
                day_of_year=300 + day,
                week_of_year=45,
                month_number=11,
                month_name="November",
                quarter_number=4,
                year_number=2026,
                is_weekend=False,
                is_month_end=False,
            )
        )

    # Seed DimStudent
    student = DimStudent(
        student_key=1,
        student_hash="a1b2c3d4e5f60000000000000000000000000000000000000000000000000001",
        privacy_cohort="k65_httt",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    session.add(student)

    # Seed DimCourse
    course = DimCourse(
        course_key=1,
        course_natural_key="course-uuid-001",
        title="Phân tích Dữ liệu Nâng cao",
        offer_type="INTERNAL",
        approval_status="approved",
        source_name="SmartEdu",
        price_amount_minor=1000000,
        effective_from=datetime.now(timezone.utc),
        is_current=True,
    )
    session.add(course)
    session.commit()

    # Fact 1: 1 Giao dịch thu tiền 1,000,000 VND
    txn = FactCashTransaction(
        date_key=20261101,
        student_key=1,
        course_key=1,
        source_transaction_line_key="order-item-001",
        transaction_type="PAYMENT",
        signed_amount_minor=1000000,
        currency_code="VND",
        environment="SANDBOX",
        created_at=datetime.now(timezone.utc),
    )
    session.add(txn)

    # Fact 2: 5 ngày học tập phát sinh (30, 45, 60, 50, 40 phút -> tổng 225 phút)
    daily_minutes = [30.0, 45.0, 60.0, 50.0, 40.0]
    for idx, minutes in enumerate(daily_minutes, start=1):
        session.add(
            FactLearningDaily(
                date_key=20261100 + idx,
                student_key=1,
                course_key=1,
                source_enrollment_key="enroll-001",
                learning_minutes=minutes,
                lessons_completed=1,
                materials_completed=2,
                quiz_attempt_count=1,
                quiz_score_sum=85.0,
                quiz_score_count=1,
                created_at=datetime.now(timezone.utc),
            )
        )
    session.commit()

    # ------------------------------------------------------------------------
    # CẢNH BÁO: TRUY VẤN SAI (Direct Join gây Fan-out / Nhân đôi doanh thu)
    # ------------------------------------------------------------------------
    faulty_query = (
        select(
            func.sum(FactCashTransaction.signed_amount_minor).label("faulty_revenue"),
            func.sum(FactLearningDaily.learning_minutes).label("faulty_minutes"),
        )
        .select_from(FactCashTransaction)
        .join(
            FactLearningDaily,
            (FactCashTransaction.course_key == FactLearningDaily.course_key)
            & (FactCashTransaction.student_key == FactLearningDaily.student_key),
        )
    )
    faulty_res = session.execute(faulty_query).one()
    faulty_revenue, faulty_minutes = faulty_res

    # Chứng minh trực quan: Direct join làm doanh thu bị nhân 5 lần (5,000,000 thay vì 1,000,000)!
    assert faulty_revenue == 5000000, f"Kỳ vọng bị nhân đôi sai 5 lần, thực tế: {faulty_revenue}"
    assert faulty_minutes == 225.0

    # ------------------------------------------------------------------------
    # CÁCH LÀM ĐÚNG: Conformed Dimensions & CTEs Độc Lập
    # ------------------------------------------------------------------------
    fin_cte = (
        select(
            FactCashTransaction.course_key,
            func.sum(FactCashTransaction.signed_amount_minor).label("net_revenue"),
        )
        .group_by(FactCashTransaction.course_key)
        .cte("fin_cte")
    )

    learning_cte = (
        select(
            FactLearningDaily.course_key,
            func.sum(FactLearningDaily.learning_minutes).label("total_minutes"),
        )
        .group_by(FactLearningDaily.course_key)
        .cte("learning_cte")
    )

    correct_query = (
        select(
            DimCourse.title,
            func.coalesce(fin_cte.c.net_revenue, 0).label("exact_revenue"),
            func.coalesce(learning_cte.c.total_minutes, 0.0).label("exact_minutes"),
        )
        .select_from(DimCourse)
        .outerjoin(fin_cte, fin_cte.c.course_key == DimCourse.course_key)
        .outerjoin(learning_cte, learning_cte.c.course_key == DimCourse.course_key)
        .where(DimCourse.course_key == 1)
    )
    correct_res = session.execute(correct_query).one()
    title, exact_revenue, exact_minutes = correct_res

    # Xác nhận doanh thu hoàn toàn chính xác 1,000,000 VND và tổng số phút học là 225 phút!
    assert exact_revenue == 1000000, f"Doanh thu chuẩn phải là 1,000,000 VND, thực tế: {exact_revenue}"
    assert exact_minutes == 225.0, f"Số phút học chuẩn phải là 225 phút, thực tế: {exact_minutes}"
    assert title == "Phân tích Dữ liệu Nâng cao"


def test_fact_cash_transaction_payment_and_refund(analytics_db_session):
    """Kiểm tra grain FactCashTransaction: khoản thu dương, khoản hoàn âm."""
    session = analytics_db_session

    date_record = DimDate(
        date_key=20261110,
        calendar_date=date(2026, 11, 10),
        day_of_month=10,
        day_of_week=2,
        day_name="Tuesday",
        day_of_year=314,
        week_of_year=46,
        month_number=11,
        month_name="November",
        quarter_number=4,
        year_number=2026,
        is_weekend=False,
        is_month_end=False,
    )
    student = DimStudent(
        student_key=10,
        student_hash="student-hash-10",
        privacy_cohort="cohort-a",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    course = DimCourse(
        course_key=10,
        course_natural_key="course-10",
        title="SQL Analytics",
        offer_type="INTERNAL",
        approval_status="approved",
        source_name="SmartEdu",
        effective_from=datetime.now(timezone.utc),
        is_current=True,
    )
    session.add_all([date_record, student, course])
    session.commit()

    # Thu tiền 500,000 VND
    payment = FactCashTransaction(
        date_key=20261110,
        student_key=10,
        course_key=10,
        source_transaction_line_key="order-line-10",
        transaction_type="PAYMENT",
        signed_amount_minor=500000,
        currency_code="VND",
        environment="SANDBOX",
        created_at=datetime.now(timezone.utc),
    )
    # Hoàn tiền -100,000 VND
    refund = FactCashTransaction(
        date_key=20261110,
        student_key=10,
        course_key=10,
        source_transaction_line_key="refund-line-10",
        transaction_type="REFUND",
        signed_amount_minor=-100000,
        currency_code="VND",
        environment="SANDBOX",
        created_at=datetime.now(timezone.utc),
    )
    session.add_all([payment, refund])
    session.commit()

    # Doanh thu ròng = 500,000 - 100,000 = 400,000 VND
    net_rev = session.scalar(
        select(func.sum(FactCashTransaction.signed_amount_minor)).where(
            FactCashTransaction.course_key == 10
        )
    )
    assert net_rev == 400000


def test_fact_recommendation_event_metrics(analytics_db_session):
    """Kiểm tra grain FactRecommendationEvent: 1 item gợi ý / request."""
    session = analytics_db_session

    date_record = DimDate(
        date_key=20261115,
        calendar_date=date(2026, 11, 15),
        day_of_month=15,
        day_of_week=7,
        day_name="Sunday",
        day_of_year=319,
        week_of_year=46,
        month_number=11,
        month_name="November",
        quarter_number=4,
        year_number=2026,
        is_weekend=True,
        is_month_end=False,
    )
    student = DimStudent(
        student_key=20,
        student_hash="student-hash-20",
        privacy_cohort="cohort-b",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    course = DimCourse(
        course_key=20,
        course_natural_key="course-20",
        title="Machine Learning Foundations",
        offer_type="INTERNAL",
        approval_status="approved",
        source_name="SmartEdu",
        effective_from=datetime.now(timezone.utc),
        is_current=True,
    )
    model = DimModel(
        model_key=1,
        model_name="M2",
        model_version="m2-hybrid-v1.0",
        score_scale="0-100",
        description="Hybrid ranker",
        created_at=datetime.now(timezone.utc),
    )
    version = DimDatasetVersion(
        dataset_version_key=1,
        version="dataset-v2026-11",
        schema_version="1.0",
        status="published",
        record_count=100,
        created_at=datetime.now(timezone.utc),
    )
    session.add_all([date_record, student, course, model, version])
    session.commit()

    rec_event = FactRecommendationEvent(
        date_key=20261115,
        student_key=20,
        course_key=20,
        model_key=1,
        dataset_version_key=1,
        source_recommendation_item_key="rec-item-001",
        request_id="req-uuid-001",
        rank_position=1,
        score=88.5,
        score_scale="0-100",
        score_component_s=0.92,
        score_component_g=0.85,
        score_component_l=0.80,
        impression_count=1,
        click_count=1,
        enrollment_count=1,
        created_at=datetime.now(timezone.utc),
    )
    session.add(rec_event)
    session.commit()

    saved = session.scalar(
        select(FactRecommendationEvent).where(
            FactRecommendationEvent.source_recommendation_item_key == "rec-item-001"
        )
    )
    assert saved is not None
    assert saved.rank_position == 1
    assert saved.score == 88.5
    assert saved.impression_count == 1
    assert saved.click_count == 1
    assert saved.enrollment_count == 1

def test_bi_sources_are_keyed_and_keep_only_anonymized_view_identity(analytics_db_session):
    view_columns = {column.name for column in FactCourseViewEvent.__table__.columns}
    evaluation_columns = {column.name for column in FactModelEvaluation.__table__.columns}

    assert "student_key" in view_columns
    assert "source_view_event_key" in view_columns
    assert not {"user_id", "email", "full_name"}.intersection(view_columns)
    assert {"source_evaluation_key", "ndcg_at_5", "evaluated_profile_count"}.issubset(
        evaluation_columns
    )
    assert "environment" in DimCourse.__table__.columns
    assert "description_present" in DimCourse.__table__.columns
    assert "environment" in FactRecommendationEvent.__table__.columns
    assert "environment" in EtlBatchLog.__table__.columns


def test_model_evaluation_requires_a_score_for_nonempty_cohorts(analytics_db_session):
    session = analytics_db_session
    invalid = FactModelEvaluation(
        source_evaluation_key="evaluation-invalid",
        date_key=20261115,
        model_key=1,
        source_name="heldout-v1",
        ndcg_at_5=0.5,
        evaluated_profile_count=0,
    )
    session.add(invalid)

    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()

