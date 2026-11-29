"""Online recommendation request contract and model orchestration."""

from __future__ import annotations

import hashlib
import json
import logging
import math
import threading
import time
from collections import OrderedDict
from functools import lru_cache
from typing import Literal, Mapping
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, model_validator

from src.recommendations.candidate_filter import (
    CandidateFilterResult,
    CourseCandidate,
    StudentProfile,
    filter_candidates,
)
from src.recommendations.explanation_builder import (
    RankedItemEvidence,
    build_recommendation_trace,
    ranked_items_from_m0,
    ranked_items_from_m1,
    ranked_items_from_m2,
)
from src.recommendations.m1_semantic import (
    DEFAULT_MODEL_NAME,
    DEFAULT_MODEL_REVISION,
    M1SemanticRanker,
)
from src.recommendations.m2_hybrid import (
    DEFAULT_M2_WEIGHTS,
    M2HybridRanker,
    WeightedTargetSkill,
)
from src.recommendations.tfidf_baseline import (
    MODEL_VERSION as M0_MODEL_VERSION,
    VECTORIZER_CONFIG,
    CourseDocument,
    LearnerProfile,
    TfidfBaseline,
    terms_from_value,
)

logger = logging.getLogger("ai.recommendations")
ModelName = Literal["M0", "M1", "M2"]
_M0_CACHE_LIMIT = 2
_M0_VERSION_LIMIT = 32
_M0_LOCK = threading.RLock()
_M0_BASELINES: OrderedDict[str, tuple[str, TfidfBaseline]] = OrderedDict()
_M0_CATALOG_HASHES: OrderedDict[str, str] = OrderedDict()


class GoalInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    goal_id: str | None = None
    label: str | None = None
    goal_name: str | None = None


class SkillInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    skill_id: str | None = None
    label: str | None = None
    proficiency: str | float | None = None
    source: str | None = None
    confidence: float | None = Field(default=None, ge=0, le=1, allow_inf_nan=False)


class TargetSkillInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    skill_id: str = Field(min_length=1, max_length=128)
    label: str = Field(min_length=1, max_length=255)
    weight: float = Field(gt=0, allow_inf_nan=False)


class RecommendationProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    goals: list[str | GoalInput] | None = Field(default=None, max_length=100)
    current_skills: list[str | SkillInput] | None = Field(default=None, max_length=500)
    current_skill_ids: list[str] | None = Field(default=None, max_length=500)
    target_level: Literal["BEGINNER", "INTERMEDIATE", "ADVANCED"] | None = None
    level_source: Literal["self_report", "intake_test"] | None = None


class RecommendationConstraints(BaseModel):
    model_config = ConfigDict(extra="forbid")

    allowed_offer_types: list[str] | None = Field(default=None, max_length=10)
    max_budget_amount: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    available_hours_per_week: float | None = Field(
        default=None, gt=0, allow_inf_nan=False
    )
    exclude_enrolled_or_completed: bool | None = None
    exclude_course_ids: list[str] | None = Field(default=None, max_length=5000)
    purchased_course_ids: list[str] | None = Field(default=None, max_length=5000)
    enrolled_course_ids: list[str] | None = Field(default=None, max_length=5000)
    completed_course_ids: list[str] | None = Field(default=None, max_length=5000)


