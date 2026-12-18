"""Quan ly ket noi CSDL PostgreSQL (ceramic_bi_db) va truy van truc tiep 21 bang OLTP & Star Schema."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from typing import Any

from .config import (
    AI_NLP_OUTPUTS_DIR,
    BACKEND_STATE_DIR,
    BackendConfig,
    INTEGRATED_DATA_DIR,
)
from .schemas import DatabaseSchemaStatus, TableSchemaInfo

try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
except ImportError:  # pragma: no cover
    psycopg2 = None
    RealDictCursor = None


# Metadata chuan 21 bang (13 bang OLTP ERD + 8 bang OLAP Star Schema)
OLTP_TABLES_META: tuple[tuple[str, str, str, list[str]], ...] = (
    (
        "countries",
        "OLTP Master",
        "Danh mục 227 quốc gia/vùng lãnh thổ giao thương gốm sứ quốc tế (UN Comtrade, ITC).",
        ["country_id", "country_code", "country_name", "region_continent", "currency_code", "is_key_market"],
    ),
    (
        "market_regions",
        "OLTP Master",
        "Danh mục 235 bang/vùng lãnh thổ (gồm 51 bang Hoa Kỳ) phân tích xu hướng theo vùng địa lý.",
        ["region_id", "country_id", "region_code", "region_name"],
    ),
    (
        "product_categories",
        "OLTP Master",
        "Danh mục 4 dòng sản phẩm gốm sứ chủ lực chuẩn hóa theo mã HS (6911, 6912, 6913).",
        ["category_id", "category_code", "category_name_vi", "category_name_en", "hs_code_mapping"],
    ),
    (
        "trade_statistics",
        "OLTP Transaction",
        "Thống kê thương mại gốm sứ quốc tế (UN Comtrade & ITC Trade Map) với 14 chỉ tiêu kinh tế.",
        [
            "trade_id",
            "reporter_country_id",
            "partner_country_id",
            "year",
            "trade_flow",
            "hs_code",
            "trade_value_usd",
            "fob_value_usd",
            "cif_value_usd",
            "net_weight_kg",
            "market_share_pct",
            "yoy_growth_rate",
        ],
    ),
    (
        "search_trends",
        "OLTP Transaction",
        "Chuỗi thời gian 52 tuần đo lường chỉ số quan tâm tìm kiếm (0-100) từ Google Trends.",
        ["trend_id", "country_id", "region_id", "category_id", "search_term", "week_start_date", "interest_score"],
    ),
    (
        "trending_keywords",
        "OLTP Transaction",
        "Danh mục từ khóa thịnh hành và bứt phá (+140% đến +5.300%) theo thuộc tính sản phẩm.",
        ["keyword_id", "country_id", "category_id", "keyword_text", "related_attribute_type", "growth_pct", "trend_classification"],
    ),
    (
        "market_products",
        "OLTP Transaction",
        "Danh mục sản phẩm gốm sứ quốc tế (Etsy, Amazon) kèm 5 nhóm thuộc tính thị hiếu và phân khúc giá.",
        ["market_product_id", "external_sku", "platform_source", "target_country_id", "category_id", "product_name", "price_usd", "color", "shape", "material", "style"],
    ),
    (
        "customers",
        "OLTP Master",
        "Thông tin người tiêu dùng quốc tế mua và đánh giá sản phẩm trên Amazon và Etsy.",
        ["customer_id", "external_reviewer_id", "reviewer_name", "country_id", "platform_source", "verified_purchase"],
    ),
    (
        "product_reviews",
        "OLTP Transaction",
        "Đánh giá chi tiết (1-5 sao) và nhãn cảm xúc (Positive/Neutral/Negative) từ mô hình AI/NLP.",
        ["review_id", "market_product_id", "customer_id", "rating_stars", "review_title", "review_text", "review_date", "sentiment_label", "sentiment_score"],
    ),
    (
        "review_aspects",
        "OLTP AI/NLP",
        "Kết quả trích xuất khía cạnh khen/chê (Độ bền men, Đóng gói, Chịu nhiệt, Thiết kế, Giá trị).",
        ["aspect_id", "review_id", "aspect_category", "aspect_sentiment", "extracted_phrase"],
    ),
    (
        "suppliers",
        "OLTP Master",
        "Hồ sơ năng lực các cơ sở sản xuất gốm sứ nội địa Việt Nam (Minh Long 1, Bát Tràng, Thế Giới Gốm).",
        ["supplier_id", "supplier_code", "supplier_name", "address", "specialization", "min_monthly_capacity", "max_monthly_capacity", "avg_lead_time_days", "reliability_rating"],
    ),
    (
        "supplier_products",
        "OLTP Transaction",
        "Danh mục sản phẩm gốm sứ nội địa kèm giá nhập (VND/USD), MOQ, chất liệu và phong cách.",
        ["supplier_product_id", "supplier_id", "category_id", "product_code", "product_name", "price_vnd", "price_usd_equiv", "color", "shape", "material", "style", "min_order_qty"],
    ),
    (
        "order_recommendations",
        "OLTP DSS",
        "Kết quả đối chiếu cung - cầu và lưu trữ kế hoạch đặt hàng xuất khẩu khuyến nghị (DSS).",
        ["recommendation_id", "target_country_id", "supplier_product_id", "supplier_id", "attribute_match_score", "market_demand_score", "estimated_margin_pct", "overall_matching_score", "recommended_order_qty", "estimated_total_cost_vnd"],
    ),
)

OLAP_TABLES_META: tuple[tuple[str, str, str, list[str], int], ...] = (
    (
        "fact_market_demand",
        "Fact Table",
        "Lưu trữ kim ngạch thương mại (USD, FOB, CIF), khối lượng tịnh (kg), thị phần, tăng trưởng YoY và chỉ số Google Trends.",
        ["fact_demand_id", "time_key", "market_key", "product_key", "trade_flow", "trade_value_usd", "net_weight_kg", "market_share_pct", "yoy_growth_rate", "search_interest_score"],
        15665,
    ),
    (
        "fact_customer_review",
        "Fact Table",
        "Lưu trữ điểm đánh giá (1-5 sao), điểm tự tin cảm xúc AI/NLP, giá bán quốc tế và cờ khen/chê theo khía cạnh.",
        ["fact_review_id", "time_key", "market_key", "product_key", "aspect_key", "rating_stars", "sentiment_score", "market_price_usd", "positive_review_flag", "negative_review_flag"],
        1818,
    ),
    (
        "fact_supplier_recommendation",
        "Fact Table",
        "Lưu trữ giá nhập nội địa, năng lực cung ứng, điểm phù hợp thị trường (DSS Score) và số lượng đặt hàng đề xuất.",
        ["fact_recommendation_id", "time_key", "market_key", "product_key", "supplier_key", "domestic_price_usd", "attribute_match_score", "overall_matching_score", "recommended_order_qty"],
        0,
    ),
    (
        "dim_time",
        "Dimension",
        "Chiều thời gian chuẩn hóa theo Năm, Quý, Tháng, Tuần (52 tuần Google Trends) và Ngày đánh giá.",
        ["time_key", "full_date", "year", "quarter", "month", "week_of_year", "period_label"],
        774,
    ),
    (
        "dim_market",
        "Dimension",
        "Chiều địa lý & thị trường gộp phẳng Quốc gia (227 nước) và Bang/Vùng lãnh thổ (235 vùng).",
        ["market_key", "source_country_id", "country_code", "country_name", "region_continent", "state_region_code", "is_key_market"],
        462,
    ),
    (
        "dim_product",
        "Dimension",
        "Chiều sản phẩm hợp nhất Quốc tế (1.693 SP), Nội địa (4.947 SP) và Cấp danh mục (4 nhóm HS).",
        ["product_key", "source_product_id", "product_origin", "category_code", "hs_code", "product_name", "color", "shape", "material", "style", "price_segment"],
        6644,
    ),
    (
        "dim_supplier",
        "Dimension",
        "Chiều nhà cung cấp gốm sứ trong nước cùng công suất tháng, thời gian giao hàng và độ tin cậy.",
        ["supplier_key", "source_supplier_id", "supplier_code", "supplier_name", "min_monthly_capacity", "max_monthly_capacity", "avg_lead_time_days", "reliability_rating"],
        3,
    ),
    (
        "dim_sentiment_aspect",
        "Dimension",
        "Chiều phân tích cảm xúc (Positive/Neutral/Negative) và 5 nhóm khía cạnh khen/chê từ mô hình AI/NLP.",
        ["aspect_key", "platform_source", "sentiment_label", "aspect_category", "aspect_sentiment", "is_verified_purchase"],
        46,
    ),
)

ALL_ALLOWED_TABLES: set[str] = {t[0] for t in OLTP_TABLES_META} | {t[0] for t in OLAP_TABLES_META}


class DatabaseManager:
    """Quan ly ket noi PostgreSQL ceramic_bi_db va truy van SQL truc tiep."""

    def __init__(self, config: BackendConfig | None = None) -> None:
        self.config = config or BackendConfig.from_env()
        BACKEND_STATE_DIR.mkdir(parents=True, exist_ok=True)
        self._manifest_cache: dict[str, Any] | None = None
        self._bundle_cache: dict[str, Any] | None = None
        self._working_password: str | None = None

    def try_connect_postgres(self) -> Any | None:
        """Mo ket noi toi PostgreSQL ceramic_bi_db."""
        if psycopg2 is None:
            return None
        candidate_passwords: list[str] = []
        if self._working_password is not None:
            candidate_passwords.append(self._working_password)
        for pwd in (self.config.db_password, "20032005", "postgres"):
            if pwd not in candidate_passwords:
                candidate_passwords.append(pwd)

        for pwd in candidate_passwords:
            try:
                conn = psycopg2.connect(
                    host=self.config.db_host,
                    port=self.config.db_port,
                    dbname=self.config.db_name,
                    user=self.config.db_user,
                    password=pwd,
                    options=f"-c search_path={self.config.db_schema}",
                    connect_timeout=2,
                )
                self._working_password = pwd
                return conn
            except Exception:
                continue
        return None

    def execute_query(self, sql: str, params: tuple[Any, ...] | list[Any] | None = None) -> list[dict[str, Any]]:
        """Thuc thi cau truy van SELECT truc tiep tren PostgreSQL ceramic_bi_db."""
        conn = self.try_connect_postgres()
        if conn is None or RealDictCursor is None:
            return []
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                if params:
                    cur.execute(sql, tuple(params))
                else:
                    cur.execute(sql)
                return [dict(row) for row in cur.fetchall()]
        except Exception:
            return []
        finally:
            conn.close()

    def execute_write(
        self,
        sql: str,
        params: tuple[Any, ...] | list[Any] = (),
        fetch_one: bool = False,
    ) -> dict[str, Any] | int | None:
        """Thuc thi INSERT / UPDATE / DELETE truc tiep tren PostgreSQL ceramic_bi_db."""
        conn = self.try_connect_postgres()
        if conn is None:
            return None
        try:
            with conn:
                if fetch_one and RealDictCursor is not None:
                    with conn.cursor(cursor_factory=RealDictCursor) as cur:
                        cur.execute(sql, tuple(params))
                        row = cur.fetchone()
                        return dict(row) if row else None
                else:
                    with conn.cursor() as cur:
                        cur.execute(sql, tuple(params))
                        return cur.rowcount
        except Exception:
            return None
        finally:
            conn.close()

    def load_integration_manifest(self) -> dict[str, Any]:
        """Doc manifest thong ke so ban ghi cua bo du lieu tich hop data/integrated."""
        if self._manifest_cache is not None:
            return self._manifest_cache
        manifest_path = INTEGRATED_DATA_DIR / "integration_manifest.json"
        if manifest_path.exists():
            self._manifest_cache = json.loads(manifest_path.read_text(encoding="utf-8"))
        else:
            self._manifest_cache = {"tables": {}, "total_rows": 0}
        return self._manifest_cache

    def load_ai_nlp_bundle(self) -> dict[str, Any]:
        """Doc ket qua danh gia mo hinh AI/NLP trong src/ai_nlp/outputs/dashboard_analysis_bundle.json."""
        if self._bundle_cache is not None:
            return self._bundle_cache
        bundle_path = AI_NLP_OUTPUTS_DIR / "dashboard_analysis_bundle.json"
        if bundle_path.exists():
            self._bundle_cache = json.loads(bundle_path.read_text(encoding="utf-8"))
        else:
            self._bundle_cache = {}
        return self._bundle_cache

    def get_schema_status(
        self,
        saved_recommendations_count: int = 0,
        custom_products_delta: int = 0,
    ) -> DatabaseSchemaStatus:
        """Lay trang thai ket noi CSDL PostgreSQL va so luong ban ghi thuc te cua 21 bang (13 OLTP + 8 OLAP)."""
        conn = self.try_connect_postgres()
        pg_counts: dict[str, int] = {}
        connected_pg = False

        if conn is not None:
            try:
                with conn.cursor() as cur:
                    for tbl_name, *_ in OLTP_TABLES_META:
                        cur.execute(f"SELECT COUNT(*) FROM {tbl_name}")
                        pg_counts[tbl_name] = int(cur.fetchone()[0])
                    for tbl_name, *_ in OLAP_TABLES_META:
                        cur.execute(f"SELECT COUNT(*) FROM {tbl_name}")
                        pg_counts[tbl_name] = int(cur.fetchone()[0])
                connected_pg = True
            except Exception:
                connected_pg = False
            finally:
                conn.close()

        manifest = self.load_integration_manifest()
        manifest_tables = manifest.get("tables", {})

        tables_info: list[TableSchemaInfo] = []
        total_oltp = 0
        total_olap = 0

        for name, role, desc, cols in OLTP_TABLES_META:
            if connected_pg and name in pg_counts:
                cnt = pg_counts[name]
            elif name == "order_recommendations":
                cnt = saved_recommendations_count
            else:
                csv_info = manifest_tables.get(f"{name}.csv", {})
                cnt = int(csv_info.get("row_count", 0))
                if name == "supplier_products":
                    cnt = max(0, cnt + custom_products_delta)
            total_oltp += cnt
            tables_info.append(
                TableSchemaInfo(
                    name=name,
                    layer="OLTP_ERD",
                    role=role,
                    rowCount=cnt,
                    description=desc,
                    columns=cols,
                )
            )

        for name, role, desc, cols, default_cnt in OLAP_TABLES_META:
            if connected_pg and name in pg_counts:
                cnt = pg_counts[name]
            elif name == "fact_supplier_recommendation":
                cnt = max(default_cnt, saved_recommendations_count)
            else:
                cnt = default_cnt
            total_olap += cnt
            tables_info.append(
                TableSchemaInfo(
                    name=name,
                    layer="OLAP_STAR",
                    role=role,
                    rowCount=cnt,
                    description=desc,
                    columns=cols,
                )
            )

        return DatabaseSchemaStatus(
            connectedToPostgres=connected_pg,
            activeSource="postgresql_ceramic_bi_db" if connected_pg else "integrated_warehouse_ceramic_bi_db",
            dbHost=self.config.db_host,
            dbPort=self.config.db_port,
            dbName=self.config.db_name,
            oltpTableCount=len(OLTP_TABLES_META),
            olapTableCount=len(OLAP_TABLES_META),
            totalOltpRows=total_oltp,
            totalOlapRows=total_olap,
            lastUpdatedUtc=datetime.now(timezone.utc).isoformat(),
            tables=tables_info,
        )

    def query_postgres_or_csv(self, table_name: str, limit: int | None = None) -> list[dict[str, Any]]:
        """Truy van bang tu PostgreSQL ceramic_bi_db; tu dong fallback sang data/integrated/<table_name>.csv."""
        if table_name not in ALL_ALLOWED_TABLES:
            return []
        conn = self.try_connect_postgres()
        if conn is not None and RealDictCursor is not None:
            try:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    sql = f"SELECT * FROM {table_name}"
                    if limit is not None:
                        sql += f" LIMIT {int(limit)}"
                    cur.execute(sql)
                    return [dict(row) for row in cur.fetchall()]
            except Exception:
                pass
            finally:
                conn.close()

        csv_path = INTEGRATED_DATA_DIR / f"{table_name}.csv"
        if not csv_path.exists():
            return []
        rows: list[dict[str, Any]] = []
        with csv_path.open("r", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            for idx, row in enumerate(reader):
                if limit is not None and idx >= limit:
                    break
                rows.append(dict(row))
        return rows

    def query_ai_output_csv(self, output_name: str, limit: int | None = None) -> list[dict[str, Any]]:
        """Doc bang ket qua phan tich tu src/ai_nlp/outputs/<output_name>.csv."""
        csv_path = AI_NLP_OUTPUTS_DIR / f"{output_name}.csv"
        if not csv_path.exists():
            return []
        rows: list[dict[str, Any]] = []
        with csv_path.open("r", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            for idx, row in enumerate(reader):
                if limit is not None and idx >= limit:
                    break
                rows.append(dict(row))
        return rows
