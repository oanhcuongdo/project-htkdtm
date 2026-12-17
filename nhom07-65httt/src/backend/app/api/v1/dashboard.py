"""Dashboard & Learning Streak API endpoints."""

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import RedisCache
from app.dependencies.auth import get_current_user
from app.dependencies.db import get_db
from app.models.chat import ChatMessage, ChatSession
from app.models.course_content import Quiz, QuizAttempt
from app.models.course_material import CourseMaterial
from app.models.enrollment import Enrollment
from app.models.essay import EssaySubmission
from app.models.flashcard import Flashcard
from app.models.lesson_progress import LessonProgress
from app.models.material_progress import MaterialProgress
from app.models.social_chat import SocialChatMember
from app.models.user import User
from app.repositories.enrollment_repo import EnrollmentRepository
from app.schemas.dashboard import (
    DashboardActivity,
    DashboardCourseProgress,
    DashboardResponse,
    DashboardStats,
    StreakDayStatus,
    StreakLeaderboardEntry,
    StreakLeaderboardResponse,
    StreakMilestone,
)

router = APIRouter(tags=["dashboard"])

VN_TZ = timezone(timedelta(hours=7))
VN_WEEKDAY_LABELS = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]
STREAK_MILESTONES = [
    (3, "Khởi đầu bền bỉ"),
    (7, "Tuần lễ rực lửa"),
    (14, "Thói quen vững vàng"),
    (30, "Chiến binh kiên trì"),
]


