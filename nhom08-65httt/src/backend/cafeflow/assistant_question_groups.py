"""Static question group catalog for the initial Market Assistant scope."""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True)
class QuestionGroup:
    id: str
    display_name: str
    description: str
    example_questions: tuple[str, ...]
    routing_metadata: tuple[str, ...]


QUESTION_GROUPS = (
    QuestionGroup(
        id="coffee_prices",
        display_name="Coffee Prices",
        description="Questions about observed coffee prices and their changes.",
        example_questions=(
            "What is the latest ICO Robusta indicator price?",
            "How has the coffee price changed from the previous observation?",
        ),
        routing_metadata=("coffee_price_observations",),
    ),
    QuestionGroup(
        id="exchange_rates",
        display_name="Exchange Rates",
        description="Questions about observed exchange rates and their effective times.",
        example_questions=(
            "What is the latest Vietcombank USD selling rate?",
            "When was the current USD/VND rate observed?",
        ),
        routing_metadata=("exchange_rate_observations",),
    ),
    QuestionGroup(
        id="market_movements",
        display_name="Market Movements",
        description="Questions comparing market observations and describing recorded movements.",
        example_questions=(
            "How did the coffee indicator price move compared with the previous observation?",
            "Which recorded market indicators changed recently?",
        ),
        routing_metadata=("market_observations", "market_comparisons"),
    ),
    QuestionGroup(
        id="market_news",
        display_name="Market News",
        description="Questions about collected market news and its recorded analysis.",
        example_questions=(
            "What recent market news has been collected?",
            "What topics were identified in the latest analyzed market news?",
        ),
        routing_metadata=("market_news", "approved_news_analysis"),
    ),
    QuestionGroup(
        id="data_freshness",
        display_name="Data Freshness",
        description="Questions about the latest collection times and freshness of available data.",
        example_questions=(
            "When was coffee price data last collected?",
            "Is the exchange rate data current?",
        ),
        routing_metadata=("collection_status", "data_freshness"),
    ),
)

QUESTION_GROUPS_BY_ID = MappingProxyType({group.id: group for group in QUESTION_GROUPS})


def get_question_group(group_id: object) -> QuestionGroup | None:
    """Return a known group, or None for any invalid or unsupported identifier."""
    if not isinstance(group_id, str):
        return None
    return QUESTION_GROUPS_BY_ID.get(group_id)
