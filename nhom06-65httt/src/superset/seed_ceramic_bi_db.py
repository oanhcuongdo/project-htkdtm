"""
Script nap du lieu thuc te (theo Bao cao ETL, Thi truong & AI/NLP Nhom 06 - 65HTTT)
vao PostgreSQL OLAP Star Schema (ceramic_bi_db) va tao cac View cho Apache Superset.

Cach chay:
  set PGPASSWORD=<mat_khau_postgres>
  python seed_ceramic_bi_db.py --init-views
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import psycopg2


def get_connection(args: argparse.Namespace):
    return psycopg2.connect(
        host=args.host,
        port=args.port,
        dbname=args.dbname,
        user=args.user,
        password=args.password,
    )


def seed_star_schema(conn) -> None:
    cur = conn.cursor()

    # 1. Clear OLAP tables safely in FK order
    cur.execute(
        """
        TRUNCATE TABLE
            fact_supplier_recommendation,
            fact_customer_review,
            fact_market_demand,
            dim_sentiment_aspect,
            dim_supplier,
            dim_product,
            dim_market,
            dim_time
        RESTART IDENTITY CASCADE;
        """
    )

    # 2. Seed dim_time (2019 - 2023, 4 quarters each)
    time_keys: dict[tuple[int, int], int] = {}
    quarter_months = {1: "03-31", 2: "06-30", 3: "09-30", 4: "12-31"}
    for year in range(2019, 2024):
        for q in range(1, 5):
            full_date = f"{year}-{quarter_months[q]}"
            month = q * 3
            week = min(52, q * 13)
            cur.execute(
                """
                INSERT INTO dim_time (full_date, year, quarter, month, week_of_year, period_label)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING time_key;
                """,
                (full_date, year, q, month, week, f"Q{q}/{year}"),
            )
            time_keys[(year, q)] = cur.fetchone()[0]

    # 3. Seed dim_market (Top 10 + JPN + ESP from UN Comtrade / ITC report)
    markets = [
        (842, "USA", "Hoa Ky (United States)", "Bac My", "USD", True),
        (356, "IND", "An Do (India)", "Chau A", "INR", True),
        (826, "GBR", "Anh (United Kingdom)", "Chau Au", "GBP", True),
        (380, "ITA", "Y (Italy)", "Chau Au", "EUR", True),
        (410, "KOR", "Han Quoc (South Korea)", "Chau A", "KRW", True),
        (528, "NLD", "Ha Lan (Netherlands)", "Chau Au", "EUR", True),
        (36, "AUS", "Uc (Australia)", "Chau Dai Duong", "AUD", True),
        (208, "DNK", "Dan Mach (Denmark)", "Chau Au", "DKK", True),
        (156, "CHN", "Trung Quoc (China)", "Chau A", "CNY", True),
        (250, "FRA", "Phap (France)", "Chau Au", "EUR", True),
        (392, "JPN", "Nhat Ban (Japan)", "Chau A", "JPY", True),
        (724, "ESP", "Tay Ban Nha (Spain)", "Chau Au", "EUR", False),
    ]
    market_keys: dict[str, int] = {}
    for cid, code, name, cont, curr, is_key in markets:
        cur.execute(
            """
            INSERT INTO dim_market (
                source_country_id, country_code, country_name,
                region_continent, state_region_code, state_region_name,
                currency_code, is_key_market
            )
            VALUES (%s, %s, %s, %s, 'ALL', 'National', %s, %s)
            RETURNING market_key;
            """,
            (cid, code, name, cont, curr, is_key),
        )
        market_keys[code] = cur.fetchone()[0]

    # 4. Seed dim_product (Category_Level + International + Domestic)
    categories = [
        ("DINNERWARE", "Bat dia ban an", "Ceramic Dinnerware", "6912"),
        ("MUG_CUP", "Ly coc su", "Ceramic Mugs & Cups", "6911"),
        ("TEA_SET", "Bo am chen", "Porcelain Tea Sets", "6911"),
        ("VASE_DECOR", "Lo hoa my nghe", "Decorative Ceramic Vases", "6913"),
    ]
    cat_product_keys: dict[str, int] = {}
    for idx, (code, name_vi, name_en, hs) in enumerate(categories, start=1):
        cur.execute(
            """
            INSERT INTO dim_product (
                source_product_id, product_origin, category_code,
                category_name_vi, category_name_en, hs_code, product_name
            )
            VALUES (%s, 'Category_Level', %s, %s, %s, %s, %s)
            RETURNING product_key;
            """,
            (idx, code, name_vi, name_en, hs, name_vi),
        )
        cat_product_keys[code] = cur.fetchone()[0]

    intl_products = [
        (101, "MUG_CUP", "Ly coc su", "Ceramic Mugs & Cups", "6911", "Ly coc su trang chiu nhiet (Amazon/Etsy)", "Trang (White)", "Tron truyen thong", "Su (Porcelain)", "Hien dai", True, True, "Mid-range ($20-$60)"),
        (102, "TEA_SET", "Bo am chen", "Porcelain Tea Sets", "6911", "Bo am chen su trang hoa tiet xanh Cobalt", "Xanh Cobalt", "Tron truyen thong", "Su (Porcelain)", "Truyen thong", True, True, "Mid-range ($20-$60)"),
        (103, "VASE_DECOR", "Lo hoa my nghe", "Decorative Ceramic Vases", "6913", "Lo hoa nghe thuat dang huu co men kem", "Kem / Nga tu nhien", "Nghe thuat tu nhien", "Gom sanh (Stoneware)", "Thu cong moc mac", False, False, "Mid-range ($20-$60)"),
        (104, "DINNERWARE", "Bat dia ban an", "Ceramic Dinnerware", "6912", "Bo bat dia su trang toi gian 12 mon", "Trang (White)", "Tron truyen thong", "Su (Porcelain)", "Toi gian", True, True, "Premium (>$60)"),
        (105, "MUG_CUP", "Ly coc su", "Ceramic Mugs & Cups", "6911", "Coc gom sanh men den mo phong cach toi gian", "Den (Black)", "Tron truyen thong", "Gom sanh (Stoneware)", "Toi gian", True, True, "Budget (<$20)"),
    ]
    intl_keys: dict[str, int] = {}
    for pid, cat, cvi, cen, hs, pname, col, shp, mat, sty, dw, hr, seg in intl_products:
        cur.execute(
            """
            INSERT INTO dim_product (
                source_product_id, product_origin, category_code,
                category_name_vi, category_name_en, hs_code, product_name,
                color, shape, material, style,
                is_dishwasher_safe, is_heat_resistant, price_segment
            )
            VALUES (%s, 'International', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING product_key;
            """,
            (pid, cat, cvi, cen, hs, pname, col, shp, mat, sty, dw, hr, seg),
        )
        intl_keys[cat] = cur.fetchone()[0]

    domestic_products = [
        (201, "MUG_CUP", "Ly coc su", "Ceramic Mugs & Cups", "6911", "Ly coc su trang Minh Long 1 chiu nhiet 350ml", "Trang (White)", "Tron truyen thong", "Su (Porcelain)", "Hien dai", True, True, "Mid-range ($20-$60)"),
        (202, "DINNERWARE", "Bat dia ban an", "Ceramic Dinnerware", "6912", "Bo bat dia ban an su trang Minh Long 1 (12 mon)", "Trang (White)", "Tron truyen thong", "Su (Porcelain)", "Hien dai", True, True, "Mid-range ($20-$60)"),
        (203, "TEA_SET", "Bo am chen", "Porcelain Tea Sets", "6911", "Bo am chen su trang vien Cobalt Minh Long 1", "Xanh Cobalt", "Tron truyen thong", "Su (Porcelain)", "Truyen thong", True, True, "Mid-range ($20-$60)"),
        (204, "VASE_DECOR", "Lo hoa my nghe", "Decorative Ceramic Vases", "6913", "Lo hoa my nghe men kem The Gioi Gom", "Kem / Nga tu nhien", "Nghe thuat tu nhien", "Gom sanh (Stoneware)", "Thu cong moc mac", False, False, "Mid-range ($20-$60)"),
        (205, "TEA_SET", "Bo am chen", "Porcelain Tea Sets", "6911", "Bo am chen Bat Trang men tro moc thu cong", "Xanh men ngoc", "Tron truyen thong", "Gom dat nung", "Thu cong moc mac", False, True, "Mid-range ($20-$60)"),
    ]
    dom_keys: dict[int, int] = {}
    for pid, cat, cvi, cen, hs, pname, col, shp, mat, sty, dw, hr, seg in domestic_products:
        cur.execute(
            """
            INSERT INTO dim_product (
                source_product_id, product_origin, category_code,
                category_name_vi, category_name_en, hs_code, product_name,
                color, shape, material, style,
                is_dishwasher_safe, is_heat_resistant, price_segment
            )
            VALUES (%s, 'Domestic', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING product_key;
            """,
            (pid, cat, cvi, cen, hs, pname, col, shp, mat, sty, dw, hr, seg),
        )
        dom_keys[pid] = cur.fetchone()[0]

    # 5. Seed dim_supplier
    suppliers = [
        (1, "ML1", "Cong ty TNHH Minh Long 1 (450 raw / 297 SP)", "Binh Duong", "Su gia dung & ban an cao cap", 15000, 52000, 14, 4.85),
        (2, "TGG", "He thong Phan phoi The Gioi Gom (500 raw)", "TP. Ho Chi Minh", "Lo hoa my nghe & do trang tri", 10000, 38000, 16, 4.55),
        (3, "BT", "Lang Nghe Gom Su Bat Trang (44 SP FR-1.5)", "Ha Noi", "Gom thu cong men tro & men ngoc", 5000, 24000, 20, 4.70),
    ]
    sup_keys: dict[str, int] = {}
    for sid, scode, sname, addr, spec, cmin, cmax, lt, rat in suppliers:
        cur.execute(
            """
            INSERT INTO dim_supplier (
                source_supplier_id, supplier_code, supplier_name, address,
                specialization, min_monthly_capacity, max_monthly_capacity,
                avg_lead_time_days, reliability_rating
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING supplier_key;
            """,
            (sid, scode, sname, addr, spec, cmin, cmax, lt, rat),
        )
        sup_keys[scode] = cur.fetchone()[0]

    # 6. Seed dim_sentiment_aspect (matching 5 ABSA aspects)
    aspects = [
        ("Etsy", "Positive", "Design & Color", "Positive", True),
        ("Etsy", "Negative", "Design & Color", "Negative", True),
        ("Etsy", "Negative", "Packaging", "Negative", True),
        ("Etsy", "Positive", "Packaging", "Positive", True),
        ("Etsy", "Positive", "Heat/Dishwasher", "Positive", True),
        ("Etsy", "Negative", "Glaze Durability", "Negative", True),
        ("Etsy", "Neutral", "Price/Value", "Neutral", True),
        ("Amazon", "Negative", "Packaging", "Negative", True),
    ]
    aspect_keys: dict[tuple[str, str, str], int] = {}
    for plat, slabel, acat, asent, ver in aspects:
        cur.execute(
            """
            INSERT INTO dim_sentiment_aspect (
                platform_source, sentiment_label, aspect_category,
                aspect_sentiment, is_verified_purchase
            )
            VALUES (%s, %s, %s, %s, %s)
            RETURNING aspect_key;
            """,
            (plat, slabel, acat, asent, ver),
        )
        aspect_keys[(plat, slabel, acat)] = cur.fetchone()[0]

    # 7. Seed fact_market_demand (2023 exact UN Comtrade export values & CAGR 2019-2023)
    market_2023 = [
        ("USA", 57139681.69, 35.60, -4.39, 14),
        ("IND", 1614786.15, 1.01, 47.62, 10),
        ("GBR", 15342401.26, 9.56, -5.66, 10),
        ("ITA", 9069641.34, 5.65, -1.55, 10),
        ("KOR", 3193590.78, 1.99, 9.65, 10),
        ("NLD", 11977003.98, 7.46, -7.10, 10),
        ("AUS", 9521078.20, 5.93, -6.07, 10),
        ("DNK", 4019016.13, 2.50, 1.56, 10),
        ("CHN", 1784192.16, 1.11, 15.40, 10),
        ("FRA", 12658186.30, 7.89, 1.68, 5),
        ("JPN", 4190000.00, 2.61, 2.84, 13),
        ("ESP", 2870000.00, 1.79, 4.18, 6),
    ]
    cat_splits = {"DINNERWARE": 0.30, "MUG_CUP": 0.32, "TEA_SET": 0.20, "VASE_DECOR": 0.18}
    q_splits = {1: 0.215, 2: 0.238, 3: 0.262, 4: 0.285}

    for code, val23, share23, cagr, trends in market_2023:
        cagr_rate = cagr / 100.0
        val19 = val23 / ((1 + cagr_rate) ** 4)
        for year in range(2019, 2024):
            annual = val23 if year == 2023 else val19 * ((1 + cagr_rate) ** (year - 2019))
            for q in range(1, 5):
                for cat, cw in cat_splits.items():
                    v = round(annual * q_splits[q] * cw, 2)
                    w = round(v / 5.1, 2)
                    cur.execute(
                        """
                        INSERT INTO fact_market_demand (
                            time_key, market_key, product_key, trade_flow,
                            trade_value_usd, net_weight_kg, market_share_pct,
                            yoy_growth_rate, search_interest_score, keyword_breakout_pct
                        )
                        VALUES (%s, %s, %s, 'Export', %s, %s, %s, %s, %s, %s);
                        """,
                        (
                            time_keys[(year, q)],
                            market_keys[code],
                            cat_product_keys[cat],
                            v,
                            w,
                            share23,
                            cagr,
                            trends,
                            5000.0 if code in ("USA", "IND") else 120.0,
                        ),
                    )

    # 8. Seed fact_customer_review (aggregated buckets matching 1,186 reviews / 1,818 aspects)
    review_buckets = [
        ("MUG_CUP", ("Etsy", "Positive", "Design & Color"), 4, 0.88, 29.84, 152, 1, 0),
        ("MUG_CUP", ("Etsy", "Negative", "Packaging"), 2, 0.18, 29.84, 167, 0, 1),
        ("MUG_CUP", ("Etsy", "Neutral", "Price/Value"), 3, 0.51, 29.84, 104, 0, 0),
        ("TEA_SET", ("Etsy", "Positive", "Heat/Dishwasher"), 5, 0.91, 25.60, 142, 1, 0),
        ("TEA_SET", ("Etsy", "Negative", "Packaging"), 2, 0.21, 25.60, 138, 0, 1),
        ("TEA_SET", ("Etsy", "Neutral", "Price/Value"), 3, 0.50, 25.60, 73, 0, 0),
        ("VASE_DECOR", ("Etsy", "Positive", "Design & Color"), 5, 0.89, 31.39, 106, 1, 0),
        ("VASE_DECOR", ("Etsy", "Negative", "Glaze Durability"), 2, 0.19, 31.39, 116, 0, 1),
        ("VASE_DECOR", ("Etsy", "Neutral", "Price/Value"), 3, 0.49, 31.39, 50, 0, 0),
        ("DINNERWARE", ("Etsy", "Positive", "Heat/Dishwasher"), 5, 0.90, 48.76, 54, 1, 0),
        ("DINNERWARE", ("Etsy", "Negative", "Packaging"), 2, 0.20, 48.76, 51, 0, 1),
        ("DINNERWARE", ("Etsy", "Neutral", "Price/Value"), 3, 0.52, 48.76, 31, 0, 0),
        ("VASE_DECOR", ("Amazon", "Negative", "Packaging"), 2, 0.15, 31.39, 2, 0, 1),
    ]
    for cat, asp_key, stars, sscore, price, rcnt, pflag, nflag in review_buckets:
        cur.execute(
            """
            INSERT INTO fact_customer_review (
                time_key, market_key, product_key, aspect_key,
                rating_stars, sentiment_score, market_price_usd,
                review_count, positive_review_flag, negative_review_flag
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
            """,
            (
                time_keys[(2023, 4)],
                market_keys["USA"],
                intl_keys[cat],
                aspect_keys[asp_key],
                stars,
                sscore,
                price,
                rcnt,
                pflag,
                nflag,
            ),
        )

    # 9. Seed fact_supplier_recommendation
    recs = [
        ("USA", 201, "ML1", 120000, 4.80, 20000, 14, 96.0, 80.32, 74.5, 92.4, 3500),
        ("USA", 202, "ML1", 310000, 12.40, 16000, 14, 93.0, 80.32, 61.4, 89.8, 1800),
        ("USA", 204, "TGG", 205000, 8.20, 11000, 16, 94.0, 80.32, 73.9, 90.5, 1600),
        ("GBR", 203, "ML1", 240000, 9.60, 12000, 15, 95.0, 54.64, 62.5, 86.2, 1400),
        ("IND", 202, "ML1", 310000, 12.40, 16000, 14, 95.0, 57.93, 61.4, 87.5, 1500),
        ("JPN", 205, "BT", 255000, 10.20, 7500, 20, 96.0, 46.80, 71.5, 88.9, 900),
    ]
    for mcode, pid, scode, pvnd, pusd, cap, lt, amatch, mdem, marg, omatch, qty in recs:
        cur.execute(
            """
            INSERT INTO fact_supplier_recommendation (
                time_key, market_key, product_key, supplier_key,
                domestic_price_vnd, domestic_price_usd, supplier_monthly_capacity,
                lead_time_days, attribute_match_score, market_demand_score,
                estimated_margin_pct, overall_matching_score,
                recommended_order_qty, estimated_total_cost_vnd
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
            """,
            (
                time_keys[(2023, 4)],
                market_keys[mcode],
                dom_keys[pid],
                sup_keys[scode],
                pvnd,
                pusd,
                cap,
                lt,
                amatch,
                mdem,
                marg,
                omatch,
                qty,
                pvnd * qty,
            ),
        )

    conn.commit()
    print("Seeded ceramic_bi_db OLAP Star Schema successfully.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed PostgreSQL ceramic_bi_db for Apache Superset")
    parser.add_argument("--host", default=os.getenv("PGHOST", "localhost"))
    parser.add_argument("--port", type=int, default=int(os.getenv("PGPORT", "5432")))
    parser.add_argument("--dbname", default=os.getenv("PGDATABASE", "ceramic_bi_db"))
    parser.add_argument("--user", default=os.getenv("PGUSER", "postgres"))
    parser.add_argument("--password", default=os.getenv("PGPASSWORD", ""))
    parser.add_argument("--init-schema", action="store_true", help="Run 02_init_olap_star_schema.sql first")
    parser.add_argument("--init-views", action="store_true", help="Run 03_superset_bi_views.sql after seeding")
    args = parser.parse_args()

    superset_dir = Path(__file__).resolve().parent
    db_dir = superset_dir.parent / "database"

    with get_connection(args) as conn:
        if args.init_schema:
            sql_olap = (db_dir / "02_init_olap_star_schema.sql").read_text(encoding="utf-8")
            with conn.cursor() as cur:
                cur.execute(sql_olap)
            conn.commit()
            print("Executed 02_init_olap_star_schema.sql")

        seed_star_schema(conn)

        if args.init_views:
            sql_views = (superset_dir / "03_superset_bi_views.sql").read_text(encoding="utf-8")
            with conn.cursor() as cur:
                cur.execute(sql_views)
            conn.commit()
            print("Created Apache Superset BI views (vw_superset_d1..d4).")


if __name__ == "__main__":
    main()
