from __future__ import annotations

from pathlib import Path
from typing import Sequence

from fastapi.testclient import TestClient

import main as ai_main
from main import app
from src.recommendations import api as recommendation_api
from src.recommendations.m1_semantic import M1SemanticRanker
from src.recommendations.tfidf_baseline import TfidfBaseline


class FakeEncoder:
    def encode(
        self,
        sentences: Sequence[str],
        *,
        batch_size: int,
        show_progress_bar: bool,
        convert_to_numpy: bool,
        normalize_embeddings: bool,
    ) -> list[list[float]]:
        return [[1.0, 0.0] for _ in sentences]


def _request_body(*, model: str = "M0") -> dict:
    return {
        "request_id": "00000000-0000-4000-8000-000000000001",
        "student_id": "00000000-0000-4000-8000-000000000002",
        "dataset_version_id": "dataset-api-v1",
        "model_version": model,
        "top_k": 2,
        "profile": {
            "goals": [{"goal_id": "data-analyst", "label": "SQL"}],
            "current_skills": [],
            "current_skill_ids": [],
            "target_level": "INTERMEDIATE",
        },
        "constraints": {
            "allowed_offer_types": ["INTERNAL"],
            "exclude_enrolled_or_completed": True,
            "purchased_course_ids": [],
            "enrolled_course_ids": [],
            "completed_course_ids": [],
            "exclude_course_ids": [],
        },
        "courses": [
            {
                "course_id": "sql-course",
                "title": "SQL for Analysts",
                "description": "Use SQL for data analysis.",
                "skills": ["SQL"],
                "skill_ids": ["sql"],
                "level": "INTERMEDIATE",
                "approval_status": "approved",
                "quality_status": "approved_candidate",
                "offer_type": "INTERNAL",
                "popularity_score": 2,
                "prerequisite_skill_ids": ["sql-basics"],
                "prerequisite_course_ids": [],
            },
            {
                "course_id": "unapproved-course",
                "title": "Unapproved SQL",
                "approval_status": "pending_review",
                "quality_status": "approved_candidate",
                "offer_type": "INTERNAL",
                "prerequisite_course_ids": [],
            },
        ],
    }


