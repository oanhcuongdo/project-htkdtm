"""Deterministic development router for the initial Assistant question groups."""

from __future__ import annotations

import re
from dataclasses import dataclass
from unicodedata import normalize

from .assistant_question_groups import QUESTION_GROUPS, QuestionGroup


@dataclass(frozen=True)
class RoutingResult:
    status: str
    group_id: str | None
    answer: str
    matched_groups: tuple[str, ...] = ()


_ROUTING_TERMS = {
    "coffee_prices": (
        "coffee price", "coffee prices", "coffee market price", "robusta", "arabica",
        "giá cà phê", "giá robusta", "giá arabica", "giá cà phê robusta", "ico",
    ),
    "exchange_rates": (
        "exchange rate", "exchange rates", "usd/vnd", "usd vnd", "vietcombank",
        "tỷ giá", "tỉ giá", "tỷ giá usd", "tỉ giá usd",
    ),
    "market_movements": (
        "market movement", "market movements", "market trend", "market trends",
        "market indicators changed", "market indicator changed", "market changed",
        "market changes", "coffee indicator price move", "biến động thị trường",
        "xu hướng thị trường", "thị trường biến động",
        "changed from the previous observation", "changed from previous observation",
        "compared with the previous observation", "compared with previous observation",
        "price movement", "price movements", "so với lần ghi nhận trước",
        "so với lần quan sát trước", "giá thay đổi so với lần ghi nhận trước",
        "biến động so với lần quan sát trước",
    ),
    "market_news": (
        "market news", "news", "headlines", "headline", "article", "articles",
        "tin tức", "tin thị trường", "bài báo",
    ),
    "data_freshness": (
        "data freshness", "freshness", "last collected", "latest collection", "data current",
        "up to date", "up-to-date", "stale data", "when was data collected", "độ mới",
        "lần thu thập", "dữ liệu cập nhật", "dữ liệu mới", "dữ liệu còn mới",
    ),
}

def _normalize(question: str) -> str:
    stripped = "".join(
        char for char in normalize("NFD", question.casefold())
        if not "\u0300" <= char <= "\u036f"
    ).replace("đ", "d")
    return " ".join(stripped.split())


_GROUP_BY_ID = {group.id: group for group in QUESTION_GROUPS}
_COMPILED_TERMS = {
    group_id: tuple(
        (_normalize(term), re.compile(r"(?<!\w)" + re.escape(_normalize(term)) + r"(?!\w)"))
        for term in terms
    )
    for group_id, terms in _ROUTING_TERMS.items()
}
_FIXTURE_ANSWERS = {
    group.id: (
        "Development fixture: this question is routed to "
        f"{group.display_name}. No live market data was queried."
    )
    for group in QUESTION_GROUPS
}
_UNSUPPORTED_ANSWER = "I can only help with coffee prices, exchange rates, market movements, market news, or data freshness."
_AMBIGUOUS_ANSWER = "This question matches more than one topic. Please ask about one topic at a time."
_EMPTY_ANSWER = "Please enter a question about one of the supported market topics."


def _matches(normalized_question: str, group_id: str) -> tuple[str, ...]:
    return tuple(
        term for term, pattern in _COMPILED_TERMS[group_id]
        if pattern.search(normalized_question)
    )


def route_question(question: object) -> RoutingResult:
    """Classify a question without I/O; ambiguous and unsupported inputs fail closed."""
    if not isinstance(question, str):
        return RoutingResult("invalid_input", None, _EMPTY_ANSWER)

    normalized = _normalize(question)
    if not normalized:
        return RoutingResult("empty", None, _EMPTY_ANSWER)

    matched_groups = tuple(
        group_id for group_id in _GROUP_BY_ID
        if _matches(normalized, group_id)
    )
    # A freshness phrase describes the requested intent; source names such as
    # coffee price or exchange rate provide its subject, not a second intent.
    if "data_freshness" in matched_groups:
        matched_groups = ("data_freshness",)
    elif (
        "market_movements" in matched_groups
        and set(matched_groups).issubset({"coffee_prices", "market_movements"})
    ):
        # Comparison language is the intent; coffee price terms identify its subject.
        matched_groups = ("market_movements",)
    if not matched_groups:
        return RoutingResult("unsupported", None, _UNSUPPORTED_ANSWER)
    if len(matched_groups) > 1:
        return RoutingResult("ambiguous", None, _AMBIGUOUS_ANSWER, matched_groups)

    group_id = matched_groups[0]
    return RoutingResult("routed", group_id, _FIXTURE_ANSWERS[group_id], matched_groups)
