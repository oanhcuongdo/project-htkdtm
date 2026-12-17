from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

from app.core.database import Base
import app.models  # noqa: F401


def test_smartedu_foundation_tables_registered_in_metadata():
    expected_tables = {
        "carts",
        "cart_items",
        "orders",
        "order_items",
        "refunds",
        "dataset_versions",
        "audit_logs",
    }
    missing = expected_tables - set(Base.metadata.tables.keys())
    assert not missing, f"Missing expected SmartEdu tables: {sorted(missing)}"


def test_courses_offer_type_and_governance_columns():
    courses = Base.metadata.tables["courses"]
    for col_name in ("offer_type", "approval_status", "source_url", "dataset_version_id"):
        assert col_name in courses.c, f"courses.{col_name} missing"
    assert courses.c.offer_type.nullable is False
    assert courses.c.approval_status.nullable is False
    assert courses.c.source_url.nullable is True


def test_enrollment_unique_student_course_constraint():
    enrollments = Base.metadata.tables["enrollments"]
    constraint_names = {c.name for c in enrollments.constraints if c.name}
    assert "uq_enrollments_student_course" in constraint_names


def test_payment_idempotency_and_order_link_columns():
    payments = Base.metadata.tables["payments"]
    assert "order_id" in payments.c
    assert "idempotency_key" in payments.c
    assert payments.c.idempotency_key.unique is True


def test_student_learning_profile_nullable_level_and_confirmation():
    profiles = Base.metadata.tables["student_learning_profiles"]
    assert "intake_skills_json" in profiles.c
    assert "confirmed_at" in profiles.c
    assert profiles.c.level.nullable is True


def test_alembic_single_head_points_to_smartedu_foundation():
    backend_dir = Path(__file__).resolve().parents[1]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    script = ScriptDirectory.from_config(alembic_cfg)
    heads = script.get_heads()
    assert heads == ["i3c4d5e6f7a8"]
    head_rev = script.get_revision("i3c4d5e6f7a8")
    assert head_rev is not None
    assert head_rev.down_revision == "h2b3c4d5e6f7"