class RecommendationCourse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    course_id: str = Field(min_length=1, max_length=255)
    title: str = Field(min_length=1, max_length=1000)
    description: str | None = Field(default=None, max_length=50000)
    skills: list[str | SkillInput] | None = Field(default=None, max_length=500)
    direct_skills: list[str | SkillInput] | None = Field(default=None, max_length=500)
    inferred_skills: list[str | SkillInput] | None = Field(default=None, max_length=500)
    skill_ids: list[str] | None = Field(default=None, max_length=500)
    level: str | None = Field(default=None, max_length=32)
    approval_status: str | None = Field(default=None, max_length=32)
    quality_status: Literal["approved_candidate", "needs_review", "rejected"] | None = None
    offer_type: str | None = Field(default=None, max_length=32)
    price_amount: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    price_currency: str | None = Field(default=None, min_length=3, max_length=3)
    duration_minutes: int | None = Field(default=None, ge=0)
    required_hours_per_week: float | None = Field(
        default=None, ge=0, allow_inf_nan=False
    )
    popularity_score: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    prerequisite_skill_ids: list[str] | None = Field(default=None, max_length=500)
    prerequisite_course_ids: list[str] | None = Field(default=None, max_length=500)
    provider: str | None = Field(default=None, max_length=255)
    language: str | None = Field(default=None, max_length=32)
    source_name: str | None = Field(default=None, max_length=255)
    source_course_id: str | None = Field(default=None, max_length=255)
    canonical_url: str | None = Field(default=None, max_length=2048)
    category_ids: list[str] | None = Field(default=None, max_length=500)
    quality_flags: list[str] | None = Field(default=None, max_length=100)


class RecommendationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: UUID
    student_id: UUID | None = None
    learner_key: str | None = Field(default=None, min_length=1, max_length=128)
    dataset_version_id: str = Field(min_length=1, max_length=128)
    model: ModelName = "M2"
    # Accepts M0/M1/M2 for callers that use model_version as their selector.
    model_version: ModelName | None = None
    top_k: int = Field(default=5, ge=1, le=50)
    profile: RecommendationProfile = Field(default_factory=RecommendationProfile)
    constraints: RecommendationConstraints = Field(
        default_factory=RecommendationConstraints
    )
    courses: list[RecommendationCourse] = Field(min_length=1, max_length=5000)
    course_prerequisites: dict[str, list[str] | None] | None = None
    target_skills: list[TargetSkillInput] | None = Field(default=None, max_length=500)
    skill_prerequisites: dict[str, list[str] | None] | None = None

    @model_validator(mode="after")
    def validate_identity_and_model(self) -> RecommendationRequest:
        if (self.student_id is None) == (self.learner_key is None):
            raise ValueError("provide exactly one of student_id or learner_key")
        if (
            self.model_version is not None
            and "model" in self.model_fields_set
            and self.model_version != self.model
        ):
            raise ValueError("model and model_version selectors must match")
        if not self.dataset_version_id.strip():
            raise ValueError("dataset_version_id must not be blank")
        return self

    @property
    def selected_model(self) -> ModelName:
        return self.model_version or self.model


class RecommendationItem(BaseModel):
    course_id: str
    title: str
    rank: int
    score: float | None
    total_score: float | None
    score_scale: Literal["0-1", "0-100"]
    score_components: dict[str, float | None]
    prerequisite_skill_ids: list[str] | None
    reasons: list[str]
    warnings: list[str]
    explanation: dict[str, object]


class RoadmapItem(BaseModel):
    skill_id: str
    prerequisite_skill_ids: list[str]
    is_target: bool


class RecommendationResponse(BaseModel):
    _audit_trace: dict[str, object] | None = PrivateAttr(default=None)

    status: Literal["ok", "fallback"]
    request_id: UUID
    model: ModelName
    model_version: str
    dataset_version: str
    dataset_version_id: str
    candidate_set_hash: str | None
    top_k: int
    items: list[RecommendationItem]
    skill_roadmap: list[RoadmapItem] | None
    roadmap_warning: str | None
    missing_fields_warning: list[str]
    warnings: list[str]
    fallback: bool
    fallback_reason: str | None
    processing_time_ms: float
    trace_persisted: bool | None = None


def _get_m1_ranker() -> M1SemanticRanker:
    return _cached_m1_ranker()


@lru_cache(maxsize=1)
def _cached_m1_ranker() -> M1SemanticRanker:
    return M1SemanticRanker()


@lru_cache(maxsize=1)
def _cached_m2_ranker() -> M2HybridRanker:
    return M2HybridRanker(_get_m1_ranker())


