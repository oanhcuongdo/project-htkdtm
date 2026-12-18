"""
Tu dong khoi tao Database (`ceramic_bi_db`), 4 Datasets (`vw_superset_d1..d4`),
32 Charts (moi Dashboard gom 4 the KPI + 3-4 bieu do ECharts/Donut/Stacked Bar +
1 bang chi tiet + bo loc tuong tac Native Filters + CSS phong cach KilnScope)
tren Apache Superset 4.0.2 qua REST API, dong thoi bat che do nhung (Embedded SDK).

Cach chay:
  python provision_superset.py
"""

from __future__ import annotations

import json
import os
import sys
import time
import uuid
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

SUPERSET_DIR = Path(__file__).resolve().parent
MANIFEST_PATH = SUPERSET_DIR / "superset_embedded_manifest.json"

SUPERSET_URL = os.getenv("SUPERSET_URL", "http://localhost:8088").rstrip("/")
SUPERSET_USERNAME = os.getenv("SUPERSET_USERNAME", "admin")
SUPERSET_PASSWORD = os.getenv("SUPERSET_PASSWORD", "admin")
ALLOWED_DOMAINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
]

# Custom CSS cho Dashboard Superset dong bo phong cach SaaS hien dai cua KilnScope
KILNSCOPE_DASHBOARD_CSS = """
.dashboard {
  background-color: #F8FAFC !important;
  font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif !important;
}
.dashboard-component-chart-holder {
  background: #FFFFFF !important;
  border: 1px solid #E2E8F0 !important;
  border-radius: 14px !important;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04) !important;
  padding: 12px !important;
}
.dashboard-component-chart-holder .chart-header .header-title {
  font-weight: 700 !important;
  color: #0F172A !important;
  font-size: 13px !important;
}
.superset-legacy-chart-big-number .header-line {
  color: #1E1B4B !important;
  font-weight: 800 !important;
}
.superset-legacy-chart-big-number .subheader-line {
  color: #64748B !important;
  font-size: 12px !important;
}
""".strip()


def _load_db_env() -> dict[str, str]:
    env_vars: dict[str, str] = {}
    backend_env = SUPERSET_DIR.parent / "backend" / ".env"
    if backend_env.exists():
        for raw_line in backend_env.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env_vars[k.strip()] = v.strip().strip('"').strip("'")
    return env_vars


def _json_request(
    method: str,
    url: str,
    payload: dict[str, Any] | None = None,
    token: str | None = None,
    timeout: int = 25,
) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = Request(url, data=data, headers=headers, method=method)
    with urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw else {}


def _simple_metric(col: str, agg: str, label: str) -> dict[str, Any]:
    return {
        "expressionType": "SIMPLE",
        "column": {"column_name": col},
        "aggregate": agg,
        "label": label,
    }


def _native_filter(filter_id: str, name: str, ds_id: int, col: str) -> dict[str, Any]:
    return {
        "id": filter_id,
        "name": name,
        "filterType": "filter_select",
        "targets": [{"datasetId": ds_id, "column": {"name": col}}],
        "defaultDataMask": {
            "extraFormData": {},
            "filterState": {},
            "ownState": {},
        },
        "controlValues": {
            "enableEmptyFilter": False,
            "defaultToFirstItem": False,
            "multiSelect": True,
            "searchAllOptions": False,
            "inverseSelection": False,
        },
        "cascadeParentIds": [],
        "scope": {"rootPath": ["ROOT_ID"], "excluded": []},
        "type": "NATIVE_FILTER",
        "description": f"Lọc theo {name}",
    }


def wait_for_superset(max_wait_sec: int = 90) -> bool:
    deadline = time.time() + max_wait_sec
    while time.time() < deadline:
        try:
            with urlopen(f"{SUPERSET_URL}/health", timeout=5) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(3)
    return False


def login() -> str:
    res = _json_request(
        "POST",
        f"{SUPERSET_URL}/api/v1/security/login",
        {
            "username": SUPERSET_USERNAME,
            "password": SUPERSET_PASSWORD,
            "provider": "db",
            "refresh": True,
        },
    )
    return str(res["access_token"])


def ensure_database(token: str) -> int:
    env_vars = _load_db_env()
    db_user = os.getenv("DB_USER", env_vars.get("DB_USER", "postgres"))
    db_password = os.getenv("DB_PASSWORD", env_vars.get("DB_PASSWORD", "20032005"))
    db_port = os.getenv("DB_PORT", env_vars.get("DB_PORT", "5432"))
    db_name = os.getenv("DB_NAME", env_vars.get("DB_NAME", "ceramic_bi_db"))
    db_host = os.getenv("SUPERSET_DB_HOST", "host.docker.internal")
    sqlalchemy_uri = f"postgresql+psycopg2://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"

    existing = _json_request("GET", f"{SUPERSET_URL}/api/v1/database/?q=(page_size:50)", token=token)
    for db in existing.get("result", []):
        if db.get("database_name") == "ceramic_bi_db":
            return int(db["id"])

    created = _json_request(
        "POST",
        f"{SUPERSET_URL}/api/v1/database/",
        {
            "database_name": "ceramic_bi_db",
            "sqlalchemy_uri": sqlalchemy_uri,
            "expose_in_sqllab": True,
            "allow_run_async": False,
        },
        token=token,
    )
    db_id = int(created["id"])
    print(f"Created database ceramic_bi_db (id={db_id})")
    return db_id


