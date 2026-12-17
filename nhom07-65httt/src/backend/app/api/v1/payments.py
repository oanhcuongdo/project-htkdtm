"""Payments API endpoints."""

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import RedisCache
from app.core.config import settings
from app.dependencies.auth import get_current_user
from app.dependencies.db import get_db
from app.models.user import User
from app.repositories.course_repo import CourseRepository
from app.repositories.enrollment_repo import EnrollmentRepository
from app.repositories.payment_repo import PaymentRepository
from app.services.enrollment_service import EnrollmentService
from app.services.payment_gateway_service import verify_mock_payment_token

router = APIRouter()
logger = logging.getLogger(__name__)


class MockPaymentConfirmRequest(BaseModel):
    transaction_id: str = Field(..., description="Transaction ID of the payment")
    action: str = Field(..., description="Action: 'success', 'cancel', or 'fail'")
    mock_token: str = Field(..., description="HMAC token for verification")


class PaymentStatusResponse(BaseModel):
    status: str
    enrollment_id: str | None = None
    transaction_id: str | None = None
    amount_vnd: int | None = None
    course_id: str | None = None


class MockPaymentConfirmResponse(BaseModel):
    success: bool
    status: str
    course_id: str | None = None


class MockPaymentInfoResponse(BaseModel):
    transaction_id: str
    amount_vnd: int
    status: str
    payment_method: str
    course_id: str | None = None
    course_title: str | None = None


async def _verify_mock_payment_request(
    db: AsyncSession,
    transaction_id: str,
    mock_token: str,
):
    """Validate mock payment flag, fetch payment, and verify HMAC-SHA256 signature."""
    if not settings.ENABLE_MOCK_PAYMENT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mock payment simulator is disabled",
        )

    payment_repo = PaymentRepository(db)
    payment = await payment_repo.get_by_transaction_id(transaction_id)
    if not payment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment transaction not found",
        )

    if not verify_mock_payment_token(
        transaction_id=payment.transaction_id,
        amount=payment.amount_vnd,
        token=mock_token,
    ):
        logger.warning("Invalid mock payment token for txn %s", transaction_id)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid mock payment token signature",
        )
    return payment_repo, payment


async def _apply_mock_payment_action(
    db: AsyncSession,
    payment_repo: PaymentRepository,
    payment,
    action: str,
) -> MockPaymentConfirmResponse:
    """Apply success/fail/cancel action to a verified mock payment and clear student caches."""
    enrollment_repo = EnrollmentRepository(db)
    course_repo = CourseRepository(db)
    enrollment_service = EnrollmentService(enrollment_repo, payment_repo, course_repo)

    target_status = "completed" if action == "success" else "failed"
    await enrollment_service.confirm_payment(
        transaction_id=payment.transaction_id,
        payment_status=target_status,
    )

    redis_cache = RedisCache()
    await redis_cache.delete(f"cache:enrollments:{payment.student_id}")
    await redis_cache.delete(f"cache:my_dashboard:{payment.student_id}")

    return MockPaymentConfirmResponse(
        success=(target_status == "completed"),
        status=target_status,
        course_id=str(payment.course_id) if payment.course_id else None,
    )


@router.get("/mock/info", response_model=MockPaymentInfoResponse)
async def get_mock_payment_info(
    transaction_id: str,
    token: str,
    db: AsyncSession = Depends(get_db),
) -> MockPaymentInfoResponse:
    """Return mock payment summary for phone QR confirmation, authenticated via HMAC token."""
    _, payment = await _verify_mock_payment_request(db, transaction_id, token)
    course_title: str | None = None
    if payment.course_id:
        course = await CourseRepository(db).get_by_id(payment.course_id)
        course_title = course.title if course else None

    normalized_status = "paid" if payment.payment_status == "completed" else payment.payment_status
    return MockPaymentInfoResponse(
        transaction_id=payment.transaction_id,
        amount_vnd=payment.amount_vnd,
        status=normalized_status,
        payment_method=payment.payment_method or "vnpay",
        course_id=str(payment.course_id) if payment.course_id else None,
        course_title=course_title,
    )


@router.post("/mock/mobile-confirm", response_model=MockPaymentConfirmResponse)
async def confirm_mobile_mock_payment(
    payload: MockPaymentConfirmRequest,
    db: AsyncSession = Depends(get_db),
) -> MockPaymentConfirmResponse:
    """Confirm or cancel a mock payment from a mobile QR page, authenticated via HMAC token."""
    payment_repo, payment = await _verify_mock_payment_request(
        db, payload.transaction_id, payload.mock_token
    )
    return await _apply_mock_payment_action(db, payment_repo, payment, payload.action)


@router.get("/{payment_identifier}/status", response_model=PaymentStatusResponse)
async def get_payment_status(
    payment_identifier: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PaymentStatusResponse:
    """Get payment status by transaction ID or payment UUID."""
    payment_repo = PaymentRepository(db)

    # First attempt lookup by transaction_id
    payment = await payment_repo.get_by_transaction_id(payment_identifier)

    # Fallback lookup by UUID if identifier looks like UUID
    if not payment:
        try:
            payment_uuid = UUID(payment_identifier)
            payment = await payment_repo.get_by_id(payment_uuid)
        except (ValueError, TypeError):
            pass

    if not payment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment not found",
        )

    # Only student owner or admin can view status
    if payment.student_id != current_user.id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this payment",
        )

    # Return normalized status ('paid' for 'completed' for frontend compatibility)
    normalized_status = "paid" if payment.payment_status == "completed" else payment.payment_status

    return PaymentStatusResponse(
        status=normalized_status,
        enrollment_id=str(payment.enrollment_id) if payment.enrollment_id else None,
        transaction_id=payment.transaction_id,
        amount_vnd=payment.amount_vnd,
        course_id=str(payment.course_id) if payment.course_id else None,
    )


@router.post("/mock/confirm", response_model=MockPaymentConfirmResponse)
async def confirm_mock_payment(
    payload: MockPaymentConfirmRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MockPaymentConfirmResponse:
    """Confirm or simulate failure/cancellation of a mock payment transaction."""
    payment_repo, payment = await _verify_mock_payment_request(
        db, payload.transaction_id, payload.mock_token
    )

    if payment.student_id != current_user.id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to confirm this payment",
        )

    return await _apply_mock_payment_action(db, payment_repo, payment, payload.action)