def to_vn_date(dt: datetime | None) -> date | None:
    """Convert a naive-UTC or timezone-aware datetime to Vietnam local date (UTC+7)."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(VN_TZ).date()


def compute_streak_metrics(
    activity_timestamps: list[datetime],
    today_vn: date | None = None,
) -> dict:
    """Compute current streak, longest streak, weekly activity count, and 7-day calendar in UTC+7."""
    today = today_vn or datetime.now(VN_TZ).date()
    seven_days_ago = today - timedelta(days=6)

    day_counts: dict[date, int] = defaultdict(int)
    for ts in activity_timestamps:
        d = to_vn_date(ts)
        if d is not None and d <= today:
            day_counts[d] += 1

    active_dates = set(day_counts.keys())
    active_today = today in active_dates
    today_count = day_counts.get(today, 0)

    # Current streak: counts backwards from today (or yesterday if not active yet today)
    current_streak = 0
    cursor = today if active_today else (today - timedelta(days=1))
    if cursor in active_dates:
        while cursor in active_dates:
            current_streak += 1
            cursor -= timedelta(days=1)

    # Longest streak across observed dates
    longest_streak = 0
    if active_dates:
        sorted_dates = sorted(active_dates)
        run = 1
        longest_streak = 1
        for i in range(1, len(sorted_dates)):
            if sorted_dates[i] == sorted_dates[i - 1] + timedelta(days=1):
                run += 1
                if run > longest_streak:
                    longest_streak = run
            else:
                run = 1

    weekly_activities = sum(
        cnt for d, cnt in day_counts.items() if seven_days_ago <= d <= today
    )

    week_days = [
        StreakDayStatus(
            date=(seven_days_ago + timedelta(days=offset)).isoformat(),
            label=VN_WEEKDAY_LABELS[(seven_days_ago + timedelta(days=offset)).weekday()],
            active=(seven_days_ago + timedelta(days=offset)) in active_dates,
            is_today=(seven_days_ago + timedelta(days=offset)) == today,
        )
        for offset in range(7)
    ]

    best_for_badge = max(current_streak, longest_streak)
    milestones = [
        StreakMilestone(
            days=target,
            title=title,
            unlocked=best_for_badge >= target,
            progress_percent=min(100, int(round((best_for_badge / target) * 100))),
        )
        for target, title in STREAK_MILESTONES
    ]

    return {
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "active_today": active_today,
        "today_count": today_count,
        "weekly_activities": weekly_activities,
        "week_days": week_days,
        "milestones": milestones,
    }


async def _collect_student_activity_map(
    db: AsyncSession,
    student_ids: list[UUID],
    lookback_days: int = 90,
) -> dict[UUID, list[datetime]]:
    """Collect real learning activity timestamps for the given student IDs."""
    activity_map: dict[UUID, list[datetime]] = {uid: [] for uid in student_ids}
    if not student_ids:
        return activity_map

    cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=lookback_days)

    # 1. Lesson progress
    lp_rows = await db.execute(
        select(Enrollment.student_id, func.coalesce(LessonProgress.completed_at, LessonProgress.updated_at))
        .join(Enrollment, Enrollment.id == LessonProgress.enrollment_id)
        .where(
            Enrollment.student_id.in_(student_ids),
            func.coalesce(LessonProgress.completed_at, LessonProgress.updated_at) >= cutoff,
        )
    )
    for uid, ts in lp_rows.all():
        if ts:
            activity_map[uid].append(ts)

    # 2. Material progress
    mp_rows = await db.execute(
        select(Enrollment.student_id, func.coalesce(MaterialProgress.completed_at, MaterialProgress.updated_at))
        .join(Enrollment, Enrollment.id == MaterialProgress.enrollment_id)
        .where(
            Enrollment.student_id.in_(student_ids),
            MaterialProgress.completion_percent > 0,
            func.coalesce(MaterialProgress.completed_at, MaterialProgress.updated_at) >= cutoff,
        )
    )
    for uid, ts in mp_rows.all():
        if ts:
            activity_map[uid].append(ts)

    # 3. Quiz attempts
    qa_rows = await db.execute(
        select(Enrollment.student_id, func.coalesce(QuizAttempt.completed_at, QuizAttempt.started_at))
        .join(Enrollment, Enrollment.id == QuizAttempt.enrollment_id)
        .where(
            Enrollment.student_id.in_(student_ids),
            func.coalesce(QuizAttempt.completed_at, QuizAttempt.started_at) >= cutoff,
        )
    )
    for uid, ts in qa_rows.all():
        if ts:
            activity_map[uid].append(ts)

    # 4. Essay submissions
    es_rows = await db.execute(
        select(EssaySubmission.user_id, EssaySubmission.submitted_at)
        .where(
            EssaySubmission.user_id.in_(student_ids),
            EssaySubmission.submitted_at >= cutoff,
        )
    )
    for uid, ts in es_rows.all():
        if ts:
            activity_map[uid].append(ts)

    # 5. Flashcards created/practiced
    fc_rows = await db.execute(
        select(Flashcard.user_id, Flashcard.created_at)
        .where(
            Flashcard.user_id.in_(student_ids),
            Flashcard.created_at >= cutoff,
        )
    )
    for uid, ts in fc_rows.all():
        if ts:
            activity_map[uid].append(ts)

    # 6. AI Tutor chat messages sent by student
    cm_rows = await db.execute(
        select(ChatSession.user_id, ChatMessage.created_at)
        .join(ChatSession, ChatSession.id == ChatMessage.session_id)
        .where(
            ChatSession.user_id.in_(student_ids),
            ChatMessage.role == "user",
            ChatMessage.created_at >= cutoff,
        )
    )
    for uid, ts in cm_rows.all():
        if ts:
            activity_map[uid].append(ts)

    return activity_map


@router.get("/my-dashboard", response_model=DashboardResponse)
async def get_my_dashboard(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DashboardResponse:
    """Get student dashboard data with enrollments, stats, and recent activity."""
    redis_cache = RedisCache()
    dash_cache_key = f"cache:my_dashboard:{current_user.id}"
    cached_dash = await redis_cache.get(dash_cache_key)
    if cached_dash:
        return DashboardResponse(**cached_dash)

    enrollment_repo = EnrollmentRepository(db)

    enrollments = await enrollment_repo.list_by_student(current_user.id, status=None)

    # Batch-fetch material, lesson, and completion counts to avoid N+1 SQL round-trips
    course_ids = [e.course_id for e in enrollments if e.course_id]
    enrollment_ids = [e.id for e in enrollments]

    mat_counts: dict[UUID, int] = {}
    lesson_counts: dict[UUID, int] = {}
    completed_mat_counts: dict[UUID, int] = {}
    completed_lesson_counts: dict[UUID, int] = {}

    if course_ids:
        from app.models.course_content import Lesson, Section

        mc_rows = await db.execute(
            select(CourseMaterial.course_id, func.count(CourseMaterial.id))
            .where(CourseMaterial.course_id.in_(course_ids))
            .group_by(CourseMaterial.course_id)
        )
        mat_counts = dict(mc_rows.all())

        lc_rows = await db.execute(
            select(Section.course_id, func.count(Lesson.id))
            .join(Lesson, Lesson.section_id == Section.id)
            .where(Section.course_id.in_(course_ids))
            .group_by(Section.course_id)
        )
        lesson_counts = dict(lc_rows.all())

    if enrollment_ids:
        cm_rows = await db.execute(
            select(MaterialProgress.enrollment_id, func.count(MaterialProgress.id))
            .where(
                MaterialProgress.enrollment_id.in_(enrollment_ids),
                MaterialProgress.completed_at.is_not(None),
            )
            .group_by(MaterialProgress.enrollment_id)
        )
        completed_mat_counts = dict(cm_rows.all())

        cl_rows = await db.execute(
            select(LessonProgress.enrollment_id, func.count(LessonProgress.id))
            .where(
                LessonProgress.enrollment_id.in_(enrollment_ids),
                LessonProgress.completed.is_(True),
            )
            .group_by(LessonProgress.enrollment_id)
        )
        completed_lesson_counts = dict(cl_rows.all())

    courses = []
    total_materials = 0
    total_completed = 0
    total_progress = 0.0

    for enrollment in enrollments:
        course = enrollment.course
        total_mat = mat_counts.get(enrollment.course_id, 0) if course else 0
        completed_mat = completed_mat_counts.get(enrollment.id, 0)
        total_lessons = lesson_counts.get(enrollment.course_id, 0) if course else 0
        completed_lessons = completed_lesson_counts.get(enrollment.id, 0)
        if total_lessons > 0:
            completion_pct = round(min(100.0, (completed_lessons / total_lessons) * 100.0), 1)
        elif total_mat > 0:
            completion_pct = round(min(100.0, (completed_mat / total_mat) * 100.0), 1)
        else:
            completion_pct = 0.0

        courses.append(
            DashboardCourseProgress(
                id=enrollment.id,
                course_id=enrollment.course_id,
                course_title=course.title if course else "Unknown Course",
                course_thumbnail=course.thumbnail_url if course else None,
                lecturer_name=course.lecturer.full_name if course and course.lecturer else None,
                enrolled_at=enrollment.enrolled_at,
                completion_percent=completion_pct,
                total_materials=total_lessons if total_lessons > 0 else total_mat,
                completed_materials=completed_lessons if total_lessons > 0 else completed_mat,
            )
        )

        total_materials += total_lessons if total_lessons > 0 else total_mat
        total_completed += completed_lessons if total_lessons > 0 else completed_mat
        total_progress += completion_pct

    num_courses = len(courses) if courses else 1
    avg_progress = total_progress / num_courses if courses else 0.0

    # Collect student activities for recent feed
    activities: list[DashboardActivity] = []

    if enrollment_ids:
        quiz_res = await db.execute(
            select(QuizAttempt, Quiz)
            .join(Quiz, Quiz.id == QuizAttempt.quiz_id)
            .where(QuizAttempt.enrollment_id.in_(enrollment_ids))
            .order_by(QuizAttempt.started_at.desc())
            .limit(10)
        )
        for attempt, quiz in quiz_res.all():
            activities.append(
                DashboardActivity(
                    id=attempt.id,
                    activity_type="quiz",
                    title=f"Làm trắc nghiệm: {quiz.title}",
                    score=int(attempt.score) if attempt.score is not None else None,
                    created_at=attempt.completed_at or attempt.started_at,
                )
            )

        prog_res = await db.execute(
            select(MaterialProgress, CourseMaterial)
            .join(CourseMaterial, CourseMaterial.id == MaterialProgress.material_id)
            .where(
                MaterialProgress.enrollment_id.in_(enrollment_ids),
                MaterialProgress.completion_percent > 0,
            )
            .order_by(MaterialProgress.updated_at.desc())
            .limit(10)
        )
        for prog, mat in prog_res.all():
            activities.append(
                DashboardActivity(
                    id=prog.id,
                    activity_type="lesson",
                    title=f"Học bài: {mat.file_name or 'Bài học'}",
                    score=None,
                    created_at=prog.completed_at or prog.updated_at or prog.created_at,
                )
            )

        for enrollment in enrollments:
            if enrollment.course:
                activities.append(
                    DashboardActivity(
                        id=enrollment.id,
                        activity_type="course",
                        title=f"Tham gia khóa học: {enrollment.course.title}",
                        score=None,
                        created_at=enrollment.enrolled_at,
                    )
                )

    activities.sort(key=lambda a: a.created_at, reverse=True)
    recent_activity = activities[:10]

    # Compute real UTC+7 learning streak consistently with /streak-leaderboard
    activity_map = await _collect_student_activity_map(db, [current_user.id], lookback_days=90)
    streak_info = compute_streak_metrics(activity_map.get(current_user.id, []))

    today_count = streak_info["today_count"]
    if today_count >= 2:
        daily_goal_percent = 100
    elif today_count == 1:
        daily_goal_percent = 50
    else:
        daily_goal_percent = 0

    stats = DashboardStats(
        total_enrolled=len(enrollments),
        total_materials=total_materials,
        total_completed=total_completed,
        avg_progress=round(avg_progress, 1),
        streak_days=streak_info["current_streak"],
        daily_goal_percent=daily_goal_percent,
    )

    response = DashboardResponse(
        courses=courses,
        stats=stats,
        recent_activity=recent_activity,
    )
    await redis_cache.set(dash_cache_key, response.model_dump(mode="json"), ttl=15)
    return response


@router.get("/streak-leaderboard", response_model=StreakLeaderboardResponse)
async def get_streak_leaderboard(
    scope: str = Query(default="global", pattern="^(global|friends)$"),
    limit: int = Query(default=20, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StreakLeaderboardResponse:
    """Return personal UTC+7 learning streak, 7-day calendar, milestones, and student leaderboard."""
    redis_cache = RedisCache()
    cache_key = f"streak_lb:{scope}:{current_user.id}:{limit}"
    cached = await redis_cache.get(cache_key)
    if cached:
        return StreakLeaderboardResponse(**cached)

    # Select eligible students (student role only; exclude admin & lecturer)
    if scope == "friends":
        my_rooms_subq = (
            select(SocialChatMember.room_id)
            .where(SocialChatMember.user_id == current_user.id)
            .subquery()
        )
        friend_ids_res = await db.execute(
            select(SocialChatMember.user_id)
            .where(SocialChatMember.room_id.in_(select(my_rooms_subq.c.room_id)))
            .distinct()
        )
        friend_ids = {row[0] for row in friend_ids_res.all()}
        friend_ids.add(current_user.id)
        users_res = await db.execute(
            select(User).where(
                User.id.in_(friend_ids),
                User.role == "student",
                User.is_active.is_(True),
            )
        )
    else:
        users_res = await db.execute(
            select(User).where(
                User.role == "student",
                User.is_active.is_(True),
            )
        )

    students = list(users_res.scalars().all())
    # Ensure current user is always included even if viewing as non-student or inactive edge case
    if not any(u.id == current_user.id for u in students):
        students.append(current_user)

    student_ids = [u.id for u in students]
    activity_map = await _collect_student_activity_map(db, student_ids, lookback_days=90)

    today_vn = datetime.now(VN_TZ).date()
    computed: list[tuple[User, dict]] = []
    for student in students:
        metrics = compute_streak_metrics(activity_map.get(student.id, []), today_vn=today_vn)
        computed.append((student, metrics))

    # Sort descending by (current_streak, weekly_activities, longest_streak, full_name asc)
    computed.sort(
        key=lambda item: (
            -item[1]["current_streak"],
            -item[1]["weekly_activities"],
            -item[1]["longest_streak"],
            (item[0].full_name or "").lower(),
        )
    )

    entries: list[StreakLeaderboardEntry] = []
    me_entry: StreakLeaderboardEntry | None = None
    me_metrics: dict | None = None

    for idx, (student, metrics) in enumerate(computed, start=1):
        is_me = student.id == current_user.id
        entry = StreakLeaderboardEntry(
            rank=idx,
            user_id=student.id,
            full_name=student.full_name or "Học viên",
            avatar_url=student.avatar_url,
            current_streak=metrics["current_streak"],
            longest_streak=metrics["longest_streak"],
            weekly_activities=metrics["weekly_activities"],
            active_today=metrics["active_today"],
            is_current_user=is_me,
        )
        entries.append(entry)
        if is_me:
            me_entry = entry
            me_metrics = metrics

    assert me_entry is not None and me_metrics is not None

    response = StreakLeaderboardResponse(
        scope=scope,
        total_students=len(entries),
        me=me_entry,
        week_days=me_metrics["week_days"],
        milestones=me_metrics["milestones"],
        leaderboard=entries[:limit],
    )
    await redis_cache.set(cache_key, response.model_dump(mode="json"), ttl=60)
    return response
