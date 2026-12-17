"""SmartEdu commerce business rules and purchasability invariants."""

from fastapi import HTTPException, status

from app.models.course import Course


def assert_course_purchasable(course: Course) -> None:
    """Enforce strict separation between EXTERNAL_REFERENCE and approved INTERNAL courses."""
    offer_type = (course.offer_type or "INTERNAL").strip().upper()
    if offer_type == "EXTERNAL_REFERENCE":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Khóa học '{course.title}' là khóa tham khảo ngoài (EXTERNAL_REFERENCE), "
                "không hỗ trợ thêm vào giỏ hàng hoặc tạo đơn nội bộ."
            ),
        )

    approval = (course.approval_status or "").strip().lower()
    course_status = (course.status or "").strip().lower()
    if approval != "approved" or course_status != "published":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Khóa học nội bộ '{course.title}' chưa được duyệt mở bán "
                f"(status={course_status}, approval_status={approval or 'draft'})."
            ),
        )
