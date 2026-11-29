"""HTTP contract for the internal recommendation endpoint."""

from typing import Literal

from pydantic import BaseModel, Field, model_validator


class RecommendationCourse(BaseModel):
    course_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    description: str | None = None
    skills: list[str] = Field(default_factory=list)
    skill_ids: list[str] | None = None
    level: str | None = None
    approval_status: str | None = None
    offer_type: str | None = None
    price_amount: float | None = Field(default=None, ge=0)
    price_currency: str | None = None
    required_hours_per_week: float | None = Field(default=None, ge=0)
    duration_minutes: int | None = Field(default=None, ge=0)
    popularity_score: float | None = Field(default=None, ge=0)


class RecommendationRankRequest(BaseModel):
    request_id: str = Field(min_length=1, max_length=100)
    dataset_version: str = Field(min_length=1, max_length=200)
    model_version: Literal["M0", "M1", "M2"]
    top_k: int = Field(default=5, ge=1, le=100)
    learner_key: str = Field(min_length=1, max_length=200)
    goals: list[str] | None = None
    current_skills: list[str] | None = None
    target_text: str | None = None
    current_skill_ids: list[str] | None = None
    target_skill_ids: list[dict] | None = None
    target_level: str | None = None
    courses: list[RecommendationCourse] = Field(min_length=1)
    max_budget_amount: float | None = Field(default=None, ge=0)
    budget_currency: str | None = None
    available_hours_per_week: float | None = Field(default=None, ge=0)
    purchased_course_ids: list[str] | None = None
    enrolled_course_ids: list[str] | None = None
    completed_course_ids: list[str] | None = None
    allowed_offer_types: list[str] | None = None
    course_prerequisites: dict[str, list[str] | None]
    skill_prerequisites: dict[str, list[str] | None] | None = None

    @model_validator(mode="after")
    def validate_course_ids(self):
        ids = [course.course_id for course in self.courses]
        if len(ids) != len(set(ids)):
            raise ValueError("course IDs must be unique")
        return self
