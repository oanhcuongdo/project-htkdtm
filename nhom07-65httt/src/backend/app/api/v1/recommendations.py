import secrets
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.dependencies.auth import get_current_user
from app.dependencies.db import get_db
from app.models.course import Course
from app.models.governance import DatasetVersion
from app.models.smartedu import StudentLearningProfile
from app.models.user import User
from app.schemas.model_evaluation import (
    ModelEvaluationBatch,
    ModelEvaluationBatchReceipt,
)
from app.schemas.recommendation import (
    RecommendationRunReceipt,
    RecommendationRunTrace,
)
from app.scripts.seed_smartedu_courses import seed_smartedu_data
from app.services.model_evaluation_service import (
    ModelEvaluationConflictError,
    persist_model_evaluation_batch,
)
from app.services.recommendation_service import (
    RecommendationTraceConflictError,
    persist_recommendation_trace,
)
from app.services.taxonomy_service import build_dag_roadmap

router = APIRouter()
roadmap_router = APIRouter()


async def require_recommender_service(
    x_internal_api_key: str = Header(..., alias="X-Internal-API-Key"),
) -> None:
    configured_key = settings.INTERNAL_API_KEY
    if not configured_key or not secrets.compare_digest(
        x_internal_api_key,
        configured_key,
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: invalid internal API key",
        )


def _detect_missing_fields(profile: StudentLearningProfile | None) -> list[str]:
    if profile is None:
        return [
            "Mục tiêu nghề nghiệp",
            "Kỹ năng hiện có",
            "Cấp độ hiện tại",
            "Ngân sách tối đa",
            "Số giờ học/tuần",
        ]
    missing: list[str] = []
    if not profile.career_goal:
        missing.append("Mục tiêu nghề nghiệp")
    if not profile.skills_json:
        missing.append("Kỹ năng hiện có")
    if not profile.level:
        missing.append("Cấp độ hiện tại")
    if profile.max_budget is None:
        missing.append("Ngân sách tối đa")
    if profile.hours_per_week is None:
        missing.append("Số giờ học/tuần")
    return missing


def _level_label_vi(level: str | None) -> str:
    lv = (level or "BEGINNER").strip().upper()
    if lv == "ADVANCED":
        return "Nâng cao"
    if lv == "INTERMEDIATE":
        return "Trung cấp"
    return "Cơ bản"


def _score_courses_for_student(
    courses: list[Course],
    profile: StudentLearningProfile | None,
    model_version: str,
    top_k: int,
) -> list[dict[str, Any]]:
    goal_text = (profile.career_goal or "").lower() if profile else ""
    goal_tokens = [tok for tok in goal_text.replace("-", " ").split() if len(tok) >= 2]
    user_skills = {s.strip().lower() for s in (profile.skills_json or [])} if profile else set()
    user_level = (profile.level or "beginner").strip().lower() if profile else "beginner"
    max_budget = profile.max_budget if profile else None

    level_order = {"beginner": 0, "intermediate": 1, "advanced": 2}
    u_lv_idx = level_order.get(user_level, 0)

    scored: list[dict[str, Any]] = []
    for idx, course in enumerate(courses):
        raw_tags = [t.strip() for t in (course.tags or "").split(",") if t.strip()]
        if not raw_tags and course.learning_outcomes:
            raw_tags = [t.strip() for t in course.learning_outcomes.split(",") if t.strip()]
        if not raw_tags:
            raw_tags = [course.title]

        haystack = f"{course.title} {course.description or ''} {' '.join(raw_tags)}".lower()

        # S: Semantic / Goal overlap (0-100)
        if goal_tokens:
            hits = sum(1 for tok in goal_tokens if tok in haystack)
            s_score = min(98, round(55 + (hits / len(goal_tokens)) * 43))
        else:
            s_score = 70 + ((idx * 5) % 18)

        # G: Skill gap coverage (0-100)
        skills_to_gain = [sk for sk in raw_tags if sk.lower() not in user_skills]
        if raw_tags:
            gap_ratio = len(skills_to_gain) / len(raw_tags)
            g_score = min(98, round(45 + gap_ratio * 50))
        else:
            g_score = 60

        # L: Level fit (0-100)
        c_level = (course.level or "BEGINNER").strip().lower()
        c_lv_idx = level_order.get(c_level, 0)
        diff = abs(c_lv_idx - u_lv_idx)
        l_score = 95 if diff == 0 else (75 if diff == 1 else 50)

        # Budget soft check
        budget_ok = max_budget is None or int(course.price_vnd or 0) <= max_budget

        if model_version == "M0":
            total = round(s_score * 0.80 + g_score * 0.10 + l_score * 0.10)
        elif model_version == "M1":
            total = round(s_score * 0.60 + g_score * 0.30 + l_score * 0.10)
        else:
            # M2 canonical weights from m2_hybrid.py & DeCuong.docx: 0.50*S + 0.35*G + 0.15*L
            total = round(s_score * 0.50 + g_score * 0.35 + l_score * 0.15)
            if not budget_ok:
                total = max(40, total - 10)

        reasons: list[str] = []
        if goal_text:
            reasons.append(
                f'Nội dung khớp mục tiêu "{profile.career_goal}" với độ tương đồng ngữ nghĩa S = {s_score}%.'
            )
        else:
            reasons.append(
                f"Khóa học nội bộ tiêu chuẩn trên SmartEdu có điểm ngữ nghĩa nền S = {s_score}%."
            )
        if skills_to_gain:
            reasons.append(
                f"Bù trực tiếp {len(skills_to_gain)} kỹ năng còn thiếu: {', '.join(skills_to_gain[:3])}."
            )
        reasons.append(
            f'Trình độ "{_level_label_vi(course.level)}" tương thích L = {l_score}% với năng lực hiện tại.'
        )
        if not budget_ok and max_budget is not None:
            reasons.append(
                f"Lưu ý: học phí ({course.price_vnd:,}đ) vượt ngân sách tối đa ({max_budget:,}đ)."
            )

        is_external = (course.offer_type or "INTERNAL").upper() == "EXTERNAL_REFERENCE"
        scored.append(
            {
                "rank": 0,
                "course_id": str(course.id),
                "title": course.title,
                "description": course.description or "",
                "price": int(course.price_vnd or 0),
                "offer_type": "EXTERNAL_REFERENCE" if is_external else "INTERNAL",
                "is_external": is_external,
                "source_name": "External Reference" if is_external else "SmartEdu Internal",
                "external_url": course.source_url if is_external else None,
                "level_label": _level_label_vi(course.level),
                "match_score": max(40, min(99, total)),
                "scores": {"S": s_score, "G": g_score, "L": l_score},
                "skills_to_gain": skills_to_gain or raw_tags,
                "reasons": reasons,
                "model_version": model_version,
            }
        )

    scored.sort(key=lambda item: (-item["match_score"], item["price"], item["title"]))
    top_items = scored[:top_k]
    for rank, item in enumerate(top_items, start=1):
        item["rank"] = rank
    return top_items


