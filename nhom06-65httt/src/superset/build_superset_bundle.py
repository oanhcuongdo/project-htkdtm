"""
Tao goi Import chuan Apache Superset Assets v1 (`kilnscope_superset_dashboards.zip`)
chua Database connection (`ceramic_bi_db`), 4 Datasets (`vw_superset_d1..d4`),
16 Charts (Big Number, Bar, Line, Pie, Table) va 4 Dashboards de nhap truc tiep
qua UI hoac script tu dong (`provision_superset.py`).

Cach chay:
  python build_superset_bundle.py
"""

from __future__ import annotations

import json
import os
import uuid
import zipfile
from pathlib import Path


def deterministic_uuid(name: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"kilnscope.nhom06.65httt.{name}"))


def _load_db_env() -> dict[str, str]:
    """Doc thong tin ket noi PostgreSQL tu src/backend/.env neu co."""
    env_vars: dict[str, str] = {}
    superset_dir = Path(__file__).resolve().parent
    backend_env = superset_dir.parent / "backend" / ".env"
    if backend_env.exists():
        for raw_line in backend_env.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env_vars[k.strip()] = v.strip().strip('"').strip("'")
    return env_vars


DB_UUID = deterministic_uuid("db_ceramic_bi_db")

DATASETS: list[tuple[str, str, list[tuple[str, str]]]] = [
    (
        "vw_superset_d1_market_overview",
        "D1 - Tong quan thi truong",
        [
            ("year", "INTEGER"),
            ("quarter", "INTEGER"),
            ("period_quarter", "VARCHAR"),
            ("country_code", "VARCHAR"),
            ("country_name", "VARCHAR"),
            ("region_continent", "VARCHAR"),
            ("is_key_market", "BOOLEAN"),
            ("category_code", "VARCHAR"),
            ("category_name_vi", "VARCHAR"),
            ("hs_code", "VARCHAR"),
            ("trade_flow", "VARCHAR"),
            ("trade_value_usd", "NUMERIC"),
            ("trade_value_musd", "NUMERIC"),
            ("net_weight_kg", "NUMERIC"),
            ("market_share_pct", "NUMERIC"),
            ("cagr_or_yoy_pct", "NUMERIC"),
            ("search_interest_score", "NUMERIC"),
            ("keyword_breakout_pct", "NUMERIC"),
        ],
    ),
    (
        "vw_superset_d2_taste_analysis",
        "D2 - Phan tich thi hieu",
        [
            ("year", "INTEGER"),
            ("country_code", "VARCHAR"),
            ("country_name", "VARCHAR"),
            ("category_code", "VARCHAR"),
            ("category_name_vi", "VARCHAR"),
            ("product_name", "VARCHAR"),
            ("color", "VARCHAR"),
            ("shape", "VARCHAR"),
            ("material", "VARCHAR"),
            ("style", "VARCHAR"),
            ("price_segment", "VARCHAR"),
            ("is_dishwasher_safe", "BOOLEAN"),
            ("is_heat_resistant", "BOOLEAN"),
            ("platform_source", "VARCHAR"),
            ("rating_stars", "NUMERIC"),
            ("market_price_usd", "NUMERIC"),
            ("review_count", "INTEGER"),
        ],
    ),
    (
        "vw_superset_d3_customer_sentiment",
        "D3 - Phan tich khach hang AI/NLP",
        [
            ("year", "INTEGER"),
            ("quarter", "INTEGER"),
            ("country_code", "VARCHAR"),
            ("country_name", "VARCHAR"),
            ("category_code", "VARCHAR"),
            ("category_name_vi", "VARCHAR"),
            ("platform_source", "VARCHAR"),
            ("sentiment_label", "VARCHAR"),
            ("aspect_category", "VARCHAR"),
            ("aspect_sentiment", "VARCHAR"),
            ("rating_stars", "NUMERIC"),
            ("sentiment_score", "NUMERIC"),
            ("review_count", "INTEGER"),
            ("positive_review_flag", "INTEGER"),
            ("negative_review_flag", "INTEGER"),
        ],
    ),
    (
        "vw_superset_d4_supplier_recommendation",
        "D4 - San pham Noi dia & Nha cung cap",
        [
            ("year", "INTEGER"),
            ("quarter", "INTEGER"),
            ("country_code", "VARCHAR"),
            ("country_name", "VARCHAR"),
            ("category_code", "VARCHAR"),
            ("category_name_vi", "VARCHAR"),
            ("product_name", "VARCHAR"),
            ("color", "VARCHAR"),
            ("material", "VARCHAR"),
            ("style", "VARCHAR"),
            ("supplier_code", "VARCHAR"),
            ("supplier_name", "VARCHAR"),
            ("specialization", "VARCHAR"),
            ("avg_lead_time_days", "INTEGER"),
            ("reliability_rating", "NUMERIC"),
            ("domestic_price_vnd", "NUMERIC"),
            ("domestic_price_usd", "NUMERIC"),
            ("supplier_monthly_capacity", "INTEGER"),
            ("attribute_match_score", "NUMERIC"),
            ("market_demand_score", "NUMERIC"),
            ("estimated_margin_pct", "NUMERIC"),
            ("overall_matching_score", "NUMERIC"),
            ("recommended_order_qty", "INTEGER"),
            ("estimated_total_cost_vnd", "NUMERIC"),
        ],
    ),
]


