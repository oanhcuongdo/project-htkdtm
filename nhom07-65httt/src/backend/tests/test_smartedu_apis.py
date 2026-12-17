from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from app.services.taxonomy_service import (
    build_dag_roadmap,
    evaluate_intake_submission,
    load_intake_questions_data,
    load_internal_courses_seed,
    load_udemy_csv_summary,
)


def test_intake_evaluation_weights_and_thresholds():
    intake = load_intake_questions_data()
    questions = [q for q in intake["questions"] if q.get("is_active", True)]
    assert len(questions) == 20

    # All correct -> 100% ADVANCED
    all_correct = {q["question_id"]: q["correct_index"] for q in questions}
    res_hi = evaluate_intake_submission(all_correct)
    assert res_hi["score"] == 20
    assert res_hi["percentage"] == 100
    assert res_hi["level"] == "Nâng cao"
    assert res_hi["untested_skill_policy"] is None
    assert len(res_hi["achieved_skill_ids"]) > 0

    # All wrong -> 0% BEGINNER
    all_wrong = {q["question_id"]: (q["correct_index"] + 1) % 4 for q in questions}
    res_lo = evaluate_intake_submission(all_wrong)
    assert res_lo["score"] == 0
    assert res_lo["percentage"] == 0
    assert res_lo["level"] == "Cơ bản"
    assert res_lo["achieved_skill_ids"] == []


def test_dag_roadmap_orders_prerequisites_and_matches_courses():
    sample_courses = [
        SimpleNamespace(
            id=uuid4(),
            title="Python & SQL cho Backend Developer",
            description="Học Python, SQL và thiết kế REST API",
            tags="python, sql, rest-api",
            price_vnd=199000,
        ),
        SimpleNamespace(
            id=uuid4(),
            title="Git & Linux cơ bản",
            description="Quản lý mã nguồn với Git và dòng lệnh Linux",
            tags="git, linux",
            price_vnd=0,
        ),
    ]
    roadmap = build_dag_roadmap(
        career_goal="Backend Developer",
        user_skills=["Problem solving", "Git"],
        published_courses=sample_courses,
        max_steps=6,
    )
    assert roadmap["track_id"] == "backend-developer"
    assert len(roadmap["steps"]) == 6
    assert any(s["status"] == "achieved" for s in roadmap["steps"])
    assert all(isinstance(s["courses"], list) and len(s["courses"]) >= 1 for s in roadmap["steps"])
    assert all(s["courses"][0]["course_id"] is not None for s in roadmap["steps"])


def test_dataset_seed_loaders_read_real_files():
    internal = load_internal_courses_seed()
    assert len(internal) >= 5
    summary = load_udemy_csv_summary(sample_limit=5)
    assert summary["total"] > 0
    assert len(summary["samples"]) <= 5


def test_smartedu_routes_registered_and_protected():
    client = TestClient(app)
    paths = set(app.openapi()["paths"].keys())
    expected = {
        "/api/v1/student/profile",
        "/api/v1/intake/questions",
        "/api/v1/intake/submit",
        "/api/v1/recommendations",
        "/api/v1/roadmap",
        "/api/v1/events/track",
        "/api/v1/orders/checkout",
        "/api/v1/payments/verify",
        "/api/v1/courses/{course_id}/submit-review",
        "/api/v1/admin/courses/approvals",
        "/api/v1/admin/courses/{course_id}/approve",
        "/api/v1/admin/courses/{course_id}/reject",
        "/api/v1/admin/crawl-batches",
        "/api/v1/admin/crawl-batches/{batch_code}/review",
        "/api/v1/admin/crawl-batches/{batch_code}/publish",
    }
    missing = expected - paths
    assert not missing, f"Missing SmartEdu routes: {missing}"

    # Unauthenticated requests must be rejected with 401
    for url in (
        "/api/v1/student/profile",
        "/api/v1/intake/questions",
        "/api/v1/recommendations",
        "/api/v1/roadmap",
        "/api/v1/admin/courses/approvals",
        "/api/v1/admin/crawl-batches",
    ):
        resp = client.get(url)
        assert resp.status_code == 401, f"{url} returned {resp.status_code}"


def test_seed_lesson_model_accepts_seed_kwargs():
    from app.models.course_content import Lesson

    lesson = Lesson(
        section_id=uuid4(),
        title="Bài 1: Tổng quan",
        content="Mô tả khóa học",
        order_index=1,
        video_duration=900,
    )
    assert lesson.video_duration == 900
