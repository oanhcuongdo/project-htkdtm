from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient

from app.dependencies.auth import get_current_user
from app.main import app
from app.schemas.course import CourseResponse
from app.services.commerce_service import assert_course_purchasable
from app.services.progress_service import ProgressService


def _fake_course(offer_type: str = "INTERNAL", status: str = "published", approval_status: str = "approved"):
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    return SimpleNamespace(
        id=uuid4(),
        lecturer_id=uuid4(),
        category_id=None,
        title="Python Backend SmartEdu",
        description="Course desc",
        thumbnail_url=None,
        price_vnd=499000,
        price=499000,
        status=status,
        offer_type=offer_type,
        approval_status=approval_status,
        source_url="https://example.com/external-course" if offer_type == "EXTERNAL_REFERENCE" else None,
        dataset_version_id=None,
        level="BEGINNER",
        language="vi",
        requirements=None,
        learning_outcomes=None,
        tags="python,fastapi",
        view_count=0,
        rating_avg=0.0,
        rating_count=0,
        enrollment_count=0,
        lesson_count=0,
        created_at=now,
        updated_at=now,
        lecturer=None,
        category=None,
    )


def test_assert_course_purchasable_blocks_external_and_unapproved():
    # Approved INTERNAL -> allowed
    assert_course_purchasable(_fake_course("INTERNAL", "published", "approved"))

    # EXTERNAL_REFERENCE -> blocked (400)
    with pytest.raises(HTTPException) as exc_ext:
        assert_course_purchasable(_fake_course("EXTERNAL_REFERENCE", "published", "approved"))
    assert exc_ext.value.status_code == 400
    assert "EXTERNAL_REFERENCE" in exc_ext.value.detail

    # Unapproved INTERNAL (draft / pending_review / rejected) -> blocked (400)
    for st in ("draft", "pending_review", "rejected"):
        with pytest.raises(HTTPException) as exc_unapproved:
            assert_course_purchasable(_fake_course("INTERNAL", st, st))
        assert exc_unapproved.value.status_code == 400


def test_course_response_computes_allowed_action_by_offer_type():
    ext_resp = CourseResponse.model_validate(_fake_course("EXTERNAL_REFERENCE", "published", "approved"))
    assert ext_resp.allowed_action == "external_redirect"
    assert ext_resp.source_url == "https://example.com/external-course"

    int_ok = CourseResponse.model_validate(_fake_course("INTERNAL", "published", "approved"))
    assert int_ok.allowed_action == "buy"

    int_draft = CourseResponse.model_validate(_fake_course("INTERNAL", "draft", "draft"))
    assert int_draft.allowed_action == "unavailable"


@pytest.mark.asyncio
async def test_progress_service_enforces_quiz_score_70_rule():
    course_id = uuid4()
    enrollment_id = uuid4()
    fake_enrollment = SimpleNamespace(id=enrollment_id, course_id=course_id, status="active")

    # Build mocked repos + async db session
    progress_repo = MagicMock()
    progress_repo.count_completed = AsyncMock(return_value=2)
    material_repo = MagicMock()
    material_repo.count_by_course = AsyncMock(return_value=2)

    enrollment_repo = MagicMock()
    enrollment_repo.get_by_id = AsyncMock(return_value=fake_enrollment)
    mock_db = MagicMock()
    enrollment_repo.db = mock_db

    svc = ProgressService(progress_repo, material_repo, enrollment_repo)

    # Case 1: Course has quiz, best score is 65 (< 70) -> NOT complete
    quiz_ids_result = MagicMock()
    quiz_ids_result.scalars.return_value.all.return_value = [uuid4()]
    low_score_result = MagicMock()
    low_score_result.scalar.return_value = 65.0
    mock_db.execute = AsyncMock(side_effect=[quiz_ids_result, low_score_result])
    assert await svc.is_enrollment_complete(enrollment_id, total_lessons=3, completed_lessons=3) is False

    # Case 2: Course has quiz, best score is 70 (>= 70) -> COMPLETE
    pass_score_result = MagicMock()
    pass_score_result.scalar.return_value = 70.0
    mock_db.execute = AsyncMock(side_effect=[quiz_ids_result, pass_score_result])
    assert await svc.is_enrollment_complete(enrollment_id, total_lessons=3, completed_lessons=3) is True

    # Case 3: Quiz >= 70, but lessons incomplete (2/3) -> NOT complete
    assert await svc.is_enrollment_complete(enrollment_id, total_lessons=3, completed_lessons=2) is False


@pytest.mark.asyncio
async def test_new_commerce_and_dataset_routes_registered_and_protected():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        for method, path in [
            ("GET", "/api/v1/cart"),
            ("GET", "/api/v1/orders"),
            ("GET", f"/api/v1/orders/{uuid4()}"),
            ("POST", f"/api/v1/orders/{uuid4()}/refund"),
            ("POST", "/api/v1/admin/crawl-batches/ingest"),
            ("GET", "/api/v1/admin/crawl-batches/BATCH-01/records"),
            ("GET", "/api/v1/admin/dataset-versions"),
        ]:
            resp = await client.request(method, path)
            assert resp.status_code == 401, f"{method} {path} returned {resp.status_code}"

        # Student cannot access admin dataset-versions or ingest
        app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
            id=uuid4(), email="sv@smartedu.local", role="student", is_active=True, token_version=0
        )
        try:
            assert (await client.get("/api/v1/admin/dataset-versions")).status_code == 403
            assert (await client.get("/api/v1/admin/crawl-batches/BATCH-01/records")).status_code == 403
        finally:
            app.dependency_overrides.pop(get_current_user, None)