def _simple_metric(col: str, agg: str, label: str | None = None) -> dict:
    return {
        "expressionType": "SIMPLE",
        "column": {"column_name": col},
        "aggregate": agg,
        "label": label or f"{agg}({col})",
    }


def build_bundle(out_zip: Path) -> None:
    env_vars = _load_db_env()
    db_user = os.getenv("DB_USER", env_vars.get("DB_USER", "postgres"))
    db_password = os.getenv("DB_PASSWORD", env_vars.get("DB_PASSWORD", "20032005"))
    db_port = os.getenv("DB_PORT", env_vars.get("DB_PORT", "5432"))
    db_name = os.getenv("DB_NAME", env_vars.get("DB_NAME", "ceramic_bi_db"))
    # Trong Docker container, PostgreSQL chay tren may host duoc truy cap qua host.docker.internal
    db_host = os.getenv("SUPERSET_DB_HOST", "host.docker.internal")
    sqlalchemy_uri = f"postgresql+psycopg2://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"

    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        root = "kilnscope_superset_export"

        # 1. metadata.yaml
        zf.writestr(
            f"{root}/metadata.yaml",
            "version: 1.0.0\ntype: Dashboard\ntimestamp: '2026-12-13T00:00:00.000000+00:00'\n",
        )

        # 2. Database definition
        zf.writestr(
            f"{root}/databases/ceramic_bi_db.yaml",
            (
                f"database_name: ceramic_bi_db\n"
                f"sqlalchemy_uri: {sqlalchemy_uri}\n"
                f"cache_timeout: null\n"
                f"expose_in_sqllab: true\n"
                f"allow_run_async: false\n"
                f"allow_ctas: false\n"
                f"allow_cvas: false\n"
                f"allow_dml: false\n"
                f"allow_csv_upload: false\n"
                f"extra:\n"
                f"  allows_virtual_table_explore: true\n"
                f"uuid: {DB_UUID}\n"
                f"version: 1.0.0\n"
            ),
        )

        # 3. Datasets
        ds_uuids: dict[str, str] = {}
        for view_name, desc, cols in DATASETS:
            ds_uuid = deterministic_uuid(f"ds_{view_name}")
            ds_uuids[view_name] = ds_uuid
            col_lines = ["columns:"]
            for cname, ctype in cols:
                col_lines.append(f"- column_name: {cname}")
                col_lines.append(f"  type: {ctype}")
                col_lines.append("  groupby: true")
                col_lines.append("  filterable: true")
            zf.writestr(
                f"{root}/datasets/ceramic_bi_db/{view_name}.yaml",
                (
                    f"table_name: {view_name}\n"
                    f"main_dttm_col: null\n"
                    f"description: {desc}\n"
                    f"schema: public\n"
                    f"sql: null\n"
                    f"database_uuid: {DB_UUID}\n"
                    f"uuid: {ds_uuid}\n"
                    f"version: 1.0.0\n"
                    + "\n".join(col_lines)
                    + "\n"
                ),
            )

        # 4. Charts (4 rich charts per Dashboard = 16 charts total)
        charts = [
            # --- DASHBOARD 1: Market Overview ---
            (
                "d1_kpi_total_trade",
                "Tổng Quy mô Thương mại Gốm sứ (Triệu USD)",
                "big_number_total",
                "vw_superset_d1_market_overview",
                {
                    "metric": _simple_metric("trade_value_musd", "SUM", "Tổng kim ngạch (Triệu USD)"),
                    "subheader": "Dữ liệu UN Comtrade & ITC Trade Map (ceramic_bi_db)",
                    "y_axis_format": ",.2f",
                    "header_font_size": 0.4,
                    "subheader_font_size": 0.15,
                },
            ),
            (
                "d1_top_markets_bar",
                "Top 12 Thị trường Nhập khẩu Gốm sứ (Triệu USD)",
                "echarts_timeseries_bar",
                "vw_superset_d1_market_overview",
                {
                    "x_axis": "country_name",
                    "metrics": [_simple_metric("trade_value_musd", "SUM", "Kim ngạch (Triệu USD)")],
                    "row_limit": 12,
                    "order_desc": True,
                    "show_legend": False,
                    "rich_tooltip": True,
                    "color_scheme": "supersetColors",
                },
            ),
            (
                "d1_yearly_trend_line",
                "Xu hướng Kim ngạch Theo Năm & Nhóm Sản phẩm",
                "echarts_timeseries_line",
                "vw_superset_d1_market_overview",
                {
                    "x_axis": "year",
                    "groupby": ["category_name_vi"],
                    "metrics": [_simple_metric("trade_value_musd", "SUM", "Kim ngạch (Triệu USD)")],
                    "show_legend": True,
                    "rich_tooltip": True,
                    "markerEnabled": True,
                    "color_scheme": "supersetColors",
                },
            ),
            (
                "d1_market_ranking_table",
                "Bảng Xếp hạng Thị trường & Điểm Google Trends",
                "table",
                "vw_superset_d1_market_overview",
                {
                    "query_mode": "aggregate",
                    "groupby": ["country_name", "region_continent", "category_name_vi"],
                    "metrics": [
                        _simple_metric("trade_value_musd", "SUM", "Kim ngạch (M USD)"),
                        _simple_metric("market_share_pct", "AVG", "Thị phần (%)"),
                        _simple_metric("search_interest_score", "AVG", "Google Trends"),
                    ],
                    "row_limit": 50,
                    "order_desc": True,
                    "include_search": True,
                    "show_cell_bars": True,
                },
            ),
            # --- DASHBOARD 2: Taste Analysis ---
            (
                "d2_kpi_avg_price",
                "Giá Bán Lẻ Quốc tế Trung bình (USD)",
                "big_number_total",
                "vw_superset_d2_taste_analysis",
                {
                    "metric": _simple_metric("market_price_usd", "AVG", "Giá TB Quốc tế (USD)"),
                    "subheader": "Khảo sát Amazon & Etsy (1.693 sản phẩm quốc tế)",
                    "y_axis_format": "$,.2f",
                    "header_font_size": 0.4,
                    "subheader_font_size": 0.15,
                },
            ),
            (
                "d2_color_pie",
                "Cơ cấu Màu sắc Gốm sứ Được Ưa chuộng",
                "pie",
                "vw_superset_d2_taste_analysis",
                {
                    "groupby": ["color"],
                    "metric": _simple_metric("review_count", "SUM", "Lượt đánh giá"),
                    "donut": True,
                    "show_labels": True,
                    "show_legend": True,
                    "row_limit": 10,
                    "color_scheme": "supersetColors",
                },
            ),
            (
                "d2_style_bar",
                "Giá Trung bình theo Phong cách & Chất liệu (USD)",
                "echarts_timeseries_bar",
                "vw_superset_d2_taste_analysis",
                {
                    "x_axis": "style",
                    "groupby": ["material"],
                    "metrics": [_simple_metric("market_price_usd", "AVG", "Giá TB (USD)")],
                    "row_limit": 20,
                    "show_legend": True,
                    "rich_tooltip": True,
                    "color_scheme": "supersetColors",
                },
            ),
            (
                "d2_taste_matrix_table",
                "Chi tiết Thị hiếu theo Quốc gia & Phân khúc Giá",
                "table",
                "vw_superset_d2_taste_analysis",
                {
                    "query_mode": "aggregate",
                    "groupby": ["country_name", "category_name_vi", "color", "style", "price_segment"],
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
            # --- DASHBOARD 3: Customer Sentiment AI/NLP ---
            (
                "d3_kpi_avg_rating",
                "Điểm Đánh giá Sao Trung bình (AI/NLP)",
                "big_number_total",
                "vw_superset_d3_customer_sentiment",
                {
                    "metric": _simple_metric("rating_stars", "AVG", "Rating Trung bình"),
                    "subheader": "Phân tích 1.186 đánh giá & 1.818 khía cạnh ABSA",
                    "y_axis_format": ",.2f",
                    "header_font_size": 0.4,
                    "subheader_font_size": 0.15,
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
                    "show_labels": True,
                    "show_legend": True,
                    "color_scheme": "supersetColors",
                },
            ),
            (
                "d3_sentiment_by_category",
                "Phân bố Cảm xúc AI/NLP theo Dòng Sản phẩm",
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
                "Tổng hợp Khía cạnh Khen / Chê (ABSA)",
                "table",
                "vw_superset_d3_customer_sentiment",
                {
                    "query_mode": "aggregate",
                    "groupby": ["aspect_category", "aspect_sentiment", "platform_source"],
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
            # --- DASHBOARD 4: Suppliers & DSS Order Recommendations ---
            (
                "d4_kpi_avg_match",
                "Điểm Khớp Thị trường Trung bình (%)",
                "big_number_total",
                "vw_superset_d4_supplier_recommendation",
                {
                    "metric": _simple_metric("overall_matching_score", "AVG", "Điểm Khớp TB"),
                    "subheader": "Đối chiếu 3 NCC nội địa (Minh Long I, Bát Tràng, Thế Giới Gốm)",
                    "y_axis_format": ",.1f",
                    "header_font_size": 0.4,
                    "subheader_font_size": 0.15,
                },
            ),
            (
                "d4_margin_bar",
                "Biên Lợi nhuận & Điểm Khớp theo Nhà cung cấp",
                "echarts_timeseries_bar",
                "vw_superset_d4_supplier_recommendation",
                {
                    "x_axis": "supplier_name",
                    "metrics": [
                        _simple_metric("estimated_margin_pct", "AVG", "Biên Lợi nhuận (%)"),
                        _simple_metric("overall_matching_score", "AVG", "Điểm Khớp Thị trường"),
                    ],
                    "show_legend": True,
                    "rich_tooltip": True,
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

        chart_uuids: dict[str, str] = {}
        chart_titles: dict[str, str] = {}
        for slug, title, viz_type, ds_name, params in charts:
            cuuid = deterministic_uuid(f"chart_{slug}")
            chart_uuids[slug] = cuuid
            chart_titles[slug] = title
            full_params = {**params, "viz_type": viz_type}
            zf.writestr(
                f"{root}/charts/{slug}.yaml",
                (
                    f"slice_name: {json.dumps(title, ensure_ascii=False)}\n"
                    f"viz_type: {viz_type}\n"
                    f"params: {json.dumps(full_params, ensure_ascii=False)}\n"
                    f"dataset_uuid: {ds_uuids[ds_name]}\n"
                    f"uuid: {cuuid}\n"
                    f"version: 1.0.0\n"
                ),
            )

        # 5. 4 Dashboards (each with 2 rows: Row 1 = KPI (4 cols) + Chart (8 cols), Row 2 = Chart (6 cols) + Table (6 cols))
        dashboards = [
            (
                "d1_tong_quan_thi_truong",
                "KilnScope D1 - Tổng quan Thị trường Xuất khẩu",
                [
                    ("d1_kpi_total_trade", 4, 38),
                    ("d1_top_markets_bar", 8, 38),
                ],
                [
                    ("d1_yearly_trend_line", 6, 48),
                    ("d1_market_ranking_table", 6, 48),
                ],
            ),
            (
                "d2_phan_tich_thi_hieu",
                "KilnScope D2 - Phân tích Thị hiếu & Thuộc tính",
                [
                    ("d2_kpi_avg_price", 4, 38),
                    ("d2_color_pie", 8, 38),
                ],
                [
                    ("d2_style_bar", 6, 48),
                    ("d2_taste_matrix_table", 6, 48),
                ],
            ),
            (
                "d3_phan_tich_khach_hang",
                "KilnScope D3 - Phân tích Cảm xúc Khách hàng (AI/NLP)",
                [
                    ("d3_kpi_avg_rating", 4, 38),
                    ("d3_sentiment_pie", 8, 38),
                ],
                [
                    ("d3_sentiment_by_category", 6, 48),
                    ("d3_aspect_table", 6, 48),
                ],
            ),
            (
                "d4_ncc_va_de_xuat_dat_hang",
                "KilnScope D4 - Sản phẩm Nội địa & Nhà cung cấp",
                [
                    ("d4_kpi_avg_match", 4, 38),
                    ("d4_margin_bar", 8, 38),
                ],
                [
                    ("d4_price_by_category_bar", 6, 48),
                    ("d4_supplier_matching_table", 6, 48),
                ],
            ),
        ]

        for slug, title, row1_charts, row2_charts in dashboards:
            duuid = deterministic_uuid(f"dash_{slug}")
            pos: dict = {
                "DASHBOARD_VERSION_KEY": "v2",
                "ROOT_ID": {"type": "ROOT", "id": "ROOT_ID", "children": ["GRID_ID"]},
                "GRID_ID": {"type": "GRID", "id": "GRID_ID", "children": ["ROW-1", "ROW-2"]},
            }

            chart_counter = 1
            for row_id, row_specs in [("ROW-1", row1_charts), ("ROW-2", row2_charts)]:
                row_children = []
                for cs, width, height in row_specs:
                    cid = f"CHART-{chart_counter}"
                    row_children.append(cid)
                    pos[cid] = {
                        "type": "CHART",
                        "id": cid,
                        "children": [],
                        "meta": {
                            "width": width,
                            "height": height,
                            "chartId": chart_counter,
                            "uuid": chart_uuids[cs],
                            "sliceName": chart_titles[cs],
                        },
                    }
                    chart_counter += 1
                pos[row_id] = {
                    "type": "ROW",
                    "id": row_id,
                    "children": row_children,
                    "meta": {"background": "BACKGROUND_TRANSPARENT"},
                }

            zf.writestr(
                f"{root}/dashboards/{slug}.yaml",
                (
                    f"dashboard_title: {json.dumps(title, ensure_ascii=False)}\n"
                    f"description: KilnScope Nhom 06 - 65HTTT\n"
                    f"slug: {slug}\n"
                    f"published: true\n"
                    f"uuid: {duuid}\n"
                    f"position: {json.dumps(pos, ensure_ascii=False)}\n"
                    f"metadata: {json.dumps({'timed_refresh_immune_slices': [], 'expanded_slices': {}, 'refresh_frequency': 0, 'color_scheme': 'supersetColors', 'cross_filters_enabled': True}, ensure_ascii=False)}\n"
                    f"version: 1.0.0\n"
                ),
            )


if __name__ == "__main__":
    output_path = Path(__file__).resolve().parent / "kilnscope_superset_dashboards.zip"
    build_bundle(output_path)
    print(f"Generated Apache Superset bundle: {output_path}")