def warmup_recommendation_embeddings() -> None:
    """Load the semantic model at process startup without blocking health probes."""
    _cached_m1_ranker().warmup()


def rank_recommendations(payload: RecommendationRequest) -> RecommendationResponse:
    started = time.perf_counter()
    model = payload.selected_model
    model_version = default_model_version(model)
    try:
        courses, candidates, prerequisites = _normalize_courses(payload)
        learner, filter_profile, current_skill_ids = _normalize_profile(payload)
        filter_result = filter_candidates(
            candidates,
            filter_profile,
            prerequisites,
            dataset_version_id=payload.dataset_version_id,
            fallback_limit=payload.top_k,
        )
    except Exception:
        logger.exception("Recommendation request normalization or filtering failed")
        return failure_fallback(
            payload,
            started,
            reason="recommendation_input_or_filter_failed",
        )

    try:
        if model == "M0":
            baseline = _get_m0_baseline(payload.dataset_version_id, courses)
            ranked = baseline.rank(
                learner,
                top_k=payload.top_k,
                candidate_filter_result=filter_result,
            )
            ranked_items = ranked_items_from_m0(
                ranked,
                dataset_version_id=payload.dataset_version_id,
            )
            model_version = M0_MODEL_VERSION
            score_scale: Literal["0-1", "0-100"] = "0-1"
            components_by_course = {
                item.course.course_id: {"S": item.score, "G": None, "L": None}
                for item in ranked
            }
            skill_roadmap = None
            roadmap_warning = "roadmap_available_only_for_M2"
            model_config_snapshot = {
                "model": model,
                "model_version": model_version,
                "vectorizer_config": VECTORIZER_CONFIG,
            }
            ranker_fallback_reason = next(
                (item.fallback_reason for item in ranked if item.fallback_reason),
                filter_result.fallback_reason,
            )
        elif model == "M1":
            ranker = _get_m1_ranker()
            result = ranker.rank(
                dataset_version_id=payload.dataset_version_id,
                courses=courses,
                profile=learner,
                top_k=payload.top_k,
                candidate_filter_result=filter_result,
            )
            ranked_items = ranked_items_from_m1(result, courses)
            model_version = result.model_version
            score_scale = "0-1"
            components_by_course = {
                item.course_id: {"S": item.score, "G": None, "L": None}
                for item in result.ranked_courses
            }
            skill_roadmap = None
            roadmap_warning = "roadmap_available_only_for_M2"
            model_config_snapshot = {
                "model": model,
                "model_version": model_version,
                "embedding_model": ranker.model_name,
                "embedding_revision": ranker.model_revision,
                "batch_size": ranker.batch_size,
            }
            ranker_fallback_reason = result.fallback_reason or filter_result.fallback_reason
        else:
            ranker = _cached_m2_ranker()
            result = ranker.rank(
                dataset_version_id=payload.dataset_version_id,
                courses=courses,
                profile=learner,
                target_skills=(
                    tuple(
                        WeightedTargetSkill(
                            skill_id=skill.skill_id,
                            label=skill.label,
                            weight=skill.weight,
                        )
                        for skill in payload.target_skills
                    )
                    if payload.target_skills is not None
                    else None
                ),
                current_skill_ids=current_skill_ids,
                target_level=payload.profile.target_level,
                skill_prerequisites=payload.skill_prerequisites,
                top_k=payload.top_k,
                candidate_filter_result=filter_result,
            )
            ranked_items = ranked_items_from_m2(result)
            model_version = result.model_version
            score_scale = "0-100"
            components_by_course = {
                item.course.course_id: item.components.as_dict()
                for item in result.ranked_courses
            }
            skill_roadmap = (
                [
                    RoadmapItem(
                        skill_id=step.skill_id,
                        prerequisite_skill_ids=list(step.prerequisite_skill_ids),
                        is_target=step.is_target,
                    )
                    for step in result.skill_roadmap
                ]
                if result.skill_roadmap is not None
                else None
            )
            roadmap_warning = result.roadmap_warning
            ranker_fallback_reason = (
                result.semantic_fallback_reason or filter_result.fallback_reason
            )
            model_config_snapshot = {
                "model": model,
                "model_version": model_version,
                "formula": "100*(S*wS+G*wG+L*wL)",
                "weights": {
                    "S": ranker.weights.semantic,
                    "G": ranker.weights.skill_coverage,
                    "L": ranker.weights.level_fit,
                },
                "embedding_model": ranker.semantic_ranker.model_name,
                "embedding_revision": ranker.semantic_ranker.model_revision,
                "batch_size": ranker.semantic_ranker.batch_size,
            }

        trace = build_recommendation_trace(
            request_id=payload.request_id,
            model_name=model,
            model_version=model_version,
            dataset_version_id=payload.dataset_version_id,
            top_k=payload.top_k,
            learner_profile=learner,
            ranked_items=ranked_items,
            candidate_filter_result=filter_result,
            target_skills=(
                tuple(
                    WeightedTargetSkill(
                        skill_id=skill.skill_id,
                        label=skill.label,
                        weight=skill.weight,
                    )
                    for skill in payload.target_skills
                )
                if payload.target_skills is not None
                else None
            ),
            current_skill_ids=current_skill_ids,
            target_level=payload.profile.target_level,
            skill_prerequisites=payload.skill_prerequisites,
            model_config=model_config_snapshot,
            student_id=payload.student_id,
            learner_key=payload.learner_key,
        )
        trace_items = trace["items"]
        if not isinstance(trace_items, list) or any(
            not isinstance(entry, dict) for entry in trace_items
        ):
            raise ValueError("recommendation trace did not contain an item list")
        courses_by_id = {course.course_id: course for course in courses}
        items = [
            _response_item(
                entry,
                courses_by_id,
                components_by_course,
                score_scale,
                model,
            )
            for entry in trace_items
        ]
        missing_fields = set(filter_result.missing_fields_warning)
        missing_fields.update(_profile_missing_fields(payload))
        warnings: set[str] = set()
        for item in items:
            warnings.update(item.warnings)
            missing_fields.update(item.warnings)
        if roadmap_warning:
            warnings.add(roadmap_warning)
        api_fallback = ranker_fallback_reason is not None
        if ranker_fallback_reason is not None:
            warnings.add(ranker_fallback_reason)
        response = RecommendationResponse(
            status="fallback" if api_fallback else "ok",
            request_id=payload.request_id,
            model=model,
            model_version=model_version,
            dataset_version=payload.dataset_version_id,
            dataset_version_id=payload.dataset_version_id,
            candidate_set_hash=filter_result.candidate_set_hash,
            top_k=payload.top_k,
            items=items,
            skill_roadmap=skill_roadmap,
            roadmap_warning=roadmap_warning,
            missing_fields_warning=sorted(missing_fields),
            warnings=sorted(warnings),
            fallback=api_fallback,
            fallback_reason=ranker_fallback_reason if api_fallback else None,
            processing_time_ms=_elapsed_ms(started),
        )
        response._audit_trace = trace
        return response
    except Exception:
        logger.exception("Recommendation ranking failed; returning eligible fallback")
        return _filtered_fallback(
            payload,
            filter_result,
            courses,
            learner_profile=learner,
            current_skill_ids=current_skill_ids,
            model_version=model_version,
            started=started,
            reason="ranking_failed",
        )


