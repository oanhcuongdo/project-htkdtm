"""Ket noi PostgreSQL (OLTP & Star Schema) va nap bo du lieu thuc te da tich hop (data/integrated)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from .aspect_extractor import derive_reference_aspects
from .config import INTEGRATED_DATA_DIR, DatabaseConfig
from .sentiment_model import derive_reference_sentiment

try:
    import psycopg2
    from psycopg2.extras import execute_values
except ImportError:  # pragma: no cover - fallback khi chua cai psycopg2
    psycopg2 = None
    execute_values = None


@dataclass
class AnalysisDataset:
    """Tap DataFrame dau vao dung chung cho phan tich thi truong, xu huong, thi hieu va AI/NLP."""

    countries: pd.DataFrame
    market_regions: pd.DataFrame
    product_categories: pd.DataFrame
    trade_statistics: pd.DataFrame
    search_trends: pd.DataFrame
    trending_keywords: pd.DataFrame
    market_products: pd.DataFrame
    product_reviews: pd.DataFrame
    customers: pd.DataFrame | None = None
    source_name: str = "integrated_etl"


def _attach_reference_labels(reviews_df: pd.DataFrame) -> pd.DataFrame:
    """Bo sung nhan tham chieu true_sentiment va true_aspects tren tap danh gia thuc te phuc vu train/eval."""
    if reviews_df.empty:
        return reviews_df
    df = reviews_df.copy()
    if "true_sentiment" not in df.columns or not df["true_sentiment"].notna().any():
        df["true_sentiment"] = derive_reference_sentiment(df)
    if "true_aspects" not in df.columns or not df["true_aspects"].notna().any():
        df["true_aspects"] = derive_reference_aspects(df)
    return df


class PostgresConnector:
    """Quan ly truy van doc tu OLTP va ghi ket qua AI/NLP xuong PostgreSQL ceramic_bi_db."""

    def __init__(self, config: DatabaseConfig | None = None) -> None:
        self.config = config or DatabaseConfig.from_env()

    def connect(self) -> Any:
        """Mo ket noi toi PostgreSQL ceramic_bi_db."""
        if psycopg2 is None:
            raise RuntimeError(
                "Chua cai dat psycopg2-binary. Hay chay: pip install -r requirements.txt"
            )
        return psycopg2.connect(
            host=self.config.host,
            port=self.config.port,
            dbname=self.config.dbname,
            user=self.config.user,
            password=self.config.password,
            options=f"-c search_path={self.config.schema}",
        )

    def load_analysis_dataset(self) -> AnalysisDataset:
        """Doc toan bo bang phan tich thi truong, xu huong, san pham va danh gia tu PostgreSQL."""
        queries = {
            "countries": "SELECT * FROM countries ORDER BY country_id",
            "market_regions": "SELECT * FROM market_regions ORDER BY region_id",
            "product_categories": "SELECT * FROM product_categories ORDER BY category_id",
            "trade_statistics": "SELECT * FROM trade_statistics ORDER BY trade_id",
            "search_trends": "SELECT * FROM search_trends ORDER BY trend_id",
            "trending_keywords": "SELECT * FROM trending_keywords ORDER BY keyword_id",
            "market_products": "SELECT * FROM market_products ORDER BY market_product_id",
            "customers": "SELECT * FROM customers ORDER BY customer_id",
            "product_reviews": "SELECT * FROM product_reviews ORDER BY review_id",
        }
        frames: dict[str, pd.DataFrame] = {}
        with self.connect() as conn:
            with conn.cursor() as cur:
                for name, sql in queries.items():
                    cur.execute(sql)
                    cols = [desc[0] for desc in cur.description]
                    rows = cur.fetchall()
                    frames[name] = pd.DataFrame(rows, columns=cols)
        frames["trade_statistics"]["hs_code"] = frames["trade_statistics"]["hs_code"].astype(str)
        for col in ("trade_value_usd", "fob_value_usd", "cif_value_usd", "net_weight_kg", "qty_amount", "market_share_pct", "yoy_growth_rate"):
            if col in frames["trade_statistics"].columns:
                frames["trade_statistics"][col] = pd.to_numeric(frames["trade_statistics"][col], errors="coerce")
        for col in ("price_usd", "avg_rating"):
            if col in frames["market_products"].columns:
                frames["market_products"][col] = pd.to_numeric(frames["market_products"][col], errors="coerce")
        if "growth_pct" in frames["trending_keywords"].columns:
            frames["trending_keywords"]["growth_pct"] = pd.to_numeric(frames["trending_keywords"]["growth_pct"], errors="coerce")
        if "sentiment_score" in frames["product_reviews"].columns:
            frames["product_reviews"]["sentiment_score"] = pd.to_numeric(frames["product_reviews"]["sentiment_score"], errors="coerce")
        frames["product_reviews"] = _attach_reference_labels(frames["product_reviews"])
        return AnalysisDataset(source_name="postgresql_ceramic_bi_db", **frames)

    def save_review_predictions(self, predictions_df: pd.DataFrame) -> int:
        """Cap nhat cot sentiment_label va sentiment_score vao bang OLTP product_reviews."""
        if predictions_df.empty:
            return 0
        required = {"review_id", "sentiment_label", "sentiment_score"}
        missing = required - set(predictions_df.columns)
        if missing:
            raise ValueError(f"Thieu cot bat buoc khi cap nhat product_reviews: {sorted(missing)}")

        rows = [
            (str(r.sentiment_label), float(r.sentiment_score), int(r.review_id))
            for r in predictions_df[["sentiment_label", "sentiment_score", "review_id"]].itertuples(index=False)
        ]
        sql = """
            UPDATE product_reviews
            SET sentiment_label = data.sentiment_label,
                sentiment_score = data.sentiment_score
            FROM (VALUES %s) AS data(sentiment_label, sentiment_score, review_id)
            WHERE product_reviews.review_id = data.review_id
        """
        with self.connect() as conn:
            with conn.cursor() as cur:
                execute_values(cur, sql, rows, page_size=500)
            conn.commit()
        return len(rows)

    def save_review_aspects(self, aspects_df: pd.DataFrame) -> int:
        """Luu ket qua trich xuat khia canh khen/che vao bang OLTP review_aspects."""
        if aspects_df.empty:
            return 0
        required = {"review_id", "aspect_category", "aspect_sentiment", "extracted_phrase"}
        missing = required - set(aspects_df.columns)
        if missing:
            raise ValueError(f"Thieu cot bat buoc khi luu review_aspects: {sorted(missing)}")

        review_ids = sorted({int(rid) for rid in aspects_df["review_id"].unique()})
        rows = [
            (
                int(r.review_id),
                str(r.aspect_category),
                str(r.aspect_sentiment),
                str(r.extracted_phrase)[:250],
            )
            for r in aspects_df[["review_id", "aspect_category", "aspect_sentiment", "extracted_phrase"]].itertuples(index=False)
        ]
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM review_aspects WHERE review_id = ANY(%s)", (review_ids,))
                execute_values(
                    cur,
                    """
                    INSERT INTO review_aspects (review_id, aspect_category, aspect_sentiment, extracted_phrase)
                    VALUES %s
                    """,
                    rows,
                    page_size=500,
                )
            conn.commit()
        return len(rows)

    def sync_star_schema_reviews(self) -> int:
        """Dong bo du lieu AI/NLP tu OLTP sang dim_sentiment_aspect va fact_customer_review."""
        sql_dim_time = """
            INSERT INTO dim_time (full_date, year, quarter, month, week_of_year, period_label)
            SELECT DISTINCT
                COALESCE(pr.review_date, CURRENT_DATE) AS full_date,
                EXTRACT(YEAR FROM COALESCE(pr.review_date, CURRENT_DATE))::INT AS year,
                EXTRACT(QUARTER FROM COALESCE(pr.review_date, CURRENT_DATE))::INT AS quarter,
                EXTRACT(MONTH FROM COALESCE(pr.review_date, CURRENT_DATE))::INT AS month,
                EXTRACT(WEEK FROM COALESCE(pr.review_date, CURRENT_DATE))::INT AS week_of_year,
                TO_CHAR(COALESCE(pr.review_date, CURRENT_DATE), 'IYYY-"W"IW') AS period_label
            FROM product_reviews pr
            ON CONFLICT (full_date) DO NOTHING;
        """
        sql_dim_aspect = """
            INSERT INTO dim_sentiment_aspect (
                platform_source, sentiment_label, aspect_category, aspect_sentiment, is_verified_purchase
            )
            SELECT DISTINCT
                mp.platform_source,
                pr.sentiment_label,
                ra.aspect_category,
                ra.aspect_sentiment,
                COALESCE(c.verified_purchase, TRUE)
            FROM review_aspects ra
            JOIN product_reviews pr ON pr.review_id = ra.review_id
            JOIN market_products mp ON mp.market_product_id = pr.market_product_id
            LEFT JOIN customers c ON c.customer_id = pr.customer_id
            WHERE pr.sentiment_label IS NOT NULL
            ON CONFLICT (platform_source, sentiment_label, aspect_category, aspect_sentiment, is_verified_purchase)
            DO NOTHING;
        """
        sql_fact = """
            TRUNCATE TABLE fact_customer_review RESTART IDENTITY;
            INSERT INTO fact_customer_review (
                time_key, market_key, product_key, aspect_key,
                rating_stars, sentiment_score, market_price_usd,
                review_count, positive_review_flag, negative_review_flag
            )
            SELECT
                dt.time_key,
                dm.market_key,
                dp.product_key,
                dsa.aspect_key,
                pr.rating_stars,
                pr.sentiment_score,
                mp.price_usd,
                1 AS review_count,
                CASE WHEN ra.aspect_sentiment = 'Positive' THEN 1 ELSE 0 END AS positive_review_flag,
                CASE WHEN ra.aspect_sentiment = 'Negative' THEN 1 ELSE 0 END AS negative_review_flag
            FROM review_aspects ra
            JOIN product_reviews pr ON pr.review_id = ra.review_id
            JOIN market_products mp ON mp.market_product_id = pr.market_product_id
            LEFT JOIN customers c ON c.customer_id = pr.customer_id
            JOIN dim_time dt ON dt.full_date = COALESCE(pr.review_date, CURRENT_DATE)
            JOIN dim_market dm ON dm.source_country_id = mp.target_country_id AND dm.state_region_code = 'ALL'
            JOIN dim_product dp ON dp.source_product_id = mp.market_product_id AND dp.product_origin = 'International'
            JOIN dim_sentiment_aspect dsa
              ON dsa.platform_source = mp.platform_source
             AND dsa.sentiment_label = pr.sentiment_label
             AND dsa.aspect_category = ra.aspect_category
             AND dsa.aspect_sentiment = ra.aspect_sentiment
             AND dsa.is_verified_purchase = COALESCE(c.verified_purchase, TRUE);
        """
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(sql_dim_time)
                cur.execute(sql_dim_aspect)
                cur.execute(sql_fact)
                cur.execute("SELECT COUNT(*) FROM fact_customer_review")
                inserted = int(cur.fetchone()[0])
            conn.commit()
        return inserted


def load_integrated_dataset(integrated_dir: Path | None = None) -> AnalysisDataset:
    """Doc bo du lieu thuc te da lam sach trong nhom06-65httt/data/integrated/ (35.398 ban ghi)."""
    folder = integrated_dir or INTEGRATED_DATA_DIR
    reviews_raw = pd.read_csv(folder / "product_reviews.csv")
    reviews_labeled = _attach_reference_labels(reviews_raw)
    customers_path = folder / "customers.csv"
    return AnalysisDataset(
        countries=pd.read_csv(folder / "countries.csv"),
        market_regions=pd.read_csv(folder / "market_regions.csv"),
        product_categories=pd.read_csv(
            folder / "product_categories.csv", dtype={"hs_code_mapping": str}
        ),
        trade_statistics=pd.read_csv(folder / "trade_statistics.csv", dtype={"hs_code": str}),
        search_trends=pd.read_csv(folder / "search_trends.csv", parse_dates=["week_start_date"]),
        trending_keywords=pd.read_csv(folder / "trending_keywords.csv"),
        market_products=pd.read_csv(folder / "market_products.csv"),
        product_reviews=reviews_labeled,
        customers=pd.read_csv(customers_path) if customers_path.exists() else None,
        source_name="integrated_etl",
    )


def save_integrated_predictions(
    predicted_reviews_df: pd.DataFrame,
    aspects_df: pd.DataFrame,
    integrated_dir: Path | None = None,
) -> dict[str, int]:
    """Dong bo ket qua AI/NLP (sentiment_label, sentiment_score, review_aspects) vao data/integrated/."""
    folder = integrated_dir or INTEGRATED_DATA_DIR
    if not folder.exists():
        return {}

    oltp_review_cols = [
        "review_id",
        "market_product_id",
        "customer_id",
        "rating_stars",
        "review_title",
        "review_text",
        "review_date",
        "sentiment_label",
        "sentiment_score",
    ]
    avail_cols = [c for c in oltp_review_cols if c in predicted_reviews_df.columns]
    out_reviews = predicted_reviews_df[avail_cols].copy()
    if "review_date" in out_reviews.columns:
        out_reviews["review_date"] = pd.to_datetime(out_reviews["review_date"]).dt.strftime("%Y-%m-%d")
    out_reviews.to_csv(folder / "product_reviews.csv", index=False, encoding="utf-8", lineterminator="\n")

    out_aspects = aspects_df.copy()
    if "aspect_id" not in out_aspects.columns:
        out_aspects.insert(0, "aspect_id", range(1, len(out_aspects) + 1))
    aspect_cols = ["aspect_id", "review_id", "aspect_category", "aspect_sentiment", "extracted_phrase"]
    out_aspects = out_aspects[[c for c in aspect_cols if c in out_aspects.columns]]
    out_aspects.to_csv(folder / "review_aspects.csv", index=False, encoding="utf-8", lineterminator="\n")

    return {
        "integrated_reviews_updated": int(len(out_reviews)),
        "integrated_aspects_saved": int(len(out_aspects)),
    }


# Alias tuong thich nguoc cho cac script/test goi load_sample_dataset()
load_sample_dataset = load_integrated_dataset
