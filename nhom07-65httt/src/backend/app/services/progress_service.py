"""Progress service."""

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import func, select

from app.models.course_content import Lesson, Quiz, QuizAttempt, Section
from app.models.material_progress import MaterialProgress
from app.repositories.course_material_repo import CourseMaterialRepository
from app.repositories.enrollment_repo import EnrollmentRepository
from app.repositories.progress_repo import ProgressRepository


class ProgressService:
    COMPLETION_THRESHOLD = 80
    FINAL_QUIZ_PASS_SCORE = 70.0

    def __init__(
        self,
        progress_repo: ProgressRepository,
        material_repo: CourseMaterialRepository,
        enrollment_repo: EnrollmentRepository
    ):
        self.progress_repo = progress_repo
        self.material_repo = material_repo
        self.enrollment_repo = enrollment_repo

    async def update_material_progress(
        self,
        enrollment_id: UUID,
        material_id: UUID,
        completion_percent: int,
        last_position: dict | None = None
    ) -> MaterialProgress:
        return await self.progress_repo.update_progress(
            enrollment_id=enrollment_id,
            material_id=material_id,
            completion_percent=completion_percent,
            last_position=last_position
        )

    async def get_enrollment_progress(self, enrollment_id: UUID) -> list[MaterialProgress]:
        return await self.progress_repo.get_enrollment_progress(enrollment_id)

    async def get_material_progress(self, enrollment_id: UUID, material_id: UUID) -> MaterialProgress | None:
        return await self.progress_repo.get_material_progress(enrollment_id, material_id)

    async def get_course_completion_percent(
        self,
        enrollment_id: UUID,
        total_lessons: int = 0,
        completed_lessons: int = 0,
    ) -> float:
        enrollment = await self.enrollment_repo.get_by_id(enrollment_id)
        if not enrollment:
            return 0.0

        total_materials = await self.material_repo.count_by_course(enrollment.course_id)
        completed_materials = await self.progress_repo.count_completed(enrollment_id)

        total = total_materials + total_lessons
        if total == 0:
            return 0.0

        completed = completed_materials + completed_lessons
        percent = round((completed / total) * 100, 1)

        # Persist updated percentage back to enrollment
        enrollment.progress_percent = int(percent)
        await self.enrollment_repo.db.commit()

        return percent

    async def has_passed_required_quizzes(
        self, enrollment_id: UUID, course_id: UUID
    ) -> bool:
        """Require final/course quiz score >= 70/100 when the course has quizzes."""
        db = self.enrollment_repo.db
        quiz_ids_res = await db.execute(
            select(Quiz.id)
            .join(Lesson, Quiz.lesson_id == Lesson.id)
            .join(Section, Lesson.section_id == Section.id)
            .where(Section.course_id == course_id)
        )
        quiz_ids = list(quiz_ids_res.scalars().all())
        if not quiz_ids:
            return True

        best_score = (
            await db.execute(
                select(func.max(QuizAttempt.score)).where(
                    QuizAttempt.enrollment_id == enrollment_id,
                    QuizAttempt.quiz_id.in_(quiz_ids),
                    QuizAttempt.completed_at.is_not(None),
                )
            )
        ).scalar()
        return best_score is not None and float(best_score) >= self.FINAL_QUIZ_PASS_SCORE

    async def is_enrollment_complete(
        self, enrollment_id: UUID, total_lessons: int = 0, completed_lessons: int = 0
    ) -> bool:
        enrollment = await self.enrollment_repo.get_by_id(enrollment_id)
        if not enrollment:
            return False

        total_materials = await self.material_repo.count_by_course(enrollment.course_id)
        completed_materials = await self.progress_repo.count_completed(enrollment_id)

        total = total_materials + total_lessons
        if total == 0:
            return False

        completed = completed_materials + completed_lessons
        if completed < total:
            return False

        return await self.has_passed_required_quizzes(enrollment_id, enrollment.course_id)

    async def sync_enrollment_completion(
        self, enrollment_id: UUID, total_lessons: int = 0, completed_lessons: int = 0
    ) -> bool:
        """Mark enrollment completed only when 100% lessons/materials and quiz >= 70/100 pass."""
        is_complete = await self.is_enrollment_complete(
            enrollment_id, total_lessons=total_lessons, completed_lessons=completed_lessons
        )
        enrollment = await self.enrollment_repo.get_by_id(enrollment_id)
        if enrollment and is_complete and enrollment.status != "completed":
            enrollment.status = "completed"
            enrollment.progress_percent = 100
            enrollment.completed_at = datetime.now(timezone.utc).replace(tzinfo=None)
            await self.enrollment_repo.db.commit()
        return is_complete