def default_model_version(model: ModelName) -> str:
    m1_version = f"{DEFAULT_MODEL_NAME}@{DEFAULT_MODEL_REVISION}"
    if model == "M0":
        return M0_MODEL_VERSION
    if model == "M1":
        return m1_version
    return f"m2-hybrid-v1-{DEFAULT_M2_WEIGHTS.version_suffix};m1={m1_version}"


def _get_m0_baseline(
    dataset_version_id: str,
    courses: tuple[CourseDocument, ...],
) -> TfidfBaseline:
    catalog_json = json.dumps(
        [
            [
                course.course_id,
                course.title,
                course.description,
                course.skills,
                course.direct_skills,
                course.inferred_skills,
                course.popularity_score,
                course.skill_ids,
                course.level,
                course.prerequisite_skill_ids,
            ]
            for course in courses
        ],
        ensure_ascii=False,
        separators=(",", ":"),
    )
    catalog_hash = hashlib.sha256(catalog_json.encode("utf-8")).hexdigest()
    with _M0_LOCK:
        known_hash = _M0_CATALOG_HASHES.get(dataset_version_id)
        if known_hash is not None and known_hash != catalog_hash:
            raise ValueError(
                "catalog content changed without a new dataset version"
            )
        _M0_CATALOG_HASHES[dataset_version_id] = catalog_hash
        _M0_CATALOG_HASHES.move_to_end(dataset_version_id)
        cached = _M0_BASELINES.get(dataset_version_id)
        if cached is not None:
            if cached[0] != catalog_hash:
                raise ValueError(
                    "catalog content changed without a new dataset version"
                )
            _M0_BASELINES.move_to_end(dataset_version_id)
            return cached[1]

        baseline = TfidfBaseline(courses, dataset_version_id=dataset_version_id)
        _M0_BASELINES[dataset_version_id] = (catalog_hash, baseline)
        while len(_M0_BASELINES) > _M0_CACHE_LIMIT:
            _M0_BASELINES.popitem(last=False)
        while len(_M0_CATALOG_HASHES) > _M0_VERSION_LIMIT:
            expired_version, _ = _M0_CATALOG_HASHES.popitem(last=False)
            _M0_BASELINES.pop(expired_version, None)
        return baseline


