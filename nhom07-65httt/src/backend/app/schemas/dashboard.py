from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class DashboardCourseProgress(BaseModel):
    id: UUID
    course_id: UUID
    course_title: str
    course_thumbnail: str | None
    lecturer_name: str | None
    enrolled_at: datetime
    completion_percent: float
    total_materials: int
    completed_materials: int

    model_config = ConfigDict(from_attributes=True)


class DashboardStats(BaseModel):
    total_enrolled: int
    total_materials: int
    total_completed: int
    avg_progress: float
    streak_days: int = 1
    daily_goal_percent: int = 50


class DashboardActivity(BaseModel):
    id: UUID
    activity_type: str
    title: str
    score: int | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DashboardResponse(BaseModel):
    courses: list[DashboardCourseProgress]
    stats: DashboardStats
    recent_activity: list[DashboardActivity]


class StreakDayStatus(BaseModel):
    date: str
    label: str
    active: bool
    is_today: bool


class StreakMilestone(BaseModel):
    days: int
    title: str
    unlocked: bool
    progress_percent: int


class StreakLeaderboardEntry(BaseModel):
    rank: int
    user_id: UUID
    full_name: str
    avatar_url: str | None = None
    current_streak: int
    longest_streak: int
    weekly_activities: int
    active_today: bool
    is_current_user: bool = False


class StreakLeaderboardResponse(BaseModel):
    scope: str
    total_students: int
    me: StreakLeaderboardEntry
    week_days: list[StreakDayStatus]
    milestones: list[StreakMilestone]
    leaderboard: list[StreakLeaderboardEntry]