def test_rank_endpoint_returns_top_k_score_components_and_versions():
    response = TestClient(app).post(
        "/recommendations/rank",
        json=_request_body(),
        headers={"X-Internal-API-Key": "ci-test-internal-key"},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "ok"
    assert result["model"] == "M0"
    assert result["model_version"] == "m0-tfidf-v1"
    assert result["dataset_version"] == "dataset-api-v1"
    assert result["dataset_version_id"] == "dataset-api-v1"
    assert [item["course_id"] for item in result["items"]] == ["sql-course"]
    assert result["items"][0]["score_components"]["S"] > 0
    assert result["items"][0]["score_components"]["G"] is None
    assert result["items"][0]["score_components"]["L"] is None
    assert result["items"][0]["prerequisite_skill_ids"] == ["sql-basics"]
    assert result["items"][0]["total_score"] == result["items"][0]["score"]
    assert result["processing_time_ms"] >= 0


def test_rank_endpoint_forwards_complete_trace_for_backend_persistence(
    tmp_path: Path,
    monkeypatch,
):
    captured: list[dict] = []

    async def persist_trace(trace: dict[str, object]) -> bool:
        captured.append(trace)
        return True

    monkeypatch.setattr(ai_main, "_persist_recommendation_trace", persist_trace)
    monkeypatch.setenv(
        "RECOMMENDATION_TRACE_URL",
        "http://api:8000/api/v1/recommendations/runs",
    )
    body = _request_body(model="M2")
    body["target_skills"] = [{"skill_id": "sql", "label": "SQL", "weight": 1}]
    body["skill_prerequisites"] = {"sql": [], "analytics": ["sql"]}
    ranker = M1SemanticRanker(cache_dir=tmp_path, encoder=FakeEncoder())
    monkeypatch.setattr(recommendation_api, "_get_m1_ranker", lambda: ranker)
    recommendation_api._cached_m2_ranker.cache_clear()

    try:
        response = TestClient(app).post(
            "/recommendations/rank",
            json=body,
            headers={"X-Internal-API-Key": "ci-test-internal-key"},
        )
    finally:
        recommendation_api._cached_m2_ranker.cache_clear()

    assert response.status_code == 200
    result = response.json()
    assert result["trace_persisted"] is True
    assert len(captured) == 1
    trace = captured[0]
    assert trace["model_version"] == result["model_version"]
    assert trace["dataset_version_id"] == result["dataset_version_id"]
    assert trace["model_config"]["weights"] == {
        "S": 0.5,
        "G": 0.35,
        "L": 0.15,
    }
    assert trace["input_snapshot"]["skill_prerequisites"] == {
        "analytics": ["sql"],
        "sql": [],
    }
    assert trace["items"][0]["explanation"]["claims"]


def test_rank_endpoint_reports_trace_persistence_failure(monkeypatch):
    async def fail_persist(_trace: dict[str, object]) -> bool:
        raise RuntimeError("backend unavailable")

    monkeypatch.setattr(ai_main, "_persist_recommendation_trace", fail_persist)
    monkeypatch.setenv(
        "RECOMMENDATION_TRACE_URL",
        "http://api:8000/api/v1/recommendations/runs",
    )

    response = TestClient(app).post(
        "/recommendations/rank",
        json=_request_body(),
        headers={"X-Internal-API-Key": "ci-test-internal-key"},
    )

    assert response.status_code == 503
    assert response.json()["detail"]["message"] == (
        "Recommendation trace could not be persisted; no results returned"
    )
    assert response.json()["detail"]["processing_time_ms"] >= 0


def test_m2_api_returns_hybrid_components_and_skill_roadmap(
    tmp_path: Path,
    monkeypatch,
):
    ranker = M1SemanticRanker(cache_dir=tmp_path, encoder=FakeEncoder())
    monkeypatch.setattr(recommendation_api, "_get_m1_ranker", lambda: ranker)
    recommendation_api._cached_m2_ranker.cache_clear()
    body = _request_body(model="M2")
    body["target_skills"] = [{"skill_id": "sql", "label": "SQL", "weight": 1}]
    body["skill_prerequisites"] = {"sql": []}

    try:
        response = TestClient(app).post(
            "/recommendations/rank",
            json=body,
            headers={"X-Internal-API-Key": "ci-test-internal-key"},
        )
    finally:
        recommendation_api._cached_m2_ranker.cache_clear()

    assert response.status_code == 200
    result = response.json()
    assert result["model"] == "M2"
    assert result["model_version"].startswith("m2-hybrid-v1-")
    assert result["items"][0]["score_scale"] == "0-100"
    assert result["items"][0]["score_components"] == {"S": 1.0, "G": 1.0, "L": 1.0}
    assert result["skill_roadmap"] == [
        {
            "skill_id": "sql",
            "prerequisite_skill_ids": [],
            "is_target": True,
        }
    ]


def test_m1_api_accepts_model_version_selector_and_returns_semantic_score(
    tmp_path: Path,
    monkeypatch,
):
    ranker = M1SemanticRanker(cache_dir=tmp_path, encoder=FakeEncoder())
    monkeypatch.setattr(recommendation_api, "_get_m1_ranker", lambda: ranker)

    response = TestClient(app).post(
        "/recommendations/rank",
        json=_request_body(model="M1"),
        headers={"X-Internal-API-Key": "ci-test-internal-key"},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["model"] == "M1"
    assert result["model_version"].startswith("sentence-transformers/")
    assert result["items"][0]["score_scale"] == "0-1"
    assert result["items"][0]["score_components"]["S"] == 1.0
    assert result["items"][0]["score_components"]["G"] is None


def test_startup_warmup_loads_recommendation_encoder(monkeypatch, tmp_path: Path):
    calls: list[list[str]] = []

    class RecordingEncoder(FakeEncoder):
        def encode(
            self,
            sentences: Sequence[str],
            *,
            batch_size: int,
            show_progress_bar: bool,
            convert_to_numpy: bool,
            normalize_embeddings: bool,
        ) -> list[list[float]]:
            calls.append(list(sentences))
            return super().encode(
                sentences,
                batch_size=batch_size,
                show_progress_bar=show_progress_bar,
                convert_to_numpy=convert_to_numpy,
                normalize_embeddings=normalize_embeddings,
            )

    ranker = M1SemanticRanker(cache_dir=tmp_path, encoder=RecordingEncoder())
    monkeypatch.setattr(recommendation_api, "_cached_m1_ranker", lambda: ranker)

    recommendation_api.warmup_recommendation_embeddings()

    assert calls == [["recommendation model warm-up"]]


def test_ranking_failure_returns_only_candidates_that_passed_hard_filters(
    monkeypatch,
):
    def fail_rank(*args, **kwargs):
        raise RuntimeError("model unavailable")

    monkeypatch.setattr(TfidfBaseline, "rank", fail_rank)
    body = _request_body()
    body["course_prerequisites"] = {
        "sql-course": [],
        "unapproved-course": None,
    }

    response = TestClient(app).post(
        "/recommendations/rank",
        json=body,
        headers={"X-Internal-API-Key": "ci-test-internal-key"},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "fallback"
    assert result["fallback"] is True
    assert result["fallback_reason"] == "ranking_failed"
    assert [item["course_id"] for item in result["items"]] == ["sql-course"]
    assert result["items"][0]["score"] is None
    assert "recommendation_ranking_failed" in result["warnings"]


def test_fallback_pool_respects_requested_top_k(monkeypatch):
    def fail_rank(*args, **kwargs):
        raise RuntimeError("model unavailable")

    monkeypatch.setattr(TfidfBaseline, "rank", fail_rank)
    body = _request_body()
    body["top_k"] = 6
    for index in range(5):
        body["courses"].append(
            {
                "course_id": f"eligible-{index}",
                "title": f"Eligible course {index}",
                "approval_status": "approved",
                "quality_status": "approved_candidate",
                "offer_type": "INTERNAL",
                "popularity_score": index + 10,
                "prerequisite_course_ids": [],
            }
        )
    body["course_prerequisites"] = {
        course["course_id"]: course.get("prerequisite_course_ids")
        for course in body["courses"]
    }

    response = TestClient(app).post(
        "/recommendations/rank",
        json=body,
        headers={"X-Internal-API-Key": "ci-test-internal-key"},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "fallback"
    assert len(result["items"]) == 6
    assert "unapproved-course" not in {
        item["course_id"] for item in result["items"]
    }


def test_quality_status_blocks_unreviewed_course_even_if_approval_says_approved():
    body = _request_body()
    body["courses"][0]["quality_status"] = "needs_review"

    response = TestClient(app).post(
        "/recommendations/rank",
        json=body,
        headers={"X-Internal-API-Key": "ci-test-internal-key"},
    )

    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["fallback"] is True
    assert response.json()["fallback_reason"] == "no_eligible_candidates"


def test_missing_quality_status_fails_closed_and_reports_missing_field():
    body = _request_body()
    del body["courses"][0]["quality_status"]

    response = TestClient(app).post(
        "/recommendations/rank",
        json=body,
        headers={"X-Internal-API-Key": "ci-test-internal-key"},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "fallback"
    assert result["items"] == []
    assert result["fallback_reason"] == "no_eligible_candidates"
    assert "courses.sql-course.quality_status" in result["missing_fields_warning"]
    assert "no_eligible_candidates" in result["warnings"]


def test_conflicting_model_selectors_are_rejected():
    body = _request_body(model="M0")
    body["model"] = "M2"

    response = TestClient(app).post(
        "/recommendations/rank",
        json=body,
        headers={"X-Internal-API-Key": "ci-test-internal-key"},
    )

    assert response.status_code == 422


def test_rank_endpoint_requires_internal_api_key():
    response = TestClient(app).post(
        "/recommendations/rank",
        json=_request_body(),
    )

    assert response.status_code == 422