def _normalize_courses(
    payload: RecommendationRequest,
) -> tuple[
    tuple[CourseDocument, ...],
    tuple[CourseCandidate, ...],
    dict[str, list[str] | None],
]:
    documents: list[CourseDocument] = []
    candidates: list[CourseCandidate] = []
    course_ids = [course.course_id for course in payload.courses]
    if len(course_ids) != len(set(course_ids)):
        raise ValueError("course_id values must be unique")

    prerequisites = (
        payload.course_prerequisites
        if payload.course_prerequisites is not None
        else {
            course.course_id: course.prerequisite_course_ids
            for course in payload.courses
        }
    )
    for course in payload.courses:
        skills = _terms(course.skills)
        direct_skills = _terms(course.direct_skills)
        inferred_skills = _terms(course.inferred_skills)
        skill_ids = course.skill_ids
        if skill_ids is not None:
            skill_ids = tuple(skill_ids)
        if (
            skill_ids is None
            and course.direct_skills is not None
            and course.inferred_skills is not None
        ):
            direct_ids = _skill_ids(course.direct_skills)
            inferred_ids = _skill_ids(course.inferred_skills)
            if direct_ids is not None and inferred_ids is not None:
                skill_ids = tuple(sorted(set(direct_ids) | set(inferred_ids)))
        documents.append(
            CourseDocument(
                course_id=course.course_id,
                title=course.title,
                description=course.description,
                skills=skills,
                direct_skills=direct_skills,
                inferred_skills=inferred_skills,
                popularity_score=course.popularity_score,
                skill_ids=skill_ids,
                level=course.level,
                prerequisite_skill_ids=(
                    tuple(course.prerequisite_skill_ids)
                    if course.prerequisite_skill_ids is not None
                    else None
                ),
            )
        )
        approval_status = course.approval_status
        if course.quality_status is None:
            approval_status = None
        elif course.quality_status != "approved_candidate":
            approval_status = "rejected"
        candidates.append(
            CourseCandidate(
                course_id=course.course_id,
                approval_status=approval_status,
                offer_type=course.offer_type,
                price_amount=course.price_amount,
                price_currency=course.price_currency,
                duration_minutes=course.duration_minutes,
                required_hours_per_week=course.required_hours_per_week,
                popularity_score=course.popularity_score,
            )
        )
    return tuple(documents), tuple(candidates), prerequisites


