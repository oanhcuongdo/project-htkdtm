"""Pydantic v2 schemas for SmartEdu commerce, cart, orders, refunds, and tracking."""

from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class TrackEventRequest(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    event_type: str = Field(..., min_length=1, max_length=64)
    course_id: str = Field(..., min_length=1, max_length=128)
    lesson_id: str | None = Field(default=None, max_length=128)
    run_id: str | None = Field(default=None, max_length=128)
    rank: int | None = Field(default=None, ge=1)
    model_version: str | None = Field(default=None, max_length=64)
    duration_seconds: int | None = Field(default=None, ge=0)
    metadata: dict[str, Any] | None = None
    occurred_at: str | None = None


class CartItemAddRequest(BaseModel):
    course_id: UUID


class LockedItem(BaseModel):
    course_id: UUID
    unit_price: int | None = None


class OrderCheckoutRequest(BaseModel):
    course_ids: list[UUID] = Field(..., min_length=1)
    locked_items: list[LockedItem] = Field(default_factory=list)
    coupon_code: str | None = Field(default=None, max_length=64)
    payment_method: str = Field(default="vnpay", max_length=50)
    idempotency_key: str | None = Field(default=None, max_length=255)


class RefundRequest(BaseModel):
    amount_vnd: int | None = Field(default=None, ge=1)
    order_item_id: UUID | None = None
    reason: str = Field(..., min_length=3, max_length=1000)