def ensure_datasets(token: str, db_id: int) -> dict[str, int]:
    views = [
        "vw_superset_d1_market_overview",
        "vw_superset_d2_taste_analysis",
        "vw_superset_d3_customer_sentiment",
        "vw_superset_d4_supplier_recommendation",
    ]
    existing = _json_request("GET", f"{SUPERSET_URL}/api/v1/dataset/?q=(page_size:100)", token=token)
    by_name = {d["table_name"]: int(d["id"]) for d in existing.get("result", [])}

    ds_ids: dict[str, int] = {}
    for view_name in views:
        if view_name in by_name:
            ds_ids[view_name] = by_name[view_name]
        else:
            created = _json_request(
                "POST",
                f"{SUPERSET_URL}/api/v1/dataset/",
                {
                    "database": db_id,
                    "schema": "public",
                    "table_name": view_name,
                },
                token=token,
            )
            ds_ids[view_name] = int(created["id"])
            print(f"Created dataset {view_name} (id={ds_ids[view_name]})")
    return ds_ids


def ensure_charts(token: str, ds_ids: dict[str, int]) -> dict[str, dict[str, Any]]:
    chart_specs: list[tuple[str, str, str, str, dict[str, Any]]] = [
        # =====================================================================
        # DASHBOARD 1: TỔNG QUAN THỊ TRƯỜNG (4 KPI + 4 Charts + 1 Table = 9)
        # =====================================================================
        (
            "d1_kpi_total_trade",
            "Tổng Quy mô Nhập khẩu (Triệu USD)",
            "big_number_total",
            "vw_superset_d1_market_overview",
            {
                "metric": _simple_metric("trade_value_musd", "SUM", "Tổng kim ngạch (M USD)"),
                "subheader": "UN Comtrade & ITC Trade Map",
                "y_axis_format": "$,.1f",
                "header_font_size": 0.4,
                "subheader_font_size": 0.14,
            },
        ),
        (
            "d1_kpi_avg_growth",
            "Tốc độ Tăng trưởng TB (%)",
            "big_number_total",
            "vw_superset_d1_market_overview",
            {
                "metric": _simple_metric("cagr_or_yoy_pct", "AVG", "Tăng trưởng TB (%)"),
                "subheader": "CAGR / YoY trung bình các thị trường",
                "y_axis_format": "+,.1f",
                "header_font_size": 0.4,
                "subheader_font_size": 0.14,
            },
        ),
        (
            "d1_kpi_total_weight",
            "Tổng Sản lượng Giao dịch (KG)",
            "big_number_total",
            "vw_superset_d1_market_overview",
            {
                "metric": _simple_metric("net_weight_kg", "SUM", "Sản lượng (KG)"),
                "subheader": "Khối lượng xuất nhập khẩu gốm sứ",
                "y_axis_format": ",.0f",
                "header_font_size": 0.4,
                "subheader_font_size": 0.14,
            },
        ),
        (
            "d1_kpi_google_trends",
            "Điểm Google Trends Trung bình",
            "big_number_total",
            "vw_superset_d1_market_overview",
            {
                "metric": _simple_metric("search_interest_score", "AVG", "Google Trends"),
                "subheader": "Mức độ quan tâm tìm kiếm quốc tế",
                "y_axis_format": ",.2f",
                "header_font_size": 0.4,
                "subheader_font_size": 0.14,
            },
        ),
        (
            "d1_yearly_trend_line",
            "Xu hướng Kim ngạch Nhập khẩu Theo Năm & Nhóm Sản phẩm (Triệu USD)",
            "echarts_area",
            "vw_superset_d1_market_overview",
            {
                "x_axis": "year",
                "groupby": ["category_name_vi"],
                "metrics": [_simple_metric("trade_value_musd", "SUM", "Kim ngạch (M USD)")],
                "show_legend": True,
                "rich_tooltip": True,
                "markerEnabled": True,
                "area": True,
                "opacity": 0.25,
                "color_scheme": "supersetColors",
            },
        ),
        (
            "d1_market_share_donut",
            "Cơ cấu Thị phần Top 8 Quốc gia",
            "pie",
            "vw_superset_d1_market_overview",
            {
                "groupby": ["country_name"],
                "metric": _simple_metric("trade_value_musd", "SUM", "Kim ngạch (M USD)"),
                "donut": True,
                "innerRadius": 55,
                "outerRadius": 80,
                "show_labels": True,
                "show_legend": True,
                "row_limit": 8,
                "color_scheme": "supersetColors",
            },
        ),
        (
            "d1_top_markets_bar",
            "So sánh Top 12 Thị trường Nhập khẩu Gốm sứ (Triệu USD)",
            "echarts_timeseries_bar",
            "vw_superset_d1_market_overview",
            {
                "x_axis": "country_name",
                "metrics": [_simple_metric("trade_value_musd", "SUM", "Kim ngạch (M USD)")],
                "row_limit": 12,
                "order_desc": True,
                "orientation": "horizontal",
                "show_value": True,
                "show_legend": False,
                "rich_tooltip": True,
                "color_scheme": "supersetColors",
            },
        ),
        (
            "d1_country_category_bar",
            "Cơ cấu Nhóm Sản phẩm tại Các Thị trường Trọng điểm",
            "echarts_timeseries_bar",
            "vw_superset_d1_market_overview",
            {
                "x_axis": "country_name",
                "groupby": ["category_name_vi"],
                "metrics": [_simple_metric("trade_value_musd", "SUM", "Kim ngạch (M USD)")],
                "stack": "Stack",
                "row_limit": 10,
                "order_desc": True,
                "show_legend": True,
                "rich_tooltip": True,
                "color_scheme": "supersetColors",
            },
        ),
        (
            "d1_market_ranking_table",
            "Bảng Xếp hạng Tiềm năng Thị trường (Kim ngạch, Thị phần & Google Trends)",
            "table",
            "vw_superset_d1_market_overview",
            {
                "query_mode": "aggregate",
                "groupby": ["country_name", "region_continent", "category_name_vi"],
                "metrics": [
                    _simple_metric("trade_value_musd", "SUM", "Kim ngạch (M USD)"),
                    _simple_metric("net_weight_kg", "SUM", "Sản lượng (KG)"),
                    _simple_metric("market_share_pct", "AVG", "Thị phần (%)"),
                    _simple_metric("cagr_or_yoy_pct", "AVG", "Tăng trưởng (%)"),
                    _simple_metric("search_interest_score", "AVG", "Google Trends"),
                ],
                "row_limit": 50,
                "order_desc": True,
                "include_search": True,
                "show_cell_bars": True,
            },
        ),
        # =====================================================================
        # DASHBOARD 2: PHÂN TÍCH THỊ HIẾU (4 KPI + 5 Charts + 1 Table = 10)
        # =====================================================================
        (
            "d2_kpi_avg_price",
            "Giá Bán Lẻ TB Quốc tế (USD)",
            "big_number_total",
            "vw_superset_d2_taste_analysis",
            {
                "metric": _simple_metric("market_price_usd", "AVG", "Giá TB (USD)"),
                "subheader": "Khảo sát Amazon & Etsy",
                "y_axis_format": "$,.2f",
                "header_font_size": 0.4,
                "subheader_font_size": 0.14,
            },
        ),
        (
            "d2_kpi_total_reviews",
            "Tổng Lượt Đánh giá Khảo sát",
            "big_number_total",
            "vw_superset_d2_taste_analysis",
            {
                "metric": _simple_metric("review_count", "SUM", "Tổng Reviews"),
                "subheader": "Phân tích thuộc tính thị hiếu",
                "y_axis_format": ",.0f",
                "header_font_size": 0.4,
                "subheader_font_size": 0.14,
            },
        ),
        (
            "d2_kpi_avg_rating",
            "Điểm Đánh giá Sao Trung bình",
            "big_number_total",
            "vw_superset_d2_taste_analysis",
            {
                "metric": _simple_metric("rating_stars", "AVG", "Điểm Sao TB"),
                "subheader": "Thang điểm 5.0 sao quốc tế",
                "y_axis_format": ",.2f",
                "header_font_size": 0.4,
                "subheader_font_size": 0.14,
            },
        ),
        (
            "d2_kpi_distinct_products",
            "Số Dòng Sản phẩm Quốc tế",
            "big_number_total",
            "vw_superset_d2_taste_analysis",
            {
                "metric": _simple_metric("product_name", "COUNT_DISTINCT", "Số Sản phẩm"),
                "subheader": "Mẫu sản phẩm gốm sứ mục tiêu",
                "y_axis_format": ",.0f",
                "header_font_size": 0.4,
                "subheader_font_size": 0.14,
            },
        ),
        (
            "d2_color_pie",
            "Cơ cấu Màu sắc Gốm sứ Ưa chuộng",
            "pie",
            "vw_superset_d2_taste_analysis",
            {
                "groupby": ["color"],
                "metric": _simple_metric("review_count", "SUM", "Lượt đánh giá"),
                "donut": True,
                "innerRadius": 55,
                "outerRadius": 80,
                "show_labels": True,
                "show_legend": True,
                "row_limit": 8,
                "color_scheme": "supersetColors",
            },
        ),
        (
            "d2_style_bar",
            "Phân bố Phong cách Thiết kế Phổ biến",
            "echarts_timeseries_bar",
            "vw_superset_d2_taste_analysis",
            {
                "x_axis": "style",
                "metrics": [_simple_metric("review_count", "SUM", "Lượt đánh giá")],
                "orientation": "horizontal",
                "order_desc": True,
                "show_value": True,
                "show_legend": False,
                "rich_tooltip": True,
                "color_scheme": "supersetColors",
            },
        ),
        (
            "d2_material_pie",
            "Cơ cấu Chất liệu Gốm sứ",
            "pie",
            "vw_superset_d2_taste_analysis",
            {
                "groupby": ["material"],
                "metric": _simple_metric("review_count", "SUM", "Lượt đánh giá"),
                "donut": True,
                "innerRadius": 55,
                "outerRadius": 80,
                "show_labels": True,
                "show_legend": True,
                "row_limit": 8,
                "color_scheme": "supersetColors",
            },
        ),
        (
            "d2_price_by_category_bar",
            "Giá Bán Lẻ TB Theo Dòng Sản phẩm & Phân khúc (USD)",
            "echarts_timeseries_bar",
            "vw_superset_d2_taste_analysis",
            {
                "x_axis": "category_name_vi",
                "groupby": ["price_segment"],
                "metrics": [_simple_metric("market_price_usd", "AVG", "Giá TB (USD)")],
                "show_legend": True,
                "rich_tooltip": True,
                "color_scheme": "supersetColors",
            },
        ),
        (
            "d2_platform_shape_bar",
            "So sánh Hình dạng Sản phẩm giữa Amazon & Etsy",
            "echarts_timeseries_bar",
            "vw_superset_d2_taste_analysis",
            {
                "x_axis": "shape",
                "groupby": ["platform_source"],
                "metrics": [_simple_metric("review_count", "SUM", "Lượt đánh giá")],
                "stack": "Stack",
                "show_legend": True,
                "rich_tooltip": True,
                "color_scheme": "supersetColors",
            },
        ),
        (
            "d2_taste_matrix_table",
            "Ma trận Tổ hợp Thuộc tính Thịnh hành (Quốc gia, Màu sắc, Phong cách, Giá)",
            "table",
            "vw_superset_d2_taste_analysis",
            {
                "query_mode": "aggregate",
                "groupby": ["country_name", "category_name_vi", "color", "style", "material", "price_segment"],
                "metrics": [
                    _simple_metric("review_count", "SUM", "Số Review"),
                    _simple_metric("rating_stars", "AVG", "Điểm Sao TB"),
                    _simple_metric("market_price_usd", "AVG", "Giá TB (USD)"),
                ],
                "row_limit": 50,
                "order_desc": True,
                "include_search": True,
                "show_cell_bars": True,
            },
        ),
        # =====================================================================
        # DASHBOARD 3: PHÂN TÍCH KHÁCH HÀNG AI/NLP (4 KPI + 4 Charts + 1 Table = 9)
        # =====================================================================
        (
            "d3_kpi_avg_rating",
            "Điểm Đánh giá Sao Trung bình (AI/NLP)",
            "big_number_total",
            "vw_superset_d3_customer_sentiment",
            {
                "metric": _simple_metric("rating_stars", "AVG", "Rating TB"),
                "subheader": "Tổng hợp đánh giá khách hàng quốc tế",
                "y_axis_format": ",.2f",
                "header_font_size": 0.4,
                "subheader_font_size": 0.14,
            },
        ),
        (
            "d3_kpi_total_analyzed",
            "Tổng Lượt Phân tích AI/NLP",
            "big_number_total",
            "vw_superset_d3_customer_sentiment",
            {
                "metric": _simple_metric("review_count", "SUM", "Tổng lượt phân tích"),
                "subheader": "Mô hình CalibratedLinearSVC + ABSA",
                "y_axis_format": ",.0f",
                "header_font_size": 0.4,
                "subheader_font_size": 0.14,
            },
        ),
        (
            "d3_kpi_positive_count",
            "Phản hồi Tích cực (Positive)",
            "big_number_total",
            "vw_superset_d3_customer_sentiment",
            {
                "metric": _simple_metric("positive_review_flag", "SUM", "Tích cực"),
                "subheader": "Số lượt đánh giá tích cực",
                "y_axis_format": ",.0f",
                "header_font_size": 0.4,
                "subheader_font_size": 0.14,
            },
        ),
        (
            "d3_kpi_negative_count",
            "Phản hồi Tiêu cực (Negative)",
            "big_number_total",
            "vw_superset_d3_customer_sentiment",
            {
                "metric": _simple_metric("negative_review_flag", "SUM", "Tiêu cực"),
                "subheader": "Cần ưu tiên cải thiện chất lượng & đóng gói",
                "y_axis_format": ",.0f",
                "header_font_size": 0.4,
                "subheader_font_size": 0.14,
            },
        ),
        (
            "d3_sentiment_pie",
            "Tỷ lệ Cảm xúc Khách hàng (Tích cực / Trung lập / Tiêu cực)",
            "pie",
            "vw_superset_d3_customer_sentiment",
            {
                "groupby": ["sentiment_label"],
                "metric": _simple_metric("review_count", "SUM", "Số lượt phân tích"),
                "donut": True,
                "innerRadius": 55,
                "outerRadius": 80,
                "show_labels": True,
                "show_legend": True,
                "color_scheme": "supersetColors",
            },
        ),
        (
            "d3_sentiment_by_country",
            "Phân bố Cảm xúc AI/NLP Theo Thị trường Quốc gia",
            "echarts_timeseries_bar",
            "vw_superset_d3_customer_sentiment",
            {
                "x_axis": "country_name",
                "groupby": ["sentiment_label"],
                "metrics": [_simple_metric("review_count", "SUM", "Số lượt đánh giá")],
                "stack": "Stack",
                "show_legend": True,
                "rich_tooltip": True,
                "color_scheme": "supersetColors",
            },
        ),
        (
            "d3_aspect_sentiment_bar",
            "Phân tích Khía cạnh Khen / Chê (ABSA: Đóng gói, Men sứ, Thiết kế...)",
            "echarts_timeseries_bar",
            "vw_superset_d3_customer_sentiment",
            {
                "x_axis": "aspect_category",
                "groupby": ["aspect_sentiment"],
                "metrics": [_simple_metric("review_count", "SUM", "Số lần nhắc đến")],
                "orientation": "horizontal",
                "stack": "Stack",
                "show_legend": True,
                "rich_tooltip": True,
                "color_scheme": "supersetColors",
            },
        ),
        (
            "d3_sentiment_by_category",
            "Phân bố Cảm xúc Theo Dòng Sản phẩm Gốm sứ",
            "echarts_timeseries_bar",
            "vw_superset_d3_customer_sentiment",
            {
                "x_axis": "category_name_vi",
                "groupby": ["sentiment_label"],
                "metrics": [_simple_metric("review_count", "SUM", "Số lượt đánh giá")],
                "stack": "Stack",
                "show_legend": True,
                "rich_tooltip": True,
                "color_scheme": "supersetColors",
            },
        ),
        (
            "d3_aspect_table",
            "Bảng Tổng hợp Khía cạnh Khen / Chê (ABSA) Theo Sàn TMĐT",
            "table",
            "vw_superset_d3_customer_sentiment",
            {
                "query_mode": "aggregate",
                "groupby": ["aspect_category", "aspect_sentiment", "platform_source", "category_name_vi"],
                "metrics": [
                    _simple_metric("review_count", "SUM", "Số lần nhắc đến"),
                    _simple_metric("rating_stars", "AVG", "Điểm Sao TB"),
                    _simple_metric("sentiment_score", "AVG", "Điểm Cảm xúc"),
                ],
                "row_limit": 50,
                "order_desc": True,
                "include_search": True,
                "show_cell_bars": True,
            },
        ),
        # =====================================================================
        # DASHBOARD 4: SẢN PHẨM & NHÀ CUNG CẤP (4 KPI + 4 Charts + 1 Table = 9)
        # =====================================================================
        (
            "d4_kpi_avg_match",
            "Điểm Khớp Thị trường TB (%)",
            "big_number_total",
            "vw_superset_d4_supplier_recommendation",
            {
                "metric": _simple_metric("overall_matching_score", "AVG", "Điểm Khớp TB"),
                "subheader": "Mức độ phù hợp sản phẩm VN với quốc tế",
                "y_axis_format": ",.1f",
                "header_font_size": 0.4,
                "subheader_font_size": 0.14,
            },
        ),
        (
            "d4_kpi_avg_margin",
            "Biên Lợi nhuận Gộp Dự kiến (%)",
            "big_number_total",
            "vw_superset_d4_supplier_recommendation",
            {
                "metric": _simple_metric("estimated_margin_pct", "AVG", "Biên LN (%)"),
                "subheader": "Ước tính biên lợi nhuận xuất khẩu",
                "y_axis_format": ",.1f",
                "header_font_size": 0.4,
                "subheader_font_size": 0.14,
            },
        ),
        (
            "d4_kpi_avg_domestic_price",
            "Giá Nhập Nội địa TB (USD)",
            "big_number_total",
            "vw_superset_d4_supplier_recommendation",
            {
                "metric": _simple_metric("domestic_price_usd", "AVG", "Giá Nhập (USD)"),
                "subheader": "Minh Long I • Bát Tràng • Thế Giới Gốm",
                "y_axis_format": "$,.2f",
                "header_font_size": 0.4,
                "subheader_font_size": 0.14,
            },
        ),
        (
            "d4_kpi_avg_lead_time",
            "Thời gian Giao hàng TB (Ngày)",
            "big_number_total",
            "vw_superset_d4_supplier_recommendation",
            {
                "metric": _simple_metric("avg_lead_time_days", "AVG", "Giao hàng TB (Ngày)"),
                "subheader": "Cam kết thời gian giao hàng từ xưởng nội địa",
                "y_axis_format": ",.1f",
                "header_font_size": 0.4,
                "subheader_font_size": 0.14,
            },
        ),
        (
            "d4_margin_bar",
            "So sánh Biên Lợi nhuận & Điểm Khớp Theo Nhà cung cấp Nội địa",
            "echarts_timeseries_bar",
            "vw_superset_d4_supplier_recommendation",
            {
                "x_axis": "supplier_name",
                "metrics": [
                    _simple_metric("estimated_margin_pct", "AVG", "Biên Lợi nhuận (%)"),
                    _simple_metric("overall_matching_score", "AVG", "Điểm Khớp Thị trường"),
                    _simple_metric("attribute_match_score", "AVG", "Khớp Thuộc tính"),
                ],
                "show_legend": True,
                "rich_tooltip": True,
                "color_scheme": "supersetColors",
            },
        ),
        (
            "d4_supplier_catalog_donut",
            "Cơ cấu Danh mục Sản phẩm Nội địa Theo Nhà cung cấp",
            "pie",
            "vw_superset_d4_supplier_recommendation",
            {
                "groupby": ["supplier_name"],
                "metric": _simple_metric("product_name", "COUNT_DISTINCT", "Số Mẫu Sản phẩm"),
                "donut": True,
                "innerRadius": 55,
                "outerRadius": 80,
                "show_labels": True,
                "show_legend": True,
                "color_scheme": "supersetColors",
            },
        ),
        (
            "d4_price_by_category_bar",
            "Mặt bằng Giá Nhập Nội địa (USD) Theo Dòng Sản phẩm & Nhà cung cấp",
            "echarts_timeseries_bar",
            "vw_superset_d4_supplier_recommendation",
            {
                "x_axis": "category_name_vi",
                "groupby": ["supplier_name"],
                "metrics": [_simple_metric("domestic_price_usd", "AVG", "Giá Nhập TB (USD)")],
                "show_legend": True,
                "rich_tooltip": True,
                "color_scheme": "supersetColors",
            },
        ),
        (
            "d4_category_match_bar",
            "Điểm Khớp Thị trường Theo Dòng Sản phẩm & Nhà cung cấp",
            "echarts_timeseries_bar",
            "vw_superset_d4_supplier_recommendation",
            {
                "x_axis": "category_name_vi",
                "groupby": ["supplier_name"],
                "metrics": [_simple_metric("overall_matching_score", "AVG", "Điểm Khớp TB")],
                "show_legend": True,
                "rich_tooltip": True,
                "color_scheme": "supersetColors",
            },
        ),
        (
            "d4_supplier_matching_table",
            "Bảng Đối chiếu Sản phẩm Nội địa, Năng lực Xưởng & Độ Khớp Thị trường",
            "table",
            "vw_superset_d4_supplier_recommendation",
            {
                "query_mode": "aggregate",
                "groupby": ["country_name", "supplier_name", "category_name_vi", "product_name"],
                "metrics": [
                    _simple_metric("overall_matching_score", "AVG", "Điểm Khớp (%)"),
                    _simple_metric("estimated_margin_pct", "AVG", "Biên LN (%)"),
                    _simple_metric("domestic_price_usd", "AVG", "Giá Nhập (USD)"),
                    _simple_metric("avg_lead_time_days", "AVG", "Giao hàng (Ngày)"),
                    _simple_metric("supplier_monthly_capacity", "MAX", "Công suất (SP/Tháng)"),
                ],
                "row_limit": 50,
                "order_desc": True,
                "include_search": True,
                "show_cell_bars": True,
            },
        ),
    ]

    existing = _json_request("GET", f"{SUPERSET_URL}/api/v1/chart/?q=(page_size:200)", token=token)
    by_key = {
        (c["slice_name"], int(c["datasource_id"])): int(c["id"])
        for c in existing.get("result", [])
        if c.get("datasource_id") is not None
    }

    charts_map: dict[str, dict[str, Any]] = {}
    for slug, title, viz_type, ds_name, params in chart_specs:
        ds_id = ds_ids[ds_name]
        full_params = {
            **params,
            "datasource": f"{ds_id}__table",
            "viz_type": viz_type,
        }
        payload = {
            "slice_name": title,
            "viz_type": viz_type,
            "datasource_id": ds_id,
            "datasource_type": "table",
            "params": json.dumps(full_params, ensure_ascii=False),
        }
        key = (title, ds_id)
        if key in by_key:
            cid = by_key[key]
            _json_request("PUT", f"{SUPERSET_URL}/api/v1/chart/{cid}", payload, token=token)
        else:
            created = _json_request("POST", f"{SUPERSET_URL}/api/v1/chart/", payload, token=token)
            cid = int(created["id"])
            by_key[key] = cid
        charts_map[slug] = {"id": cid, "title": title}

    print(f"Ensured {len(charts_map)} Superset charts.")
    return charts_map