def _normalize_profile(
    payload: RecommendationRequest,
) -> tuple[LearnerProfile, StudentProfile, tuple[str, ...] | None]:
    profile = payload.profile
    constraints = payload.constraints
    goals = _terms(profile.goals)
    current_skills = _terms(profile.current_skills)
    if profile.current_skill_ids is not None:
        current_skill_ids: tuple[str, ...] | None = tuple(profile.current_skill_ids)
    elif profile.current_skills is None:
        current_skill_ids = None
    else:
        current_skill_ids = _skill_ids(profile.current_skills)

    learner_key = payload.learner_key or "online-student"
    learner = LearnerProfile(
        learner_key=learner_key,
        goals=goals,
        current_skills=current_skills,
        target_text=profile.target_level,
    )
    filter_profile = StudentProfile(
        goals=goals if profile.goals is not None else None,
        current_skills=current_skills if profile.current_skills is not None else None,
        target_level=profile.target_level,
        allowed_offer_types=(
            tuple(constraints.allowed_offer_types)
            if constraints.allowed_offer_types is not None
            else None
        ),
        purchased_course_ids=(
            tuple(constraints.purchased_course_ids)
            if constraints.purchased_course_ids is not None
            else None
        ),
        enrolled_course_ids=(
            tuple(constraints.enrolled_course_ids)
            if constraints.enrolled_course_ids is not None
            else None
        ),
        completed_course_ids=(
            tuple(constraints.completed_course_ids)
            if constraints.completed_course_ids is not None
            else None
        ),
        exclude_course_ids=(
            tuple(constraints.exclude_course_ids)
            if constraints.exclude_course_ids is not None
            else None
        ),
        exclude_enrolled_or_completed=constraints.exclude_enrolled_or_completed,
        max_budget_amount=constraints.max_budget_amount,
        budget_currency=constraints.currency,
        available_hours_per_week=constraints.available_hours_per_week,
    )
    return learner, filter_profile, current_skill_ids


def _terms(values: object) -> tuple[str, ...]:
    if values is None:
        return ()
    if isinstance(values, list):
        normalized = [
            value.model_dump(exclude_none=True) if isinstance(value, BaseModel) else value
            for value in values
        ]
        return terms_from_value(normalized, field_name="recommendation_input")
    return terms_from_value(values, field_name="recommendation_input")


def _skill_ids(values: object) -> tuple[str, ...] | None:
    if values is None:
        return None
    if not isinstance(values, list):
        raise ValueError("skill values must be a list or null")
    ids: list[str] = []
    for value in values:
        if isinstance(value, str):
            return None
        if not isinstance(value, SkillInput) or not value.skill_id:
            return None
        ids.append(value.skill_id)
    return tuple(sorted(set(ids)))


