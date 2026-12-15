from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from supabase import Client

from src.backend.api.dependencies import get_current_user_optional, get_db
from src.backend.api.schemas.interaction import SearchNotificationDTO
from src.backend.api.services.price_alert_service import get_price_alerts

router = APIRouter(prefix="/api", tags=["Wishlist Price Alerts"])


@router.get("/notifications", response_model=List[SearchNotificationDTO])
def get_notifications(
    session_id: str = Query(..., min_length=3, max_length=100),
    user: Optional[Dict[str, Any]] = Depends(get_current_user_optional),
    db: Client = Depends(get_db),
):
    return get_price_alerts(db, user.get("sub") if user else None)