def ensure_dashboards_and_embed(
    token: str,
    ds_ids: dict[str, int],
    charts_map: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    d1_ds = ds_ids["vw_superset_d1_market_overview"]
    d2_ds = ds_ids["vw_superset_d2_taste_analysis"]
    d3_ds = ds_ids["vw_superset_d3_customer_sentiment"]
    d4_ds = ds_ids["vw_superset_d4_supplier_recommendation"]

    dashboard_specs: list[tuple[str, str, list[list[tuple[str, int, int]]], list[dict[str, Any]]]] = [
        (
            "d1_tong_quan_thi_truong",
            "KilnScope D1 - Tổng quan Thị trường Xuất khẩu",
            [
                # Row 1: 4 KPI Cards (3 cols each = 12)
                [
                    ("d1_kpi_total_trade", 3, 22),
                    ("d1_kpi_avg_growth", 3, 22),
                    ("d1_kpi_total_weight", 3, 22),
                    ("d1_kpi_google_trends", 3, 22),
                ],
                # Row 2: Trend Area (8) + Market Share Donut (4)
                [
                    ("d1_yearly_trend_line", 8, 46),
                    ("d1_market_share_donut", 4, 46),
                ],
                # Row 3: Top 12 Horizontal Bar (6) + Stacked Category Bar (6)
                [
                    ("d1_top_markets_bar", 6, 46),
                    ("d1_country_category_bar", 6, 46),
                ],
                # Row 4: Full Ranking Table (12)
                [
                    ("d1_market_ranking_table", 12, 52),
                ],
            ],
            [
                _native_filter("NATIVE_FILTER-d1-year", "Năm", d1_ds, "year"),
                _native_filter("NATIVE_FILTER-d1-country", "Quốc gia", d1_ds, "country_name"),
                _native_filter("NATIVE_FILTER-d1-cat", "Nhóm sản phẩm", d1_ds, "category_name_vi"),
            ],
        ),
        (
            "d2_phan_tich_thi_hieu",
            "KilnScope D2 - Phân tích Thị hiếu & Thuộc tính",
            [
                # Row 1: 4 KPI Cards
                [
                    ("d2_kpi_avg_price", 3, 22),
                    ("d2_kpi_total_reviews", 3, 22),
                    ("d2_kpi_avg_rating", 3, 22),
                    ("d2_kpi_distinct_products", 3, 22),
                ],
                # Row 2: Color Donut (4) + Style Bar (4) + Material Donut (4)
                [
                    ("d2_color_pie", 4, 44),
                    ("d2_style_bar", 4, 44),
                    ("d2_material_pie", 4, 44),
                ],
                # Row 3: Price by Category (6) + Platform vs Shape (6)
                [
                    ("d2_price_by_category_bar", 6, 46),
                    ("d2_platform_shape_bar", 6, 46),
                ],
                # Row 4: Taste Matrix Table (12)
                [
                    ("d2_taste_matrix_table", 12, 52),
                ],
            ],
            [
                _native_filter("NATIVE_FILTER-d2-country", "Quốc gia", d2_ds, "country_name"),
                _native_filter("NATIVE_FILTER-d2-cat", "Nhóm sản phẩm", d2_ds, "category_name_vi"),
                _native_filter("NATIVE_FILTER-d2-color", "Màu sắc", d2_ds, "color"),
                _native_filter("NATIVE_FILTER-d2-style", "Phong cách", d2_ds, "style"),
            ],
        ),
        (
            "d3_phan_tich_khach_hang",
            "KilnScope D3 - Phân tích Cảm xúc Khách hàng (AI/NLP)",
            [
                # Row 1: 4 KPI Cards
                [
                    ("d3_kpi_avg_rating", 3, 22),
                    ("d3_kpi_total_analyzed", 3, 22),
                    ("d3_kpi_positive_count", 3, 22),
                    ("d3_kpi_negative_count", 3, 22),
                ],
                # Row 2: Sentiment Donut (5) + Sentiment by Country (7)
                [
                    ("d3_sentiment_pie", 5, 46),
                    ("d3_sentiment_by_country", 7, 46),
                ],
                # Row 3: ABSA Aspect Sentiment (6) + Sentiment by Category (6)
                [
                    ("d3_aspect_sentiment_bar", 6, 46),
                    ("d3_sentiment_by_category", 6, 46),
                ],
                # Row 4: ABSA Aspect Table (12)
                [
                    ("d3_aspect_table", 12, 52),
                ],
            ],
            [
                _native_filter("NATIVE_FILTER-d3-country", "Quốc gia", d3_ds, "country_name"),
                _native_filter("NATIVE_FILTER-d3-sentiment", "Cảm xúc AI/NLP", d3_ds, "sentiment_label"),
                _native_filter("NATIVE_FILTER-d3-platform", "Sàn TMĐT", d3_ds, "platform_source"),
            ],
        ),
        (
            "d4_ncc_va_de_xuat_dat_hang",
            "KilnScope D4 - Sản phẩm Nội địa & Nhà cung cấp",
            [
                # Row 1: 4 KPI Cards
                [
                    ("d4_kpi_avg_match", 3, 22),
                    ("d4_kpi_avg_margin", 3, 22),
                    ("d4_kpi_avg_domestic_price", 3, 22),
                    ("d4_kpi_avg_lead_time", 3, 22),
                ],
                # Row 2: Margin & Match Bar (7) + Supplier Catalog Donut (5)
                [
                    ("d4_margin_bar", 7, 46),
                    ("d4_supplier_catalog_donut", 5, 46),
                ],
                # Row 3: Domestic Price by Category (6) + Match Score by Category (6)
                [
                    ("d4_price_by_category_bar", 6, 46),
                    ("d4_category_match_bar", 6, 46),
                ],
                # Row 4: Full Supplier Matching Table (12)
                [
                    ("d4_supplier_matching_table", 12, 52),
                ],
            ],
            [
                _native_filter("NATIVE_FILTER-d4-country", "Thị trường đích", d4_ds, "country_name"),
                _native_filter("NATIVE_FILTER-d4-supplier", "Nhà cung cấp", d4_ds, "supplier_name"),
                _native_filter("NATIVE_FILTER-d4-cat", "Nhóm sản phẩm", d4_ds, "category_name_vi"),
            ],
        ),
    ]

    existing = _json_request("GET", f"{SUPERSET_URL}/api/v1/dashboard/?q=(page_size:100)", token=token)
    by_slug = {str(d.get("slug") or ""): int(d["id"]) for d in existing.get("result", [])}

    manifest_items: list[dict[str, Any]] = []
    for slug, title, rows_spec, native_filters in dashboard_specs:
        row_ids = [f"ROW-{r_idx}" for r_idx in range(1, len(rows_spec) + 1)]
        pos: dict[str, Any] = {
            "DASHBOARD_VERSION_KEY": "v2",
            "ROOT_ID": {"type": "ROOT", "id": "ROOT_ID", "children": ["GRID_ID"]},
            "GRID_ID": {"type": "GRID", "id": "GRID_ID", "children": row_ids},
            "HEADER_ID": {"id": "HEADER_ID", "type": "HEADER", "meta": {"text": title}},
        }

        chart_ids_in_dash: list[int] = []
        chart_idx = 1
        for r_idx, row_charts in enumerate(rows_spec, start=1):
            row_id = f"ROW-{r_idx}"
            row_children: list[str] = []
            for c_slug, width, height in row_charts:
                c_info = charts_map[c_slug]
                cid = int(c_info["id"])
                chart_ids_in_dash.append(cid)
                node_id = f"CHART-{chart_idx}"
                row_children.append(node_id)
                pos[node_id] = {
                    "type": "CHART",
                    "id": node_id,
                    "children": [],
                    "parents": ["ROOT_ID", "GRID_ID", row_id],
                    "meta": {
                        "width": width,
                        "height": height,
                        "chartId": cid,
                        "sliceName": c_info["title"],
                        "uuid": str(uuid.uuid5(uuid.NAMESPACE_DNS, f"kilnscope.{slug}.{c_slug}")),
                    },
                }
                chart_idx += 1
            pos[row_id] = {
                "type": "ROW",
                "id": row_id,
                "children": row_children,
                "parents": ["ROOT_ID", "GRID_ID"],
                "meta": {"background": "BACKGROUND_TRANSPARENT"},
            }

        payload = {
            "dashboard_title": title,
            "slug": slug,
            "published": True,
            "css": KILNSCOPE_DASHBOARD_CSS,
            "position_json": json.dumps(pos, ensure_ascii=False),
            "json_metadata": json.dumps(
                {
                    "timed_refresh_immune_slices": [],
                    "expanded_slices": {},
                    "refresh_frequency": 0,
                    "color_scheme": "supersetColors",
                    "cross_filters_enabled": True,
                    "native_filter_configuration": native_filters,
                },
                ensure_ascii=False,
            ),
        }

        if slug in by_slug:
            dash_id = by_slug[slug]
            _json_request("PUT", f"{SUPERSET_URL}/api/v1/dashboard/{dash_id}", payload, token=token)
        else:
            created = _json_request("POST", f"{SUPERSET_URL}/api/v1/dashboard/", payload, token=token)
            dash_id = int(created["id"])

        for cid in chart_ids_in_dash:
            try:
                _json_request(
                    "PUT",
                    f"{SUPERSET_URL}/api/v1/chart/{cid}",
                    {"dashboards": [dash_id]},
                    token=token,
                )
            except HTTPError:
                pass

        embedded_uuid = None
        for method in ("GET", "POST", "PUT"):
            try:
                emb = _json_request(
                    method,
                    f"{SUPERSET_URL}/api/v1/dashboard/{dash_id}/embedded",
                    {"allowed_domains": ALLOWED_DOMAINS} if method != "GET" else None,
                    token=token,
                )
                embedded_uuid = emb.get("result", {}).get("uuid")
                if embedded_uuid:
                    break
            except HTTPError:
                continue

        manifest_items.append(
            {
                "id": dash_id,
                "slug": slug,
                "title": title,
                "embeddedId": embedded_uuid,
                "directUrl": f"{SUPERSET_URL}/superset/dashboard/{slug}/",
            }
        )

    MANIFEST_PATH.write_text(
        json.dumps({"supersetUrl": SUPERSET_URL, "dashboards": manifest_items}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return manifest_items


def provision_all(token: str) -> list[dict[str, Any]]:
    db_id = ensure_database(token)
    ds_ids = ensure_datasets(token, db_id)
    charts_map = ensure_charts(token, ds_ids)
    return ensure_dashboards_and_embed(token, ds_ids, charts_map)


def main() -> int:
    print(f"Checking Apache Superset at {SUPERSET_URL} ...")
    if not wait_for_superset(max_wait_sec=90):
        print(f"ERROR: Superset is not reachable at {SUPERSET_URL}", file=sys.stderr)
        return 1

    token = login()
    items = provision_all(token)
    print(f"Provisioned {len(items)} rich embedded dashboards -> {MANIFEST_PATH}")
    for item in items:
        print(f"  - [{item['id']}] {item['title']} | embeddedId={item['embeddedId']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
