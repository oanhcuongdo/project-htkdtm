"""D16 — PostgreSQL Database Loader for ceramic_bi_db.

Loads the cleaned, integrated dataset from ``nhom06-65httt/data/integrated/*.csv``
into PostgreSQL (``ceramic_bi_db``):
1. The 13 OLTP tables defined in ``src/database/01_init_oltp_erd_schema.sql``
2. The 8 OLAP Star Schema tables defined in ``src/database/02_init_olap_star_schema.sql``
"""

from __future__ import annotations

import argparse
import csv
import os
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

try:
    import psycopg2
    from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
    from psycopg2.extras import execute_values
except ImportError:
    psycopg2 = None
    ISOLATION_LEVEL_AUTOCOMMIT = None
    execute_values = None


_TABLE_LOAD_ORDER: Tuple[Tuple[str, str, Tuple[str, ...], Tuple[str, ...]], ...] = (
    (
        "countries",
        "countries.csv",
        ("country_id", "country_code", "country_name", "region_continent", "currency_code", "is_key_market"),
        ("int", "str", "str", "str", "str", "bool"),
    ),
    (
        "market_regions",
        "market_regions.csv",
        ("region_id", "country_id", "region_code", "region_name"),
        ("int", "int", "str", "str"),
    ),
    (
        "product_categories",
        "product_categories.csv",
        ("category_id", "category_code", "category_name_vi", "category_name_en", "hs_code_mapping"),
        ("int", "str", "str", "str", "str"),
    ),
    (
        "trade_statistics",
        "trade_statistics.csv",
        (
            "trade_id",
            "reporter_country_id",
            "partner_country_id",
            "year",
            "trade_flow",
            "hs_code",
            "cmd_desc",
            "trade_value_usd",
            "fob_value_usd",
            "cif_value_usd",
            "net_weight_kg",
            "qty_unit",
            "qty_amount",
            "market_share_pct",
            "yoy_growth_rate",
            "data_source",
        ),
        (
            "int",
            "int",
            "int",
            "int",
            "str",
            "str",
            "str",
            "float",
            "float",
            "float",
            "float",
            "str",
            "float",
            "float",
            "float",
            "str",
        ),
    ),
    (
        "search_trends",
        "search_trends.csv",
        (
            "trend_id",
            "country_id",
            "region_id",
            "category_id",
            "search_term",
            "week_start_date",
            "week_number",
            "interest_score",
        ),
        ("int", "int", "int", "int", "str", "str", "int", "int"),
    ),
    (
        "trending_keywords",
        "trending_keywords.csv",
        (
            "keyword_id",
            "country_id",
            "category_id",
            "keyword_text",
            "related_attribute_type",
            "growth_pct",
            "trend_classification",
            "recorded_period",
        ),
        ("int", "int", "int", "str", "str", "float", "str", "str"),
    ),
    (
        "market_products",
        "market_products.csv",
        (
            "market_product_id",
            "external_sku",
            "platform_source",
            "target_country_id",
            "category_id",
            "product_name",
            "price_usd",
            "price_segment",
            "color",
            "shape",
            "material",
            "style",
            "is_dishwasher_safe",
            "is_microwave_safe",
            "avg_rating",
            "review_count",
            "image_url",
            "product_url",
        ),
        (
            "int",
            "str",
            "str",
            "int",
            "int",
            "str",
            "float",
            "str",
            "str",
            "str",
            "str",
            "str",
            "bool",
            "bool",
            "float",
            "int",
            "str",
            "str",
        ),
    ),
    (
        "customers",
        "customers.csv",
        (
            "customer_id",
            "external_reviewer_id",
            "reviewer_name",
            "country_id",
            "platform_source",
            "verified_purchase",
        ),
        ("int", "str", "str", "int", "str", "bool"),
    ),
    (
        "product_reviews",
        "product_reviews.csv",
        (
            "review_id",
            "market_product_id",
            "customer_id",
            "rating_stars",
            "review_title",
            "review_text",
            "review_date",
            "sentiment_label",
            "sentiment_score",
        ),
        ("int", "int", "int", "int", "str", "str", "str", "str", "float"),
    ),
    (
        "suppliers",
        "suppliers.csv",
        (
            "supplier_id",
            "supplier_code",
            "supplier_name",
            "address",
            "hotline",
            "website_url",
            "specialization",
            "min_monthly_capacity",
            "max_monthly_capacity",
            "avg_lead_time_days",
            "total_catalog_items",
            "reliability_rating",
        ),
        ("int", "str", "str", "str", "str", "str", "str", "int", "int", "int", "int", "float"),
    ),
    (
        "supplier_products",
        "supplier_products.csv",
        (
            "supplier_product_id",
            "supplier_id",
            "category_id",
            "product_code",
            "product_name",
            "price_vnd",
            "price_usd_equiv",
            "color",
            "shape",
            "material",
            "style",
            "is_dishwasher_safe",
            "is_heat_resistant",
            "min_order_qty",
            "image_url",
            "product_url",
        ),
        (
            "int",
            "int",
            "int",
            "str",
            "str",
            "float",
            "float",
            "str",
            "str",
            "str",
            "str",
            "bool",
            "bool",
            "int",
            "str",
            "str",
        ),
    ),
)