def _response_item(
    raw: dict[str, object],
    courses_by_id: Mapping[str, CourseDocument],
    components_by_course: Mapping[str, dict[str, float | None]],
    score_scale: Literal["0-1", "0-100"],
    model: ModelName,
) -> RecommendationItem:
    course_id = raw.get("course_id")
    if not isinstance(course_id, str) or course_id not in courses_by_id:
        raise ValueError("ranked course was not found in the supplied catalog")
    course = courses_by_id[course_id]
    score = raw.get("score")
    if score is not None and (
        isinstance(score, bool)
        or not isinstance(score, (int, float))
        or not math.isfinite(score)
    ):
        raise ValueError("ranker returned an invalid score")
    explanation = raw.get("explanation")
    if not isinstance(explanation, dict):
        raise ValueError("ranker returned an invalid explanation")
    explanation_data = explanation
    claims = explanation_data.get("claims")
    if not isinstance(claims, list) or any(
        not isinstance(claim, dict) or not isinstance(claim.get("text"), str)
        for claim in claims
    ):
        raise ValueError("ranker returned invalid explanation claims")
    reasons = [claim["text"] for claim in claims]
    if not reasons:
        reasons = [_ranking_reason(model)]
    missing = explanation_data.get("missing_fields_to_confirm")
    if not isinstance(missing, list) or any(
        not isinstance(value, str) for value in missing
    ):
        raise ValueError("ranker returned invalid missing-field warnings")
    rank = raw.get("rank")
    if isinstance(rank, bool) or not isinstance(rank, int):
        raise ValueError("ranker returned an invalid rank")
    score_components = components_by_course.get(course_id)
    if (
        not isinstance(score_components, dict)
        or set(score_components) != {"S", "G", "L"}
        or any(
            value is not None
            and (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
            )
            for value in score_components.values()
        )
    ):
        raise ValueError("ranker returned invalid score components")
    return RecommendationItem(
        course_id=course_id,
        title=course.title,
        rank=rank,
        score=float(score) if score is not None else None,
        total_score=float(score) if score is not None else None,
        score_scale=score_scale,
        score_components=score_components,
        prerequisite_skill_ids=(
            list(course.prerequisite_skill_ids)
            if course.prerequisite_skill_ids is not None
            else None
        ),
        reasons=reasons,
        warnings=sorted(set(missing)),
        explanation=explanation_data,
    )


def _filtered_fallback(
    payload: RecommendationRequest,
    filter_result: CandidateFilterResult,
    courses: tuple[CourseDocument, ...],
    *,
    learner_profile: LearnerProfile,
    current_skill_ids: tuple[str, ...] | None,
    model_version: str,
    started: float,
    reason: str,
) -> RecommendationResponse:
    courses_by_id = {course.course_id: course for course in courses}
    fallback_candidates = filter_result.fallback_candidates[: payload.top_k]
    items = [
        RecommendationItem(
            course_id=candidate.course_id,
            title=courses_by_id[candidate.course_id].title,
            rank=rank,
            score=None,
            total_score=None,
            score_scale="0-100" if payload.selected_model == "M2" else "0-1",
            score_components={"S": None, "G": None, "L": None},
            prerequisite_skill_ids=(
                list(courses_by_id[candidate.course_id].prerequisite_skill_ids)
                if courses_by_id[candidate.course_id].prerequisite_skill_ids is not None
                else None
            ),
            reasons=["Không thể xếp hạng; chỉ trả về khóa đã qua bộ lọc an toàn."],
            warnings=["recommendation_ranking_failed"],
            explanation={
                "claims": [],
                "missing_fields_to_confirm": ["recommendation_ranking_failed"],
            },
        )
        for rank, candidate in enumerate(fallback_candidates, start=1)
    ]
    audit_trace = None
    try:
        fallback_evidence = tuple(
            RankedItemEvidence(
                course=courses_by_id[candidate.course_id],
                rank=rank,
                score=None,
                score_scale="0-100" if payload.selected_model == "M2" else "0-1",
                ranking_method="popularity_fallback",
                dataset_version_id=payload.dataset_version_id,
                model_version=model_version,
                score_components={"S": None, "G": None, "L": None},
                fallback_reason=reason,
            )
            for rank, candidate in enumerate(fallback_candidates, start=1)
        )
        audit_trace = build_recommendation_trace(
            request_id=payload.request_id,
            model_name=payload.selected_model,
            model_version=model_version,
            dataset_version_id=payload.dataset_version_id,
            top_k=payload.top_k,
            learner_profile=learner_profile,
            ranked_items=fallback_evidence,
            candidate_filter_result=filter_result,
            target_skills=(
                tuple(
                    WeightedTargetSkill(
                        skill_id=skill.skill_id,
                        label=skill.label,
                        weight=skill.weight,
                    )
                    for skill in payload.target_skills
                )
                if payload.target_skills is not None
                else None
            ),
            current_skill_ids=current_skill_ids,
            target_level=payload.profile.target_level,
            skill_prerequisites=payload.skill_prerequisites,
            model_config={
                "model": payload.selected_model,
                "model_version": model_version,
                "fallback_reason": reason,
            },
            student_id=payload.student_id,
            learner_key=payload.learner_key,
        )
    except Exception:
        logger.exception("Unable to build a trace for the safe ranking fallback")
    if audit_trace is not None:
        raw_items = audit_trace.get("items")
        if isinstance(raw_items, list) and all(
            isinstance(entry, dict) for entry in raw_items
        ):
            fallback_components = {
                candidate.course_id: {"S": None, "G": None, "L": None}
                for candidate in fallback_candidates
            }
            items = [
                _response_item(
                    entry,
                    courses_by_id,
                    fallback_components,
                    "0-100" if payload.selected_model == "M2" else "0-1",
                    payload.selected_model,
                )
                for entry in raw_items
            ]

    response = RecommendationResponse(
        status="fallback",
        request_id=payload.request_id,
        model=payload.selected_model,
        model_version=model_version,
        dataset_version=payload.dataset_version_id,
        dataset_version_id=payload.dataset_version_id,
        candidate_set_hash=filter_result.candidate_set_hash,
        top_k=payload.top_k,
        items=items,
        skill_roadmap=None,
        roadmap_warning="roadmap_unavailable_during_fallback",
        missing_fields_warning=sorted(
            set(filter_result.missing_fields_warning)
            | _profile_missing_fields(payload)
            | {warning for item in items for warning in item.warnings}
        ),
        warnings=sorted(
            {"recommendation_ranking_failed"}
            | {warning for item in items for warning in item.warnings}
        ),
        fallback=True,
        fallback_reason=reason,
        processing_time_ms=_elapsed_ms(started),
        trace_persisted=False if audit_trace is None else None,
    )
    response._audit_trace = audit_trace
    return response


