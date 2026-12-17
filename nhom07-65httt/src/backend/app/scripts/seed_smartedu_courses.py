"""Idempotent seed for SmartEdu internal courses and Udemy crawl batch."""

from __future__ import annotations

import asyncio
import logging
import unicodedata

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models.category import Category
from app.models.course import Course
from app.models.course_content import Lesson, Section
from app.models.smartedu import CrawlBatch
from app.models.user import User
from app.services.taxonomy_service import (
    load_internal_courses_seed,
    load_udemy_csv_summary,
)

logger = logging.getLogger(__name__)


def _normalize_name(value: str | None) -> str:
    """Normalize Vietnamese category names for matching seed data to DB rows."""
    normalized = unicodedata.normalize("NFKD", value or "")
    return "".join(char for char in normalized if not unicodedata.combining(char)).casefold().strip()


async def seed_smartedu_data(db: AsyncSession) -> dict[str, int]:
    """Ensure the demo catalog has its published courses and a crawl sample batch."""
    created_courses = 0
    updated_courses = 0
    created_batches = 0

    # Seed only missing titles so a partially populated database is repaired too.
    lecturer_res = await db.execute(select(User).where(User.role == "lecturer").limit(1))
    lecturer = lecturer_res.scalar_one_or_none()
    seed_items = load_internal_courses_seed()
    if lecturer is None and seed_items:
        lecturer = User(
            email="lecturer.seed@learninghubs.tech",
            password_hash=hash_password("SeedLecturer@2026!"),
            full_name="Giảng viên SmartEdu",
            role="lecturer",
            is_active=True,
        )
        db.add(lecturer)
        await db.flush()

    category_res = await db.execute(select(Category))
    categories_by_name = {
        _normalize_name(category.name): category for category in category_res.scalars().all()
    }
    default_category = next(iter(categories_by_name.values()), None)

    for item in seed_items:
        title = (item.get("title") or "").strip()
        if not title:
            continue
        if lecturer is None:
            logger.warning("Skipping demo course %r because no lecturer could be created", title)
            continue

        skills = item.get("skills") or []
        category = categories_by_name.get(_normalize_name(item.get("category"))) or default_category
        prerequisites = item.get("prerequisites") or []
        existing_res = await db.execute(select(Course).where(Course.title == title).limit(1))
        existing = existing_res.scalar_one_or_none()
        if existing is not None:
            # Repair earlier demo seeds that were published without an approved status
            # or were all assigned to the same default category.
            if existing.lecturer_id == lecturer.id:
                seed_values = {
                    "status": "published",
                    "offer_type": "INTERNAL",
                    "approval_status": "approved",
                    "category_id": category.id if category else None,
                    "requirements": ", ".join(prerequisites) if isinstance(prerequisites, list) else str(prerequisites),
                    "tags": ", ".join(skills) if isinstance(skills, list) else str(skills),
                    "learning_outcomes": ", ".join(skills) if isinstance(skills, list) else None,
                }
                changed = False
                for field, value in seed_values.items():
                    if getattr(existing, field) != value:
                        setattr(existing, field, value)
                        changed = True
                if changed:
                    updated_courses += 1
            continue

        course = Course(
            lecturer_id=lecturer.id,
            category_id=category.id if category else None,
            title=title,
            description=item.get("description") or f"Khóa học nội bộ SmartEdu: {title}",
            price_vnd=int(item.get("price_amount") or 0),
            status="published",
            offer_type="INTERNAL",
            approval_status="approved",
            level=str(item.get("level") or "BEGINNER").upper(),
            language=str(item.get("language") or "vi")[:10],
            requirements=", ".join(prerequisites) if isinstance(prerequisites, list) else str(prerequisites),
            tags=", ".join(skills) if isinstance(skills, list) else str(skills),
            learning_outcomes=", ".join(skills) if isinstance(skills, list) else None,
        )
        db.add(course)
        await db.flush()

        section = Section(
            course_id=course.id,
            title="Nội dung khóa học",
            description=course.description,
            order_index=1,
        )
        db.add(section)
        await db.flush()

        lesson_items = item.get("lessons") or [{"title": f"Tổng quan {title}"}]
        duration_per_lesson = max(
            600,
            int(item.get("duration_minutes") or 30) * 60 // max(len(lesson_items), 1),
        )
        for index, lesson_item in enumerate(lesson_items, start=1):
            objectives = lesson_item.get("objectives") or []
            activities = lesson_item.get("activities") or []
            content_lines = []
            if objectives:
                content_lines.extend(["## Mục tiêu", *[f"- {value}" for value in objectives]])
            if activities:
                if content_lines:
                    content_lines.append("")
                content_lines.extend(["## Thực hành", *[f"- {value}" for value in activities]])
            db.add(
                Lesson(
                    section_id=section.id,
                    title=lesson_item.get("title") or f"Bài {index}: {title}",
                    description=(objectives[0] if objectives else None),
                    type="ARTICLE",
                    content="\n".join(content_lines) or course.description,
                    order_index=index,
                    is_preview=index == 1,
                    video_duration=duration_per_lesson,
                )
            )
        created_courses += 1

    batch_count = (await db.execute(select(func.count(CrawlBatch.id)))).scalar() or 0
    if batch_count == 0:
        summary = load_udemy_csv_summary(sample_limit=10)
        if summary["total"] > 0:
            batch = CrawlBatch(
                batch_code="BATCH-UDEMY-2026-11",
                source_name="Udemy Public Metadata (data/datasets/udemy_courses.csv)",
                status="reviewed",
                total_records=summary["total"],
                clean_records=summary["clean"],
                flagged_records=summary["flagged"],
                reviewed_by="Pipeline Kiểm định SmartEdu",
                records_json=summary["samples"],
            )
            db.add(batch)
            created_batches += 1

    if created_courses > 0 or updated_courses > 0 or created_batches > 0:
        await db.commit()
        logger.info(
            "Seeded %d and repaired %d demo courses; added %d SmartEdu crawl batches",
            created_courses,
            updated_courses,
            created_batches,
        )
    return {"created_courses": created_courses, "updated_courses": updated_courses, "created_batches": created_batches}


async def _main() -> None:
    async with AsyncSessionLocal() as db:
        result = await seed_smartedu_data(db)
        print("SmartEdu seed complete:", result)


if __name__ == "__main__":
    asyncio.run(_main())