@router.get("")
async def get_student_recommendations(
    model_version: str = Query(default="M2", pattern="^(M0|M1|M2)$"),
    top_k: int = Query(default=6, ge=1, le=20),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    prof_res = await db.execute(
        select(StudentLearningProfile).where(StudentLearningProfile.user_id == current_user.id)
    )
    profile = prof_res.scalar_one_or_none()
    missing_fields = _detect_missing_fields(profile)

    courses_res = await db.execute(
        select(Course).where(Course.status == "published").order_by(Course.created_at.desc())
    )
    courses = list(courses_res.scalars().all())
    if not courses:
        await seed_smartedu_data(db)
        courses_res = await db.execute(
            select(Course).where(Course.status == "published").order_by(Course.created_at.desc())
        )
        courses = list(courses_res.scalars().all())

    active_dv = (
        await db.execute(
            select(DatasetVersion)
            .where(DatasetVersion.is_active.is_(True))
            .order_by(DatasetVersion.published_at.desc())
        )
    ).scalars().first()

    items = _score_courses_for_student(courses, profile, model_version, top_k)
    return {
        "run_id": str(uuid4()),
        "model_version": model_version,
        "dataset_version": active_dv.version_tag if active_dv else "internal-seed",
        "missing_fields": missing_fields,
        "items": items,
    }


@roadmap_router.get("/roadmap")
async def get_student_roadmap(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    prof_res = await db.execute(
        select(StudentLearningProfile).where(StudentLearningProfile.user_id == current_user.id)
    )
    profile = prof_res.scalar_one_or_none()

    courses_res = await db.execute(
        select(Course).where(Course.status == "published").order_by(Course.created_at.desc())
    )
    courses = list(courses_res.scalars().all())
    if not courses:
        await seed_smartedu_data(db)
        courses_res = await db.execute(
            select(Course).where(Course.status == "published").order_by(Course.created_at.desc())
        )
        courses = list(courses_res.scalars().all())

    return build_dag_roadmap(
        career_goal=profile.career_goal if profile else None,
        user_skills=list(profile.skills_json or []) if profile else [],
        published_courses=courses,
        max_steps=8,
    )


@router.post(
    "/runs",
    response_model=RecommendationRunReceipt,
    status_code=status.HTTP_201_CREATED,
)
async def record_recommendation_run(
    trace: RecommendationRunTrace,
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_recommender_service),
) -> RecommendationRunReceipt:
    try:
        run = await persist_recommendation_trace(db, trace)
    except RecommendationTraceConflictError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
    return RecommendationRunReceipt(
        id=run.id,
        request_id=run.request_id,
        model_name=run.model_name,
        model_version=run.model_version,
        dataset_version_id=run.dataset_version_id,
        candidate_set_hash=run.candidate_set_hash,
        trace_sha256=run.trace_sha256,
        item_count=len(run.items),
        created_at=run.created_at,
    )


@router.post(
    "/evaluations",
    response_model=ModelEvaluationBatchReceipt,
    status_code=status.HTTP_201_CREATED,
)
async def record_model_evaluation(
    batch: ModelEvaluationBatch,
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_recommender_service),
) -> ModelEvaluationBatchReceipt:
    try:
        rows, digest = await persist_model_evaluation_batch(db, batch)
    except ModelEvaluationConflictError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
    return ModelEvaluationBatchReceipt(
        evaluation_batch_id=batch.evaluation_batch_id,
        batch_sha256=digest,
        model_count=len(rows),
        dataset_version_id=batch.dataset_version_id,
        evaluation_split=batch.evaluation_split,
        created_at=batch.created_at,
    )