def failure_fallback(
    payload: RecommendationRequest,
    started: float,
    *,
    reason: str,
) -> RecommendationResponse:
    return RecommendationResponse(
        status="fallback",
        request_id=payload.request_id,
        model=payload.selected_model,
        model_version=default_model_version(payload.selected_model),
        dataset_version=payload.dataset_version_id,
        dataset_version_id=payload.dataset_version_id,
        candidate_set_hash=None,
        top_k=payload.top_k,
        items=[],
        skill_roadmap=None,
        roadmap_warning="roadmap_unavailable_without_verified_candidates",
        missing_fields_warning=sorted(_profile_missing_fields(payload)),
        warnings=[reason, "no_results_returned_to_preserve_candidate_safety"],
        fallback=True,
        fallback_reason=reason,
        processing_time_ms=_elapsed_ms(started),
    )


def _profile_missing_fields(payload: RecommendationRequest) -> set[str]:
    missing: set[str] = set()
    if payload.profile.goals is None:
        missing.add("profile.goals")
    if payload.profile.current_skills is None and payload.profile.current_skill_ids is None:
        missing.add("profile.current_skills")
    elif (
        payload.profile.current_skill_ids is None
        and _skill_ids(payload.profile.current_skills) is None
    ):
        missing.add("profile.current_skill_ids")
    if payload.profile.target_level is None:
        missing.add("profile.target_level")
    missing.update(
        f"courses.{course.course_id}.quality_status"
        for course in payload.courses
        if course.quality_status is None
    )
    if payload.selected_model == "M2" and payload.target_skills is None:
        missing.add("profile.target_skills")
    return missing


def _ranking_reason(model: ModelName) -> str:
    if model == "M0":
        return "Xếp hạng theo độ tương đồng cosine của TF-IDF."
    if model == "M1":
        return "Xếp hạng theo độ tương đồng cosine của embedding ngữ nghĩa."
    return "Xếp hạng theo điểm kết hợp S (ngữ nghĩa), G (phủ kỹ năng), L (cấp độ)."


def _elapsed_ms(started: float) -> float:
    return round((time.perf_counter() - started) * 1000, 3)
