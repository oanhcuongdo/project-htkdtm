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
        display_name="Giá cà phê",
        description="Tra cứu giá cà phê quan sát mới nhất và mức chênh lệch so với kỳ trước.",
        example_questions=(
            "Giá chỉ báo ICO Robusta mới nhất là bao nhiêu?",
            "Giá cà phê hôm nay thay đổi thế nào so với kỳ trước?",
        ),
        routing_metadata=("coffee_price_observations",),
    ),
    QuestionGroup(
        id="exchange_rates",
        display_name="Tỷ giá ngoại tệ",
        description="Tra cứu tỷ giá USD/VND Vietcombank và thời điểm hiệu lực gần nhất.",
        example_questions=(
            "Tỷ giá bán USD Vietcombank mới nhất là bao nhiêu?",
            "Tỷ giá USD/VND hiện tại được cập nhật lúc nào?",
        ),
        routing_metadata=("exchange_rate_observations",),
    ),
    QuestionGroup(
        id="market_movements",
        display_name="Biến động thị trường",
        description="So sánh các quan sát thị trường và mô tả biến động đã ghi nhận.",
        example_questions=(
            "Giá chỉ báo cà phê biến động ra sao so với kỳ quan sát trước?",
            "Những chỉ số thị trường nào vừa có biến động gần đây?",
        ),
        routing_metadata=("market_observations", "market_comparisons"),
    ),
    QuestionGroup(
        id="market_news",
        display_name="Tin thị trường",
        description="Tra cứu tin tức thị trường cà phê đã thu thập và phân tích được duyệt.",
        example_questions=(
            "Gần đây có tin tức thị trường cà phê nào được thu thập?",
            "Chủ đề nổi bật trong bản phân tích tin thị trường mới nhất là gì?",
        ),
        routing_metadata=("market_news", "approved_news_analysis"),
    ),
    QuestionGroup(
        id="data_freshness",
        display_name="Độ mới dữ liệu",
        description="Kiểm tra thời điểm thu thập gần nhất và mức độ cập nhật của các nguồn dữ liệu.",
        example_questions=(
            "Dữ liệu giá cà phê được thu thập gần nhất lúc nào?",
            "Dữ liệu tỷ giá hiện tại có còn mới không?",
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
