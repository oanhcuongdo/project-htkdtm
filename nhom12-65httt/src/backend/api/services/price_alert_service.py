from typing import Any, Dict, List, Optional

from supabase import Client

from src.backend.api.schemas.interaction import SearchNotificationDTO


def get_price_alerts(db: Client, user_id: Optional[str]) -> List[SearchNotificationDTO]:
    if not user_id:
        return []
    wishlist = (
        db.table("user_wishlist")
        .select("fact_id_snapshot, listing_snapshot")
        .eq("user_id", user_id)
        .execute()
        .data
        or []
    )
    fact_ids = [str(item["fact_id_snapshot"]) for item in wishlist if item.get("fact_id_snapshot")]
    if not fact_ids:
        return []
    facts = (
        db.table("fact_rental_listings")
        .select("fact_id, title, price")
        .in_("fact_id", fact_ids)
        .eq("is_active", True)
        .execute()
        .data
        or []
    )
    current_by_id = {str(item["fact_id"]): item for item in facts}
    notifications: List[SearchNotificationDTO] = []
    for saved in wishlist:
        fact_id = str(saved.get("fact_id_snapshot") or "")
        current = current_by_id.get(fact_id)
        if not current:
            continue
        snapshot: Dict[str, Any] = dict(saved.get("listing_snapshot") or {})
        current_price = float(current.get("price") or 0)
        previous_price = snapshot.get("_alert_last_price", snapshot.get("saved_price", snapshot.get("price")))
        try:
            previous_price = float(previous_price) if previous_price is not None else None
        except (TypeError, ValueError):
            previous_price = None
        if previous_price is not None and previous_price != current_price:
            notifications.append(SearchNotificationDTO(
                id=f"price:{fact_id}:{previous_price}:{current_price}",
                kind="price_change",
                title="Giá phòng yêu thích đã thay đổi",
                message=f"{current.get('title') or 'Phòng đã lưu'}: {previous_price:,.0f} → {current_price:,.0f} đ/tháng",
                fact_id=fact_id,
            ))
            snapshot["_alert_last_price"] = current_price
            db.table("user_wishlist").update({"listing_snapshot": snapshot}) \
                .eq("user_id", user_id).eq("fact_id_snapshot", fact_id).execute()
        elif previous_price is None:
            snapshot["saved_price"] = current_price
            snapshot["_alert_last_price"] = current_price
            db.table("user_wishlist").update({"listing_snapshot": snapshot}) \
                .eq("user_id", user_id).eq("fact_id_snapshot", fact_id).execute()
    return notifications[:50]