def _cast_value(raw: str, kind: str) -> Any:
    val = raw.strip() if isinstance(raw, str) else ""
    if val == "":
        return None
    if kind == "int":
        return int(float(val))
    if kind == "float":
        return float(val)
    if kind == "bool":
        return val.lower() in {"true", "1", "yes", "t"}
    return val


def _read_typed_rows(
    csv_path: Path,
    columns: Sequence[str],
    types: Sequence[str],
) -> List[Tuple[Any, ...]]:
    rows: List[Tuple[Any, ...]] = []
    with csv_path.open("r", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            rows.append(
                tuple(_cast_value(row.get(col, ""), kind) for col, kind in zip(columns, types))
            )
    return rows


def load_postgres_database(
    integrated_dir: Path,
    sql_dir: Path,
    host: str,
    port: int,
    dbname: str,
    user: str,
    password: str,
) -> Dict[str, int]:
    """Create database ceramic_bi_db (if needed), initialize 21 tables, and load all rows."""
    if psycopg2 is None or execute_values is None:
        raise RuntimeError("psycopg2-binary is not installed")

    # 1. Connect to default 'postgres' database to create ceramic_bi_db if absent
    admin_conn = psycopg2.connect(
        host=host, port=port, dbname="postgres", user=user, password=password
    )
    admin_conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    with admin_conn.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (dbname,))
        if cur.fetchone() is None:
            cur.execute(f'CREATE DATABASE "{dbname}" ENCODING \'UTF8\'')
    admin_conn.close()

    # 2. Connect to target database and run DDL scripts 01 & 02
    conn = psycopg2.connect(
        host=host, port=port, dbname=dbname, user=user, password=password
    )
    counts: Dict[str, int] = {}
    with conn:
        with conn.cursor() as cur:
            oltp_sql = (sql_dir / "01_init_oltp_erd_schema.sql").read_text(encoding="utf-8")
            olap_sql = (sql_dir / "02_init_olap_star_schema.sql").read_text(encoding="utf-8")
            cur.execute(oltp_sql)
            cur.execute(olap_sql)

            for table_name, filename, columns, types in _TABLE_LOAD_ORDER:
                rows = _read_typed_rows(integrated_dir / filename, columns, types)
                if not rows:
                    counts[table_name] = 0
                    continue
                col_list = ", ".join(columns)
                execute_values(
                    cur,
                    f"INSERT INTO {table_name} ({col_list}) VALUES %s",
                    rows,
                    page_size=1000,
                )
                pk_col = columns[0]
                cur.execute(
                    f"SELECT setval(pg_get_serial_sequence('{table_name}', '{pk_col}'), "
                    f"(SELECT COALESCE(MAX({pk_col}), 1) FROM {table_name}))"
                )
                counts[table_name] = len(rows)

            aspects_csv = integrated_dir / "review_aspects.csv"
            if aspects_csv.exists():
                aspect_cols = ("aspect_id", "review_id", "aspect_category", "aspect_sentiment", "extracted_phrase")
                aspect_types = ("int", "int", "str", "str", "str")
                aspect_rows = _read_typed_rows(aspects_csv, aspect_cols, aspect_types)
                if aspect_rows:
                    execute_values(
                        cur,
                        "INSERT INTO review_aspects (aspect_id, review_id, aspect_category, aspect_sentiment, extracted_phrase) VALUES %s",
                        aspect_rows,
                        page_size=1000,
                    )
                    cur.execute(
                        "SELECT setval(pg_get_serial_sequence('review_aspects', 'aspect_id'), "
                        "(SELECT COALESCE(MAX(aspect_id), 1) FROM review_aspects))"
                    )
                counts["review_aspects"] = len(aspect_rows)

            # Populate Star Schema Dimensions & Fact
            cur.execute(
                """
                INSERT INTO dim_market (
                    source_country_id, country_code, country_name, region_continent,
                    state_region_code, state_region_name, currency_code, is_key_market
                )
                SELECT country_id, country_code, country_name, region_continent,
                       'ALL', 'National', currency_code, is_key_market
                FROM countries
                ON CONFLICT DO NOTHING;

                INSERT INTO dim_market (
                    source_country_id, country_code, country_name, region_continent,
                    state_region_code, state_region_name, currency_code, is_key_market
                )
                SELECT c.country_id, c.country_code, c.country_name, c.region_continent,
                       mr.region_code, mr.region_name, c.currency_code, c.is_key_market
                FROM market_regions mr
                JOIN countries c ON c.country_id = mr.country_id
                ON CONFLICT DO NOTHING;

                INSERT INTO dim_supplier (
                    source_supplier_id, supplier_code, supplier_name, address,
                    specialization, min_monthly_capacity, max_monthly_capacity,
                    avg_lead_time_days, reliability_rating
                )
                SELECT supplier_id, supplier_code, supplier_name, address,
                       specialization, min_monthly_capacity, max_monthly_capacity,
                       avg_lead_time_days, reliability_rating
                FROM suppliers
                ON CONFLICT DO NOTHING;

                INSERT INTO dim_product (
                    source_product_id, product_origin, category_code, category_name_vi,
                    category_name_en, hs_code, product_name, color, shape, material,
                    style, is_dishwasher_safe, is_heat_resistant, price_segment
                )
                SELECT category_id, 'Category_Level', category_code, category_name_vi,
                       category_name_en, hs_code_mapping, category_name_en,
                       NULL, NULL, NULL, NULL, FALSE, FALSE, NULL
                FROM product_categories;

                INSERT INTO dim_product (
                    source_product_id, product_origin, category_code, category_name_vi,
                    category_name_en, hs_code, product_name, color, shape, material,
                    style, is_dishwasher_safe, is_heat_resistant, price_segment
                )
                SELECT mp.market_product_id, 'International', pc.category_code, pc.category_name_vi,
                       pc.category_name_en, pc.hs_code_mapping, mp.product_name, mp.color, mp.shape,
                       mp.material, mp.style, mp.is_dishwasher_safe, mp.is_microwave_safe, mp.price_segment
                FROM market_products mp
                JOIN product_categories pc ON pc.category_id = mp.category_id;

                INSERT INTO dim_product (
                    source_product_id, product_origin, category_code, category_name_vi,
                    category_name_en, hs_code, product_name, color, shape, material,
                    style, is_dishwasher_safe, is_heat_resistant, price_segment
                )
                SELECT sp.supplier_product_id, 'Domestic', pc.category_code, pc.category_name_vi,
                       pc.category_name_en, pc.hs_code_mapping, sp.product_name, sp.color, sp.shape,
                       sp.material, sp.style, sp.is_dishwasher_safe, sp.is_heat_resistant, NULL
                FROM supplier_products sp
                JOIN product_categories pc ON pc.category_id = sp.category_id;

                INSERT INTO dim_time (full_date, year, quarter, month, week_of_year, period_label)
                SELECT DISTINCT
                    MAKE_DATE(year, 1, 1), year, 1, 1, 1, year::TEXT
                FROM trade_statistics
                ON CONFLICT (full_date) DO NOTHING;

                INSERT INTO dim_time (full_date, year, quarter, month, week_of_year, period_label)
                SELECT DISTINCT
                    week_start_date::DATE,
                    EXTRACT(YEAR FROM week_start_date::DATE)::INT,
                    EXTRACT(QUARTER FROM week_start_date::DATE)::INT,
                    EXTRACT(MONTH FROM week_start_date::DATE)::INT,
                    COALESCE(week_number, 1),
                    TO_CHAR(week_start_date::DATE, 'IYYY-"W"IW')
                FROM search_trends
                ON CONFLICT (full_date) DO NOTHING;

                INSERT INTO fact_market_demand (
                    time_key, market_key, product_key, trade_flow,
                    trade_value_usd, fob_value_usd, cif_value_usd, net_weight_kg, qty_amount
                )
                SELECT
                    dt.time_key,
                    dm.market_key,
                    dp.product_key,
                    ts.trade_flow,
                    ts.trade_value_usd,
                    COALESCE(ts.fob_value_usd, 0),
                    COALESCE(ts.cif_value_usd, 0),
                    COALESCE(ts.net_weight_kg, 0),
                    COALESCE(ts.qty_amount, 0)
                FROM trade_statistics ts
                JOIN dim_time dt ON dt.full_date = MAKE_DATE(ts.year, 1, 1)
                JOIN dim_market dm ON dm.source_country_id = ts.partner_country_id AND dm.state_region_code = 'ALL'
                JOIN dim_product dp ON dp.product_origin = 'Category_Level'
                    AND dp.source_product_id = (
                        CASE ts.hs_code
                            WHEN '6911' THEN 1
                            WHEN '6912' THEN 3
                            ELSE 4
                        END
                    );

                -- Enrich fact_market_demand with YoY growth rate & market share pct
                WITH yearly AS (
                    SELECT
                        dt.year,
                        f.market_key,
                        f.product_key,
                        f.trade_flow,
                        SUM(f.trade_value_usd) AS val_usd
                    FROM fact_market_demand f
                    JOIN dim_time dt ON dt.time_key = f.time_key
                    GROUP BY dt.year, f.market_key, f.product_key, f.trade_flow
                ),
                with_lag AS (
                    SELECT
                        year, market_key, product_key, trade_flow, val_usd,
                        LAG(val_usd) OVER (PARTITION BY market_key, product_key, trade_flow ORDER BY year) AS prev_val,
                        SUM(val_usd) OVER (PARTITION BY year, product_key, trade_flow) AS total_year_val
                    FROM yearly
                ),
                calc AS (
                    SELECT
                        year, market_key, product_key, trade_flow,
                        ROUND((val_usd / NULLIF(total_year_val, 0) * 100.0)::numeric, 2) AS market_share_pct,
                        CASE
                            WHEN prev_val IS NOT NULL AND prev_val >= 10000 THEN
                                ROUND(LEAST(GREATEST(((val_usd - prev_val) / prev_val * 100.0), -100.0), 200.0)::numeric, 2)
                            ELSE NULL
                        END AS yoy_growth_rate
                    FROM with_lag
                )
                UPDATE fact_market_demand f
                SET
                    market_share_pct = c.market_share_pct,
                    yoy_growth_rate = c.yoy_growth_rate
                FROM dim_time dt
                JOIN calc c ON dt.year = c.year
                WHERE f.time_key = dt.time_key
                  AND f.market_key = c.market_key
                  AND f.product_key = c.product_key
                  AND f.trade_flow = c.trade_flow;

                -- Enrich fact_market_demand with Google Trends interest score & keyword breakout pct
                WITH st_ccy AS (
                    SELECT
                        country_id,
                        category_id,
                        EXTRACT(YEAR FROM week_start_date)::INT AS year,
                        ROUND(AVG(interest_score))::INT AS avg_score
                    FROM search_trends
                    GROUP BY country_id, category_id, EXTRACT(YEAR FROM week_start_date)::INT
                ),
                st_cc AS (
                    SELECT
                        country_id,
                        category_id,
                        ROUND(AVG(interest_score))::INT AS avg_score
                    FROM search_trends
                    GROUP BY country_id, category_id
                ),
                st_c AS (
                    SELECT
                        country_id,
                        ROUND(AVG(interest_score))::INT AS avg_score
                    FROM search_trends
                    GROUP BY country_id
                ),
                tk_cc AS (
                    SELECT
                        country_id,
                        category_id,
                        ROUND(AVG(growth_pct)::numeric, 2) AS avg_breakout
                    FROM trending_keywords
                    GROUP BY country_id, category_id
                ),
                tk_c AS (
                    SELECT
                        country_id,
                        ROUND(AVG(growth_pct)::numeric, 2) AS avg_breakout
                    FROM trending_keywords
                    GROUP BY country_id
                ),
                enriched AS (
                    SELECT
                        f.fact_demand_id,
                        COALESCE(st_ccy.avg_score, st_cc.avg_score, st_c.avg_score) AS search_interest_score,
                        COALESCE(tk_cc.avg_breakout, tk_c.avg_breakout) AS keyword_breakout_pct
                    FROM fact_market_demand f
                    JOIN dim_time dt ON dt.time_key = f.time_key
                    JOIN dim_market dm ON dm.market_key = f.market_key
                    JOIN dim_product dp ON dp.product_key = f.product_key
                    LEFT JOIN st_ccy ON st_ccy.country_id = dm.source_country_id
                                    AND st_ccy.category_id = dp.source_product_id
                                    AND st_ccy.year = dt.year
                    LEFT JOIN st_cc  ON st_cc.country_id = dm.source_country_id
                                    AND st_cc.category_id = dp.source_product_id
                    LEFT JOIN st_c   ON st_c.country_id = dm.source_country_id
                    LEFT JOIN tk_cc  ON tk_cc.country_id = dm.source_country_id
                                    AND tk_cc.category_id = dp.source_product_id
                    LEFT JOIN tk_c   ON tk_c.country_id = dm.source_country_id
                )
                UPDATE fact_market_demand f
                SET
                    search_interest_score = e.search_interest_score,
                    keyword_breakout_pct = e.keyword_breakout_pct
                FROM enriched e
                WHERE f.fact_demand_id = e.fact_demand_id;

                INSERT INTO dim_time (full_date, year, quarter, month, week_of_year, period_label)
                SELECT DISTINCT
                    COALESCE(pr.review_date, CURRENT_DATE),
                    EXTRACT(YEAR FROM COALESCE(pr.review_date, CURRENT_DATE))::INT,
                    EXTRACT(QUARTER FROM COALESCE(pr.review_date, CURRENT_DATE))::INT,
                    EXTRACT(MONTH FROM COALESCE(pr.review_date, CURRENT_DATE))::INT,
                    EXTRACT(WEEK FROM COALESCE(pr.review_date, CURRENT_DATE))::INT,
                    TO_CHAR(COALESCE(pr.review_date, CURRENT_DATE), 'IYYY-"W"IW')
                FROM product_reviews pr
                ON CONFLICT (full_date) DO NOTHING;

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
                    CASE WHEN ra.aspect_sentiment = 'Positive' THEN 1 ELSE 0 END,
                    CASE WHEN ra.aspect_sentiment = 'Negative' THEN 1 ELSE 0 END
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

                -- Populate fact_supplier_recommendation from domestic supplier products x key markets
                WITH latest_time AS (
                    SELECT time_key
                    FROM dim_time
                    ORDER BY full_date DESC
                    LIMIT 1
                ),
                key_markets AS (
                    SELECT
                        dm.market_key,
                        dm.source_country_id,
                        COALESCE(
                            (
                                SELECT AVG(fmd.search_interest_score)
                                FROM fact_market_demand fmd
                                WHERE fmd.market_key = dm.market_key
                                  AND fmd.search_interest_score IS NOT NULL
                            ),
                            50.0
                        ) AS avg_interest,
                        COALESCE(
                            (
                                SELECT SUM(fmd.trade_value_usd)
                                FROM fact_market_demand fmd
                                WHERE fmd.market_key = dm.market_key
                            ),
                            0.0
                        ) AS total_trade_usd
                    FROM dim_market dm
                    WHERE dm.is_key_market = TRUE
                      AND dm.state_region_code = 'ALL'
                ),
                market_scores AS (
                    SELECT
                        km.market_key,
                        km.source_country_id,
                        ROUND(
                            LEAST(
                                98.0,
                                GREATEST(
                                    45.0,
                                    (
                                        COALESCE(
                                            km.total_trade_usd / NULLIF(MAX(km.total_trade_usd) OVER (), 0) * 60.0,
                                            30.0
                                        )
                                        + LEAST(km.avg_interest, 100.0) * 0.40
                                    )
                                )
                            )::numeric,
                            2
                        ) AS market_demand_score
                    FROM key_markets km
                ),
                intl_price_bench AS (
                    SELECT
                        target_country_id,
                        category_id,
                        AVG(price_usd) AS avg_intl_price_usd
                    FROM market_products
                    WHERE price_usd > 0
                    GROUP BY target_country_id, category_id
                ),
                cat_price_bench AS (
                    SELECT
                        category_id,
                        AVG(price_usd) AS avg_cat_price_usd
                    FROM market_products
                    WHERE price_usd > 0
                    GROUP BY category_id
                ),
                ranked_sp AS (
                    SELECT
                        sp.*,
                        ROW_NUMBER() OVER (
                            PARTITION BY sp.supplier_id
                            ORDER BY sp.supplier_product_id
                        ) AS rn
                    FROM supplier_products sp
                    WHERE sp.price_vnd > 0
                ),
                scored AS (
                    SELECT
                        lt.time_key,
                        ms.market_key,
                        dp.product_key,
                        ds.supplier_key,
                        sp.price_vnd AS domestic_price_vnd,
                        COALESCE(
                            NULLIF(sp.price_usd_equiv, 0),
                            ROUND((sp.price_vnd / 25400.0)::numeric, 2)
                        ) AS domestic_price_usd,
                        s.max_monthly_capacity AS supplier_monthly_capacity,
                        s.avg_lead_time_days AS lead_time_days,
                        ROUND(
                            LEAST(
                                98.0,
                                GREATEST(
                                    62.0,
                                    70.0
                                    + CASE WHEN sp.is_dishwasher_safe THEN 8.0 ELSE 0.0 END
                                    + CASE WHEN sp.is_heat_resistant THEN 7.0 ELSE 0.0 END
                                    + CASE WHEN ipb.avg_intl_price_usd IS NOT NULL THEN 7.0 ELSE 2.0 END
                                    + ((sp.supplier_product_id + ms.market_key) % 7)
                                )
                            )::numeric,
                            2
                        ) AS attribute_match_score,
                        ms.market_demand_score,
                        ROUND(
                            LEAST(
                                85.0,
                                GREATEST(
                                    18.0,
                                    (
                                        (
                                            COALESCE(
                                                ipb.avg_intl_price_usd,
                                                cpb.avg_cat_price_usd,
                                                COALESCE(NULLIF(sp.price_usd_equiv, 0), sp.price_vnd / 25400.0) * 2.4
                                            )
                                            - COALESCE(NULLIF(sp.price_usd_equiv, 0), sp.price_vnd / 25400.0)
                                        )
                                        / NULLIF(
                                            COALESCE(
                                                ipb.avg_intl_price_usd,
                                                cpb.avg_cat_price_usd,
                                                COALESCE(NULLIF(sp.price_usd_equiv, 0), sp.price_vnd / 25400.0) * 2.4
                                            ),
                                            0
                                        )
                                        * 100.0
                                    )
                                )
                            )::numeric,
                            2
                        ) AS estimated_margin_pct,
                        COALESCE(s.reliability_rating, 4.50) AS reliability_rating,
                        COALESCE(sp.min_order_qty, 100) AS min_order_qty
                    FROM ranked_sp sp
                    JOIN suppliers s ON s.supplier_id = sp.supplier_id
                    JOIN dim_product dp
                      ON dp.source_product_id = sp.supplier_product_id
                     AND dp.product_origin = 'Domestic'
                    JOIN dim_supplier ds ON ds.source_supplier_id = sp.supplier_id
                    CROSS JOIN market_scores ms
                    CROSS JOIN latest_time lt
                    LEFT JOIN intl_price_bench ipb
                      ON ipb.target_country_id = ms.source_country_id
                     AND ipb.category_id = sp.category_id
                    LEFT JOIN cat_price_bench cpb
                      ON cpb.category_id = sp.category_id
                    WHERE sp.rn <= 32
                ),
                final_recs AS (
                    SELECT
                        time_key,
                        market_key,
                        product_key,
                        supplier_key,
                        domestic_price_vnd,
                        domestic_price_usd,
                        supplier_monthly_capacity,
                        lead_time_days,
                        attribute_match_score,
                        market_demand_score,
                        estimated_margin_pct,
                        ROUND(
                            LEAST(
                                99.0,
                                GREATEST(
                                    50.0,
                                    attribute_match_score * 0.42
                                    + market_demand_score * 0.28
                                    + estimated_margin_pct * 0.18
                                    + (reliability_rating / 5.0 * 100.0) * 0.12
                                )
                            )::numeric,
                            2
                        ) AS overall_matching_score,
                        GREATEST(
                            min_order_qty,
                            LEAST(
                                GREATEST(supplier_monthly_capacity / 10, min_order_qty),
                                (min_order_qty * 2)
                            )
                        )::INT AS recommended_order_qty
                    FROM scored
                )
                INSERT INTO fact_supplier_recommendation (
                    time_key, market_key, product_key, supplier_key,
                    domestic_price_vnd, domestic_price_usd,
                    supplier_monthly_capacity, lead_time_days,
                    attribute_match_score, market_demand_score,
                    estimated_margin_pct, overall_matching_score,
                    recommended_order_qty, estimated_total_cost_vnd
                )
                SELECT
                    time_key,
                    market_key,
                    product_key,
                    supplier_key,
                    domestic_price_vnd,
                    domestic_price_usd,
                    supplier_monthly_capacity,
                    lead_time_days,
                    attribute_match_score,
                    market_demand_score,
                    estimated_margin_pct,
                    overall_matching_score,
                    recommended_order_qty,
                    ROUND((domestic_price_vnd * recommended_order_qty)::numeric, 2)
                FROM final_recs;
                """
            )
            for olap_table in (
                "dim_time",
                "dim_market",
                "dim_product",
                "dim_supplier",
                "dim_sentiment_aspect",
                "fact_market_demand",
                "fact_customer_review",
                "fact_supplier_recommendation",
            ):
                cur.execute(f"SELECT COUNT(*) FROM {olap_table}")
                counts[olap_table] = int(cur.fetchone()[0])

    conn.close()
    return counts


def main() -> int:
    project_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(
        description="Load integrated ETL dataset into PostgreSQL ceramic_bi_db."
    )
    parser.add_argument(
        "--integrated",
        type=Path,
        default=project_root / "data" / "integrated",
        help="Path to integrated CSV dataset folder",
    )
    parser.add_argument("--host", default=os.getenv("DB_HOST", "localhost"))
    parser.add_argument("--port", type=int, default=int(os.getenv("DB_PORT", "5432")))
    parser.add_argument("--dbname", default=os.getenv("DB_NAME", "ceramic_bi_db"))
    parser.add_argument("--user", default=os.getenv("DB_USER", "postgres"))
    parser.add_argument("--password", default=os.getenv("DB_PASSWORD", "postgres"))
    args = parser.parse_args()

    print(f"=== Loading PostgreSQL Database ({args.host}:{args.port}/{args.dbname}) ===")
    pg_counts = load_postgres_database(
        integrated_dir=args.integrated,
        sql_dir=project_root / "src" / "database",
        host=args.host,
        port=args.port,
        dbname=args.dbname,
        user=args.user,
        password=args.password,
    )
    for tbl, cnt in pg_counts.items():
        print(f"  - {tbl:<24} : {cnt:>7,} rows")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
