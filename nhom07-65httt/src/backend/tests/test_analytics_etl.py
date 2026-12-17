"""Automated Test Suite for Module 10: Batch ETL Idempotent & Kiem tra nap.

Kiem tra:
1. Thuc thi Batch ETL day du tu OLTP sang Data Warehouse (analytics).
2. Tinh luy nghiem (Idempotency): Chay nhieu lan khong lam tang so dong, khong nhan doi doanh thu.
3. Doi chieu tai chinh (Financial Reconciliation): Khop 100% tong tien nguon - dich.
4. Co che Rollback: Khi co loi, transaction tu rollback va ghi status = 'failed' vao etl_batch_logs.
5. An danh PII: Hoc vien duoc bam HMAC-SHA256, khong lo danh tinh.
"""

from datetime import datetime, timezone
import pytest

from sqlalchemy import (
    create_engine,
    event,
    func,
    select,
)
from sqlalchemy.orm import Session
from uuid import uuid4

from analytics.etl_pipeline import (
    AnalyticsETLEngine,
    FinancialReconciliationError,
    IntegrityValidationError,
)
from app.core.database import Base
from app.models.analytics import (
    BridgeCourseCategory,
    DimCategory,
    DimCourse,
    DimDate,
    DimDatasetVersion,
    DimModel,
    DimStudent,
    EtlBatchLog,
    FactCashTransaction,
    FactEnrollment,
    FactLearningDaily,
    FactRecommendationEvent,
)
from app.models.category import Category
from app.models.course import Course
from app.models.course_content import QuizAttempt
from app.models.enrollment import Enrollment
from app.models.lesson_progress import LessonProgress
from app.models.material_progress import MaterialProgress
from app.models.payment import Payment
from app.models.recommendation import RecommendationItem, RecommendationRun
from app.models.user import User


