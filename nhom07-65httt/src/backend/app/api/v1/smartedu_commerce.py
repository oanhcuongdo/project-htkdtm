from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from sqlalchemy import delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.cache import RedisCache, get_redis_client
from app.core.config import settings
from app.dependencies.auth import ensure_owner_or_admin, get_current_user, normalize_role
from app.dependencies.db import get_db
from app.models.commerce import Cart, CartItem, Order, OrderItem, Refund
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.payment import Payment
from app.models.smartedu import LearningEvent
from app.models.user import User
from app.schemas.commerce import (
    CartItemAddRequest,
    OrderCheckoutRequest,
    RefundRequest,
    TrackEventRequest,
)
from app.services.audit_service import extract_client_ip, log_audit_event
from app.services.commerce_service import assert_course_purchasable

router = APIRouter()

COUPON_RATES: dict[str, float] = {
    "SMARTEDU10": 0.10,
    "SV2026": 0.20,
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


@router.post("/events/track", status_code=status.HTTP_202_ACCEPTED)
async def track_learning_event(
    payload: TrackEventRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    occurred = _utcnow()
    if payload.occurred_at:
        try:
            parsed = datetime.fromisoformat(payload.occurred_at.replace("Z", "+00:00"))
            occurred = parsed.astimezone(timezone.utc).replace(tzinfo=None)
        except ValueError:
            pass

    event = LearningEvent(
        user_id=current_user.id,
        event_type=payload.event_type.strip(),
        course_id=payload.course_id.strip(),
        lesson_id=payload.lesson_id,
        run_id=payload.run_id,
        rank=payload.rank,
        model_version=payload.model_version,
        duration_seconds=payload.duration_seconds,
        metadata_json=payload.metadata,
        occurred_at=occurred,
    )
    db.add(event)
    await db.commit()
    return {"status": "accepted", "event_id": str(event.id)}


# ─── Cart Endpoints ────────────────────────────────────────────


async def _get_or_create_cart(db: AsyncSession, user_id: UUID) -> Cart:
    cart = (
        await db.execute(
            select(Cart).options(selectinload(Cart.items)).where(Cart.user_id == user_id)
        )
    ).scalar_one_or_none()
    if cart is None:
        cart = Cart(user_id=user_id)
        db.add(cart)
        await db.flush()
        await db.refresh(cart, attribute_names=["items"])
    return cart


@router.get("/cart")
async def get_cart(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    cart = await _get_or_create_cart(db, current_user.id)
    course_ids = [item.course_id for item in cart.items]
    courses_by_id: dict[UUID, Course] = {}
    if course_ids:
        rows = (await db.execute(select(Course).where(Course.id.in_(course_ids)))).scalars().all()
        courses_by_id = {c.id: c for c in rows}

    items = []
    total_vnd = 0
    for item in cart.items:
        course = courses_by_id.get(item.course_id)
        if course is None:
            continue
        price = int(course.price_vnd or 0)
        total_vnd += price
        items.append(
            {
                "course_id": str(course.id),
                "title": course.title,
                "price_vnd": price,
                "offer_type": course.offer_type,
                "approval_status": course.approval_status,
                "added_at": item.added_at.isoformat() if item.added_at else None,
            }
        )
    return {"cart_id": str(cart.id), "items": items, "total_vnd": total_vnd}


@router.post("/cart/items", status_code=status.HTTP_201_CREATED)
async def add_cart_item(
    payload: CartItemAddRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    course = (
        await db.execute(select(Course).where(Course.id == payload.course_id))
    ).scalar_one_or_none()
    if course is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy khóa học.")

    # Strict invariant: block EXTERNAL_REFERENCE and unapproved INTERNAL courses
    assert_course_purchasable(course)

    cart = await _get_or_create_cart(db, current_user.id)
    existing = (
        await db.execute(
            select(CartItem).where(
                CartItem.cart_id == cart.id,
                CartItem.course_id == course.id,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        db.add(CartItem(cart_id=cart.id, course_id=course.id))
        await db.commit()

    return {"cart_id": str(cart.id), "course_id": str(course.id), "status": "added"}


@router.delete("/cart/items/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_cart_item(
    course_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    cart = (await db.execute(select(Cart).where(Cart.user_id == current_user.id))).scalar_one_or_none()
    if cart is None:
        return
    await db.execute(
        delete(CartItem).where(CartItem.cart_id == cart.id, CartItem.course_id == course_id)
    )
    await db.commit()


# ─── Orders, Price Lock, Sandbox Idempotency & Refunds ─────────


def _serialize_order(order: Order) -> dict[str, Any]:
    return {
        "id": str(order.id),
        "order_code": order.order_code,
        "user_id": str(order.user_id),
        "status": order.status,
        "coupon_code": order.coupon_code,
        "subtotal_vnd": order.subtotal_vnd,
        "discount_vnd": order.discount_vnd,
        "total_vnd": order.total_vnd,
        "currency": order.currency,
        "data_environment": order.data_environment,
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "paid_at": order.paid_at.isoformat() if order.paid_at else None,
        "items": [
            {
                "id": str(item.id),
                "course_id": str(item.course_id) if item.course_id else None,
                "course_title_snapshot": item.course_title_snapshot,
                "unit_price_vnd": item.unit_price_vnd,
                "discount_vnd": item.discount_vnd,
                "final_price_vnd": item.final_price_vnd,
            }
            for item in (order.items or [])
        ],
    }


@router.post("/orders/checkout", status_code=status.HTTP_201_CREATED)
async def checkout_cart_order(
    request: Request,
    payload: OrderCheckoutRequest,
    idempotency_key_header: str | None = Header(default=None, alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    idem_key = (idempotency_key_header or payload.idempotency_key or "").strip() or None

    # Idempotency check with row-level lock to prevent duplicate payments/enrollments
    if idem_key:
        existing_payment = (
            await db.execute(
                select(Payment)
                .where(Payment.idempotency_key == idem_key)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if existing_payment is not None:
            if existing_payment.student_id != current_user.id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Idempotency key đã được sử dụng bởi giao dịch khác.",
                )
            existing_order = None
            if existing_payment.order_id:
                existing_order = (
                    await db.execute(
                        select(Order)
                        .options(selectinload(Order.items))
                        .where(Order.id == existing_payment.order_id)
                    )
                ).scalar_one_or_none()
            enrolled_ids = [
                str(item.course_id)
                for item in (existing_order.items if existing_order else [])
                if item.course_id is not None
            ]
            return {
                "order_id": existing_order.order_code if existing_order else existing_payment.transaction_id,
                "order_uuid": str(existing_order.id) if existing_order else None,
                "transaction_id": existing_payment.transaction_id,
                "status": existing_order.status if existing_order else existing_payment.payment_status,
                "total_vnd": existing_order.total_vnd if existing_order else existing_payment.amount_vnd,
                "enrolled_course_ids": enrolled_ids or [str(existing_payment.course_id)],
                "payment_url": None,
                "idempotent_replay": True,
            }

    unique_ids = list(dict.fromkeys(payload.course_ids))
    courses_res = await db.execute(select(Course).where(Course.id.in_(unique_ids)))
    courses = list(courses_res.scalars().all())
    if len(courses) != len(unique_ids):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Một hoặc nhiều khóa học không tồn tại.",
        )

    # Strict invariant: 0% chance to buy EXTERNAL_REFERENCE or unapproved INTERNAL courses
    for course in courses:
        assert_course_purchasable(course)

    coupon = (payload.coupon_code or "").strip().upper()
    discount_rate = COUPON_RATES.get(coupon, 0.0)
    method = (payload.payment_method or "vnpay").strip().lower()
    if method not in {"vnpay", "momo", "free", "sandbox"}:
        method = "vnpay"

    order_ref = f"SE-{uuid4().hex[:12].upper()}"
    now = _utcnow()
    is_sandbox_paid = bool(settings.ENABLE_MOCK_PAYMENT) or all(
        int(c.price_vnd or 0) == 0 for c in courses
    )

    subtotal_vnd = 0
    total_discount_vnd = 0
    total_vnd = 0
    order_items_to_create: list[OrderItem] = []

    for course in courses:
        unit_price = int(course.price_vnd or 0)
        final_price = max(0, round(unit_price * (1.0 - discount_rate)))
        item_discount = max(0, unit_price - final_price)
        subtotal_vnd += unit_price
        total_discount_vnd += item_discount
        total_vnd += final_price
        order_items_to_create.append(
            OrderItem(
                course_id=course.id,
                course_title_snapshot=course.title,
                unit_price_vnd=unit_price,
                discount_vnd=item_discount,
                final_price_vnd=final_price,
            )
        )

    order = Order(
        order_code=order_ref,
        user_id=current_user.id,
        status="paid" if is_sandbox_paid else "pending",
        coupon_code=coupon or None,
        subtotal_vnd=subtotal_vnd,
        discount_vnd=total_discount_vnd,
        total_vnd=total_vnd,
        currency="VND",
        data_environment="SANDBOX",
        paid_at=now if is_sandbox_paid else None,
        items=order_items_to_create,
    )
    db.add(order)
    await db.flush()

    enrolled_course_ids: list[str] = []
    for idx, (course, order_item) in enumerate(zip(courses, order.items, strict=True)):
        existing_enr = (
            await db.execute(
                select(Enrollment)
                .where(
                    Enrollment.student_id == current_user.id,
                    Enrollment.course_id == course.id,
                )
                .with_for_update()
            )
        ).scalar_one_or_none()

        enrollment = existing_enr
        if is_sandbox_paid:
            if enrollment is None:
                enrollment = Enrollment(
                    student_id=current_user.id,
                    course_id=course.id,
                    payment_amount_vnd=order_item.final_price_vnd,
                    payment_status="paid",
                    payment_method=method,
                    transaction_id=order_ref if idx == 0 else f"{order_ref}-{idx + 1}",
                    status="active",
                )
                db.add(enrollment)
                await db.flush()
            else:
                enrollment.status = "active"
                enrollment.payment_status = "paid"
            enrolled_course_ids.append(str(course.id))

        txn_id = order_ref if idx == 0 else f"{order_ref}-{idx + 1}"
        item_idem_key = (
            (idem_key if idx == 0 else f"{idem_key}:{idx}") if idem_key else None
        )
        payment = Payment(
            enrollment_id=enrollment.id if enrollment else None,
            order_id=order.id,
            student_id=current_user.id,
            course_id=course.id,
            amount_vnd=order_item.final_price_vnd,
            payment_method=method,
            transaction_id=txn_id,
            idempotency_key=item_idem_key,
            payment_status="paid" if is_sandbox_paid else "pending",
            paid_at=now if is_sandbox_paid else None,
        )
        db.add(payment)

    # Clear purchased courses from user's cart if present
    cart = (await db.execute(select(Cart).where(Cart.user_id == current_user.id))).scalar_one_or_none()
    if cart is not None:
        await db.execute(
            delete(CartItem).where(
                CartItem.cart_id == cart.id,
                CartItem.course_id.in_(unique_ids),
            )
        )

    log_audit_event(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="order.checkout",
        target_type="order",
        target_id=order.id,
        before_state=None,
        after_state={
            "order_code": order.order_code,
            "status": order.status,
            "total_vnd": order.total_vnd,
            "course_count": len(courses),
            "coupon_code": order.coupon_code,
        },
        ip_address=extract_client_ip(request),
    )

    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        if idem_key:
            existing_payment = (
                await db.execute(select(Payment).where(Payment.idempotency_key == idem_key))
            ).scalar_one_or_none()
            if existing_payment and existing_payment.student_id == current_user.id:
                return {
                    "order_id": existing_payment.transaction_id,
                    "order_uuid": str(existing_payment.order_id) if existing_payment.order_id else None,
                    "transaction_id": existing_payment.transaction_id,
                    "status": existing_payment.payment_status,
                    "total_vnd": existing_payment.amount_vnd,
                    "enrolled_course_ids": [str(existing_payment.course_id)],
                    "payment_url": None,
                    "idempotent_replay": True,
                }
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Giao dịch hoặc ghi danh bị trùng lặp, vui lòng thử lại.",
        )

    try:
        cache = RedisCache(await get_redis_client())
        await cache.delete(f"cache:enrollments:{current_user.id}")
    except Exception:
        pass

    return {
        "order_id": order_ref,
        "order_uuid": str(order.id),
        "transaction_id": order_ref,
        "status": "paid" if is_sandbox_paid else "pending",
        "total_vnd": total_vnd,
        "enrolled_course_ids": enrolled_course_ids,
        "payment_url": None,
        "idempotent_replay": False,
    }


@router.get("/orders")
async def list_orders(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    stmt = select(Order).options(selectinload(Order.items)).order_by(Order.created_at.desc())
    if normalize_role(current_user.role) != "admin":
        stmt = stmt.where(Order.user_id == current_user.id)
    orders = list((await db.execute(stmt)).scalars().all())
    return {"items": [_serialize_order(o) for o in orders], "total": len(orders)}


@router.get("/orders/{order_id}")
async def get_order_detail(
    order_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    order = (
        await db.execute(
            select(Order).options(selectinload(Order.items)).where(Order.id == order_id)
        )
    ).scalar_one_or_none()
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy đơn hàng.")
    ensure_owner_or_admin(current_user, order.user_id, detail="Không có quyền xem đơn hàng này.")
    return _serialize_order(order)


@router.post("/orders/{order_id}/refund", status_code=status.HTTP_201_CREATED)
async def refund_order(
    request: Request,
    order_id: UUID,
    payload: RefundRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    order = (
        await db.execute(
            select(Order)
            .options(selectinload(Order.items))
            .where(Order.id == order_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy đơn hàng.")
    ensure_owner_or_admin(current_user, order.user_id, detail="Không có quyền hoàn tiền đơn hàng này.")

    if order.status != "paid":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Chỉ hỗ trợ hoàn tiền cho đơn đã thanh toán (trạng thái hiện tại: {order.status}).",
        )

    payments = list(
        (
            await db.execute(
                select(Payment)
                .where(Payment.order_id == order.id)
                .order_by(Payment.created_at.asc())
                .with_for_update()
            )
        )
        .scalars()
        .all()
    )
    if not payments:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy giao dịch thanh toán gắn với đơn hàng.",
        )
    payment = payments[0]

    # Validate order_item_id belongs to this order when specified
    if payload.order_item_id is not None:
        valid_item_ids = {item.id for item in (order.items or [])}
        if payload.order_item_id not in valid_item_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="order_item_id không thuộc đơn hàng này.",
            )

    # Prevent duplicate pending refunds or cumulative refunds exceeding order total
    payment_ids = [p.id for p in payments]
    existing_refund_sum = (
        await db.execute(
            select(func.coalesce(func.sum(Refund.amount_vnd), 0)).where(
                Refund.payment_id.in_(payment_ids),
                Refund.status.in_(["pending", "completed"]),
            )
        )
    ).scalar() or 0

    refund_amount = payload.amount_vnd if payload.amount_vnd is not None else order.total_vnd
    if refund_amount <= 0 or (existing_refund_sum + refund_amount) > order.total_vnd:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Số tiền hoàn không hợp lệ hoặc tổng tiền hoàn vượt quá giá trị đơn hàng.",
        )

    is_admin = normalize_role(current_user.role) == "admin"
    now = _utcnow()
    before_state = {"order_status": order.status, "payment_status": payment.payment_status}

    refund = Refund(
        payment_id=payment.id,
        order_item_id=payload.order_item_id,
        amount_vnd=refund_amount,
        status="completed" if is_admin else "pending",
        reason=payload.reason.strip(),
        requested_by=current_user.id,
        processed_by=current_user.id if is_admin else None,
        processed_at=now if is_admin else None,
    )
    db.add(refund)

    if is_admin:
        order.status = "refunded"
        enrollment_ids = []
        for p in payments:
            p.payment_status = "refunded"
            if p.enrollment_id:
                enrollment_ids.append(p.enrollment_id)
        if enrollment_ids:
            enrs = (
                await db.execute(
                    select(Enrollment).where(Enrollment.id.in_(enrollment_ids)).with_for_update()
                )
            ).scalars().all()
            for enr in enrs:
                enr.status = "cancelled"
                enr.payment_status = "refunded"

    log_audit_event(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="order.refund",
        target_type="order",
        target_id=order.id,
        before_state=before_state,
        after_state={
            "order_status": order.status,
            "payment_status": payment.payment_status,
            "refund_status": refund.status,
            "refund_amount_vnd": refund_amount,
        },
        reason=payload.reason.strip(),
        ip_address=extract_client_ip(request),
    )

    await db.commit()
    await db.refresh(refund)
    if is_admin:
        try:
            cache = RedisCache(await get_redis_client())
            await cache.delete(f"cache:enrollments:{order.user_id}")
        except Exception:
            pass
    return {
        "refund_id": str(refund.id),
        "order_id": str(order.id),
        "payment_id": str(payment.id),
        "amount_vnd": refund.amount_vnd,
        "status": refund.status,
        "reason": refund.reason,
        "processed_at": refund.processed_at.isoformat() if refund.processed_at else None,
    }


@router.get("/payments/verify")
async def verify_payment_status(
    txn_ref: str = Query(..., min_length=1),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    escaped_ref = txn_ref.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    res = await db.execute(
        select(Payment).where(
            Payment.student_id == current_user.id,
            or_(
                Payment.transaction_id == txn_ref,
                Payment.transaction_id.like(f"{escaped_ref}-%", escape="\\"),
            ),
        )
    )
    payments = list(res.scalars().all())
    if not payments:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy giao dịch hợp lệ cho tài khoản hiện tại.",
        )

    all_paid = all(p.payment_status in {"paid", "completed", "success"} for p in payments)
    total_amount = sum(int(p.amount_vnd or 0) for p in payments)
    return {
        "txn_ref": txn_ref,
        "verified": all_paid,
        "status": "paid" if all_paid else payments[0].payment_status,
        "amount_vnd": total_amount,
        "course_count": len(payments),
        "message": (
            "Thanh toán sandbox đã được Backend xác nhận thành công. Quyền học đã được cấp cho các khóa trong đơn hàng."
            if all_paid
            else "Giao dịch đang chờ xác nhận hoặc chưa hoàn tất."
        ),
    }
