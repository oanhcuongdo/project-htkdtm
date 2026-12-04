"""Create and keep a market brief without making historical reads recompute it."""

from datetime import date, datetime
import hashlib
import json

from market.models import MarketBrief

from .brief_generation import generate_brief
from .brief_inputs import collect_brief_inputs


def create_market_brief(
    period, anchor_date, *, as_of, price_max_age_days=None, fx_max_age=None, approved_news_attempt_ids=(),
    config=None, transport=None, approved_for_external_processing=False,
):
    inputs = collect_brief_inputs(
        period, anchor_date, as_of=as_of, price_max_age_days=price_max_age_days, fx_max_age=fx_max_age,
        approved_news_attempt_ids=approved_news_attempt_ids,
    )
    snapshot = generate_brief(inputs, config=config, transport=transport,
                              approved_for_external_processing=approved_for_external_processing)
    canonical = json.dumps(snapshot, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return MarketBrief.objects.get_or_create(
        snapshot_hash=hashlib.sha256(canonical.encode()).hexdigest(),
        defaults={
            "period": period,
            "period_start": date.fromisoformat(snapshot["period_start"]),
            "period_end": date.fromisoformat(snapshot["period_end"]),
            "as_of": datetime.fromisoformat(snapshot["as_of"]),
            "snapshot": snapshot,
        },
    )