@pytest.fixture
def etl_test_env():
    """Khoi tao database in-memory voi ca schema OLTP (public) va DW (analytics)."""
    engine = create_engine("sqlite:///:memory:")

    @event.listens_for(engine, "connect")
    def attach_analytics_schema(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("ATTACH DATABASE '' AS analytics")
        cursor.close()

    # Khoi tao toan bo bang OLTP va DW
    Base.metadata.create_all(
        engine,
        tables=[
            # DW Tables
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
            EtlBatchLog.__table__,
            # OLTP Tables
            User.__table__,
            Course.__table__,
            Category.__table__,
            Enrollment.__table__,
            Payment.__table__,
            LessonProgress.__table__,
            MaterialProgress.__table__,
            QuizAttempt.__table__,
            RecommendationRun.__table__,
            RecommendationItem.__table__,
        ],
    )

    etl_engine = AnalyticsETLEngine(
        engine, privacy_salt="test_secret_salt_for_analytics_etl_2026"
    )

    # Seed du lieu mau vao OLTP
    with Session(engine) as session:
        # 1. Categories
        cat1 = Category(id=uuid4(), name="Data Science", slug="data-science")
        cat2 = Category(id=uuid4(), name="Web Development", slug="web-dev")
        session.add_all([cat1, cat2])

        # 2. Users (1 student, 1 lecturer)
        user_student = User(
            id=uuid4(),
            email="student1@smartedu.edu.vn",
            password_hash="hashed_pwd",
            full_name="Nguyen Van A",
            role="student",
            created_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
        )
        user_lecturer = User(
            id=uuid4(),
            email="lecturer@smartedu.edu.vn",
            password_hash="hashed_pwd",
            full_name="Tran Thi B",
            role="lecturer",
            created_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
        )
        session.add_all([user_student, user_lecturer])
        session.flush()

        # 3. Courses
        course_python = Course(
            id=uuid4(),
            lecturer_id=user_lecturer.id,
            title="Lap trinh Python Nang cao",
            description="Python cho phan tich du lieu",
            price_vnd=500000,
            status="published",
            category_id=cat1.id,
            created_at=datetime(2026, 11, 2, tzinfo=timezone.utc),
        )
        course_fastapi = Course(
            id=uuid4(),
            lecturer_id=user_lecturer.id,
            title="Xay dung API voi FastAPI",
            description="REST API chuyen sau",
            price_vnd=1000000,
            status="published",
            category_id=cat2.id,
            created_at=datetime(2026, 11, 3, tzinfo=timezone.utc),
        )
        session.add_all([course_python, course_fastapi])
        session.flush()

        # 4. Enrollments
        enr1 = Enrollment(
            id=uuid4(),
            student_id=user_student.id,
            course_id=course_python.id,
            payment_amount_vnd=500000,
            payment_status="paid",
            status="active",
            progress_percent=40,
            enrolled_at=datetime(2026, 11, 10, tzinfo=timezone.utc),
        )
        enr2 = Enrollment(
            id=uuid4(),
            student_id=user_student.id,
            course_id=course_fastapi.id,
            payment_amount_vnd=1000000,
            payment_status="paid",
            status="active",
            progress_percent=70,
            enrolled_at=datetime(2026, 11, 15, tzinfo=timezone.utc),
        )
        session.add_all([enr1, enr2])
        session.flush()

        # 5. Payments (1.500.000 VND tong cong)
        pay1 = Payment(
            id=uuid4(),
            enrollment_id=enr1.id,
            student_id=user_student.id,
            course_id=course_python.id,
            amount_vnd=500000,
            payment_method="VNPAY",
            transaction_id="TXN-VNPAY-001",
            payment_status="completed",
            paid_at=datetime(2026, 11, 10, 10, 0, tzinfo=timezone.utc),
        )
        pay2 = Payment(
            id=uuid4(),
            enrollment_id=enr2.id,
            student_id=user_student.id,
            course_id=course_fastapi.id,
            amount_vnd=1000000,
            payment_method="MOMO",
            transaction_id="TXN-MOMO-002",
            payment_status="completed",
            paid_at=datetime(2026, 11, 15, 14, 30, tzinfo=timezone.utc),
        )
        session.add_all([pay1, pay2])

        # 6. Lesson Progress & Quiz
        lp1 = LessonProgress(
            id=uuid4(),
            enrollment_id=enr1.id,
            lesson_id=uuid4(),
            completed=True,
            completed_at=datetime(2026, 11, 12, tzinfo=timezone.utc),
        )
        lp2 = LessonProgress(
            id=uuid4(),
            enrollment_id=enr1.id,
            lesson_id=uuid4(),
            completed=True,
            completed_at=datetime(2026, 11, 13, tzinfo=timezone.utc),
        )
        qa1 = QuizAttempt(
            id=uuid4(),
            enrollment_id=enr1.id,
            quiz_id=uuid4(),
            score=85.0,
            passed=True,
            started_at=datetime(2026, 11, 13, tzinfo=timezone.utc),
        )
        session.add_all([lp1, lp2, qa1])
        session.commit()

    return etl_engine, engine


def test_etl_requires_configured_pii_hmac_secret():
    engine = create_engine("sqlite:///:memory:")
    with pytest.raises(ValueError, match="ANALYTICS_PII_HMAC_KEY"):
        AnalyticsETLEngine(engine, privacy_salt="short")


# ============================================================================
# 1. KIEM THU THUC THI BATCH VA DOI CHIEU DOANH THU
# ============================================================================

def test_etl_batch_execution_and_financial_reconciliation(etl_test_env):
    """Kiem tra chay batch thanh cong va doi chieu 100% tong tien nguon-dich."""
    etl_engine, engine = etl_test_env

    result = etl_engine.run_batch(
        batch_uuid="batch-test-001",
        environment="SANDBOX",
        dry_run=False,
    )

    assert result["status"] == "success"
    assert result["rows_inserted"] > 0
    assert result["reconciliation"]["reconciliation_status"] == "MATCHED"
    assert result["reconciliation"]["difference"] == 0

    with Session(engine) as session:
        # Kiem tra FactCashTransaction
        cash_txns = session.scalars(select(FactCashTransaction)).all()
        assert len(cash_txns) == 2

        total_dw_revenue = session.scalar(
            select(func.sum(FactCashTransaction.signed_amount_minor))
        )
        assert total_dw_revenue == 1500000, f"Tong doanh thu phai la 1,500,000 VND, thuc te: {total_dw_revenue}"

        # Kiem tra FactEnrollment
        enrs = session.scalars(select(FactEnrollment)).all()
        assert len(enrs) == 2
        for e in enrs:
            assert e.enrolled_count == 1

        # Kiem tra etl_batch_logs
        log = session.scalar(
            select(EtlBatchLog).where(EtlBatchLog.batch_uuid == "batch-test-001")
        )
        assert log is not None
        assert log.status == "success"
        assert log.environment == "SANDBOX"
        assert log.finished_at is not None
        assert log.error_summary is None


# ============================================================================
# 2. KIEM THU TINH LUY NGHIEM (IDEMPOTENCY) KHI CHAY LAP LAI
# ============================================================================

def test_etl_idempotency_no_row_inflation_or_revenue_doubling(etl_test_env):
    """
    QUY TAC BAT BIEN:
    Chay lai cung mot batch ETL lan 2, lan 3:
    1. So dong trong FactCashTransaction, FactEnrollment, DimCourse, DimStudent KHONG DOI.
    2. Tong doanh thu KHONG DUOC NHAN DOI (giu nguyen 1,500,000 VND).
    3. So ban ghi them moi = 0 (rows_inserted == 0), chi cap nhat (rows_updated >= 0).
    """
    etl_engine, engine = etl_test_env

    # Chay lan 1
    res1 = etl_engine.run_batch(batch_uuid="batch-run-1")
    assert res1["status"] == "success"
    assert res1["rows_inserted"] > 0

    with Session(engine) as session:
        init_txns_count = session.scalar(select(func.count(FactCashTransaction.cash_transaction_key)))
        init_enr_count = session.scalar(select(func.count(FactEnrollment.enrollment_fact_key)))
        init_rev = session.scalar(select(func.sum(FactCashTransaction.signed_amount_minor)))

    # Chay lan 2 (cung nguon du lieu)
    res2 = etl_engine.run_batch(batch_uuid="batch-run-2")
    assert res2["status"] == "success"
    assert res2["rows_inserted"] == 0, f"Lan chay thu 2 khong duoc insert dong moi, thuc te insert: {res2['rows_inserted']}"

    with Session(engine) as session:
        second_txns_count = session.scalar(select(func.count(FactCashTransaction.cash_transaction_key)))
        second_enr_count = session.scalar(select(func.count(FactEnrollment.enrollment_fact_key)))
        second_rev = session.scalar(select(func.sum(FactCashTransaction.signed_amount_minor)))

        # Kiem tra khong bi nhan doi
        assert second_txns_count == init_txns_count == 2
        assert second_enr_count == init_enr_count == 2
        assert second_rev == init_rev == 1500000, f"Doanh thu bi nhan doi: {second_rev} thay vi 1,500,000"


def test_reusing_batch_id_updates_log_without_duplicate_facts(etl_test_env):
    etl_engine, engine = etl_test_env
    first = etl_engine.run_batch(batch_uuid="batch-retry-same-id")
    second = etl_engine.run_batch(batch_uuid="batch-retry-same-id")

    assert first["status"] == second["status"] == "success"
    assert first["rows_inserted"] > 0
    assert second["rows_inserted"] == 0

    with Session(engine) as session:
        logs = session.scalars(
            select(EtlBatchLog).where(EtlBatchLog.batch_uuid == "batch-retry-same-id")
        ).all()
        assert len(logs) == 1
        assert logs[0].status == "success"
        assert logs[0].environment == "SANDBOX"
        assert logs[0].rows_read > 0
        assert logs[0].finished_at is not None
        assert session.scalar(select(func.count(FactCashTransaction.cash_transaction_key))) == 2
        assert session.scalar(select(func.sum(FactCashTransaction.signed_amount_minor))) == 1500000


def test_invalid_source_value_rolls_back_batch_and_is_audited(etl_test_env):
    etl_engine, engine = etl_test_env
    with Session(engine) as session:
        enrollment = session.scalar(select(Enrollment))
        enrollment.progress_percent = 101
        session.commit()

    with pytest.raises(IntegrityValidationError, match="invalid status or progress"):
        etl_engine.run_batch(batch_uuid="batch-invalid-source")

    with Session(engine) as session:
        log = session.scalar(
            select(EtlBatchLog).where(EtlBatchLog.batch_uuid == "batch-invalid-source")
        )
        assert log is not None
        assert log.status == "failed"
        assert log.rows_rejected == 1
        assert log.finished_at is not None
        assert session.scalar(select(func.count(FactCashTransaction.cash_transaction_key))) == 0


# ============================================================================
# 3. KIEM THU DOI CHIEU TAI CHINH & PHAT HIEN SAI LECH
# ============================================================================

def test_reconciliation_detects_financial_mismatch(etl_test_env):
    """Neu co sai lech doanh thu giua OLTP va DW, phai nem ra FinancialReconciliationError."""
    etl_engine, engine = etl_test_env

    # Chay ETL thanh cong
    etl_engine.run_batch(batch_uuid="batch-recon-init")

    # Co tinh tao sai lech: Them 1 payment moi vao OLTP ma chua nạp sang DW
    with Session(engine) as session:
        unmapped_payment = Payment(
            id=uuid4(),
            student_id=uuid4(),
            course_id=uuid4(),
            amount_vnd=200000,
            payment_method="VNPAY",
            transaction_id="TXN-UNSYNCED-009",
            payment_status="completed",
            paid_at=datetime.now(timezone.utc),
        )
        session.add(unmapped_payment)
        session.commit()

        # Goi ham doi chieu rieng -> Bat buoc phai phat hien sai lech 200,000 VND
        with pytest.raises(FinancialReconciliationError) as exc_info:
            etl_engine.reconcile_financial_data(session, environment="SANDBOX")

        assert "Lech doanh thu" in str(exc_info.value)
        assert "200,000" in str(exc_info.value)


# ============================================================================
# 4. KIEM THU CO CHE ROLLBACK KHI GAP LOI
# ============================================================================

def test_etl_rollback_on_failure_and_failed_audit_log(etl_test_env):
    """Khi xay ra loi trong qua trinh nap, batch phai tu rollback va ghi status = failed."""
    etl_engine, engine = etl_test_env

    # Tao loi co chu y bang cach gia lap ham sync bi loi
    original_sync = etl_engine.sync_fact_cash_transactions

    def broken_sync(session, environment="SANDBOX"):
        raise ValueError("Loi ket noi giam sat toan ven du lieu mo phong")

    etl_engine.sync_fact_cash_transactions = broken_sync

    with pytest.raises(ValueError, match="Loi ket noi giam sat"):
        etl_engine.run_batch(batch_uuid="batch-fail-001")

    # Khoi phuc lai ham sync
    etl_engine.sync_fact_cash_transactions = original_sync

    # Kiem tra trong DB:
    # 1. etl_batch_logs ghi nhan status = 'failed'
    # 2. Khong co du lieuFact nao bi commit do dang
    with Session(engine) as session:
        log = session.scalar(
            select(EtlBatchLog).where(EtlBatchLog.batch_uuid == "batch-fail-001")
        )
        assert log is not None
        assert log.status == "failed"
        assert log.finished_at is not None
        assert "Loi ket noi giam sat" in (log.error_summary or "")

        # Toan bo Fact phai trong (0 ban ghi vi da rollback)
        cash_count = session.scalar(select(func.count(FactCashTransaction.cash_transaction_key)))
        assert cash_count == 0


# ============================================================================
# 5. KIEM THU AN DANH PII TRONG DIM_STUDENT
# ============================================================================

def test_etl_anonymizes_student_pii(etl_test_env):
    """Kiem tra hoc vien khi nap sang DimStudent khong mang bat ky PII truc tiep nao."""
    etl_engine, engine = etl_test_env
    etl_engine.run_batch(batch_uuid="batch-pii-check")

    with Session(engine) as session:
        dim_students = session.scalars(select(DimStudent)).all()
        assert len(dim_students) >= 1

        for s in dim_students:
            # student_hash phai la chuoi hex 64 ky tu (SHA-256)
            assert len(s.student_hash) == 64
            # Khong bao chua email cua hoc vien
            assert "@" not in s.student_hash
            assert "Nguyen Van" not in s.student_hash
