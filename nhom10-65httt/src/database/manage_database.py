#!/usr/bin/env python3
"""
Công cụ xây dựng và quản lý cơ sở dữ liệu hệ thống BI Khách sạn (Nhóm 10 - 65HTTT).
Phụ trách: Bùi Ngọc Tùng Sơn (2351160546)

Chức năng chính:
  - init      : Khởi tạo lược đồ Star Schema (SQLite), nạp 03_seed_data.sql và tạo KPI Views.
  - validate  : Kiểm tra chất lượng dữ liệu (thiếu dữ liệu, trùng lặp, giá trị bất thường, nhất quán KPI).
  - import    : Nạp dữ liệu giá phòng từ tệp CSV (chuẩn hóa, phát hiện trùng/lỗi và ghi etl_import_log).
  - report    : Chạy các truy vấn tổng hợp KPI từ các View phân tích BI.
"""

from __future__ import annotations

import argparse
import csv
import datetime
import sqlite3
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "hotel_bi.db"
SCHEMA_SQL = BASE_DIR / "02_schema_sqlite.sql"
SEED_SQL = BASE_DIR / "03_seed_data.sql"
VIEWS_SQL = BASE_DIR / "04_kpi_views_and_queries.sql"


def connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def ensure_date_exists(conn: sqlite3.Connection, iso_date: str) -> int:
    parsed = datetime.date.fromisoformat(iso_date)
    date_id = int(parsed.strftime("%Y%m%d"))
    row = conn.execute("SELECT date_id FROM dim_date WHERE date_id = ?", (date_id,)).fetchone()
    if row:
        return date_id

    seasonality = [0.92, 0.96, 0.94, 0.98, 1.02, 1.08, 1.12, 1.09, 1.03, 1.01, 1.06, 1.18]
    m = parsed.month
    s_idx = seasonality[m - 1]
    season = "Cao điểm" if s_idx >= 1.08 else ("Thấp điểm" if s_idx <= 0.96 else "Trung bình")
    q = (m - 1) // 3 + 1
    dow = parsed.isoweekday()
    is_wknd = 1 if dow >= 6 else 0

    conn.execute(
        """
        INSERT INTO dim_date (
            date_id, full_date, day_of_month, month_num, month_label,
            quarter_num, year_num, day_of_week, is_weekend, season_name, seasonality_index
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (date_id, parsed.isoformat(), parsed.day, m, f"T.{m:02d}", q, parsed.year, dow, is_wknd, season, s_idx),
    )
    return date_id


def cmd_init(db_path: Path) -> None:
    if db_path.exists():
        db_path.unlink()

    with connect(db_path) as conn:
        for sql_file in (SCHEMA_SQL, SEED_SQL, VIEWS_SQL):
            conn.executescript(sql_file.read_text(encoding="utf-8"))

        counts = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("dim_hotel", "dim_room", "dim_date", "dim_channel", "fact_price", "fact_performance", "etl_import_log")
        }

    print(f"[OK] Đã khởi tạo CSDL tại: {db_path}")
    for table, count in counts.items():
        print(f"  - {table:<18}: {count} bản ghi")


def cmd_validate(db_path: Path) -> None:
    if not db_path.exists():
        raise SystemExit(f"[LỖI] Không tìm thấy CSDL tại {db_path}. Hãy chạy 'python manage_database.py init' trước.")

    with connect(db_path) as conn:
        print("=== 1. KIỂM TRA CHẤT LƯỢNG DỮ LIỆU TỔNG QUAN (vw_data_quality_summary) ===")
        for row in conn.execute("SELECT * FROM vw_data_quality_summary"):
            print(f"  - {row['table_name']:<18}: tổng={row['total_records']}, bản ghi lỗi={row['invalid_records']}")

        fk_violations = conn.execute("PRAGMA foreign_key_check;").fetchall()
        print(f"\n=== 2. KIỂM TRA TOÀN VẸN KHÓA NGOẠI ===")
        print(f"  - Số vi phạm khóa ngoại: {len(fk_violations)}")

        outliers = conn.execute(
            """
            SELECT h.hotel_name, r.room_type_name, d.full_date, fp.observed_price_vnd
            FROM fact_price fp
            JOIN dim_hotel h ON fp.hotel_id = h.hotel_id
            JOIN dim_room r ON fp.room_type_id = r.room_type_id
            JOIN dim_date d ON fp.stay_date_id = d.date_id
            WHERE fp.observed_price_vnd < 300000 OR fp.observed_price_vnd > 50000000
            """
        ).fetchall()
        print(f"\n=== 3. KIỂM TRA GIÁ TRỊ NGOẠI LỆ (< 300.000đ hoặc > 50.000.000đ) ===")
        print(f"  - Số bản ghi ngoại lệ: {len(outliers)}")

        kpi_mismatch = conn.execute(
            """
            SELECT COUNT(*) FROM fact_performance
            WHERE ABS(revpar_vnd - ROUND(room_revenue_vnd * 1.0 / available_rooms, 2)) > 1.0
               OR ABS(occupancy_rate_pct - ROUND(sold_rooms * 100.0 / available_rooms, 2)) > 0.05
            """
        ).fetchone()[0]
        print(f"\n=== 4. KIỂM TRA NHẤT QUÁN CÔNG THỨC KPI (Occupancy & RevPAR) ===")
        print(f"  - Số bản ghi sai lệch công thức: {kpi_mismatch}")


def cmd_import(db_path: Path, csv_path: Path) -> None:
    if not db_path.exists():
        raise SystemExit(f"[LỖI] Không tìm thấy CSDL tại {db_path}. Hãy chạy 'python manage_database.py init' trước.")
    if not csv_path.exists():
        raise SystemExit(f"[LỖI] Không tìm thấy tệp CSV: {csv_path}")

    with connect(db_path) as conn:
        hotels = {row["hotel_name"].lower(): row["hotel_id"] for row in conn.execute("SELECT hotel_id, hotel_name FROM dim_hotel")}
        rooms = {row["room_type_name"].lower(): row["room_type_id"] for row in conn.execute("SELECT room_type_id, room_type_name FROM dim_room")}
        manual_channel = conn.execute("SELECT channel_id FROM dim_channel WHERE channel_name = 'Dữ liệu nhập mẫu'").fetchone()
        channel_id = manual_channel["channel_id"] if manual_channel else 4

        total_rows = 0
        valid_rows = 0
        duplicate_rows = 0
        invalid_rows = 0
        errors: list[str] = []

        with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for idx, raw in enumerate(reader, start=2):
                total_rows += 1
                norm = {k.strip().lower(): (v or "").strip() for k, v in raw.items() if k}
                hotel_name = norm.get("hotel") or norm.get("khách sạn") or norm.get("khach san") or ""
                room_name = norm.get("roomtype") or norm.get("room type") or norm.get("loại phòng") or norm.get("loai phong") or ""
                price_str = norm.get("price") or norm.get("giá") or norm.get("gia") or ""
                date_str = norm.get("date") or norm.get("ngày") or norm.get("ngay") or "2025-12-20"

                hotel_id = hotels.get(hotel_name.lower())
                room_id = rooms.get(room_name.lower())
                try:
                    price = float(price_str.replace(",", "").replace(".", "")) if price_str.isdigit() else float(price_str)
                except ValueError:
                    price = -1.0

                if not hotel_id or not room_id or price <= 0:
                    invalid_rows += 1
                    errors.append(f"Dòng {idx}: dữ liệu không hợp lệ (hotel='{hotel_name}', room='{room_name}', price='{price_str}')")
                    continue

                try:
                    date_id = ensure_date_exists(conn, date_str)
                except ValueError:
                    invalid_rows += 1
                    errors.append(f"Dòng {idx}: ngày không đúng chuẩn YYYY-MM-DD ('{date_str}')")
                    continue

                tax_fee = round(price * 0.10, -3)
                try:
                    conn.execute(
                        """
                        INSERT INTO fact_price (
                            hotel_id, room_type_id, observed_date_id, stay_date_id,
                            channel_id, guest_count, observed_price_vnd, tax_fee_vnd,
                            cancellation_policy, is_simulated
                        ) VALUES (?, ?, ?, ?, ?, 2, ?, ?, 'Miễn phí hủy trước 24h', 1)
                        """,
                        (hotel_id, room_id, date_id, date_id, channel_id, price, tax_fee),
                    )
                    valid_rows += 1
                except sqlite3.IntegrityError:
                    duplicate_rows += 1

        status = "SUCCESS" if invalid_rows == 0 else ("PARTIAL" if valid_rows > 0 else "FAILED")
        notes = "; ".join(errors[:5]) if errors else "Nhập dữ liệu CSV thành công."
        conn.execute(
            """
            INSERT INTO etl_import_log (channel_id, file_name, total_rows, valid_rows, duplicate_rows, invalid_rows, status, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (channel_id, csv_path.name, total_rows, valid_rows, duplicate_rows, invalid_rows, status, notes),
        )

    print(f"[IMPORT {status}] Tệp: {csv_path.name}")
    print(f"  - Tổng dòng: {total_rows} | Hợp lệ: {valid_rows} | Trùng lặp: {duplicate_rows} | Lỗi: {invalid_rows}")
    for err in errors[:5]:
        print(f"  ! {err}")


def cmd_report(db_path: Path) -> None:
    if not db_path.exists():
        raise SystemExit(f"[LỖI] Không tìm thấy CSDL tại {db_path}. Hãy chạy 'python manage_database.py init' trước.")

    with connect(db_path) as conn:
        print("=== 1. XU HƯỚNG GIÁ PHÒNG QUAN SÁT & BIẾN ĐỘNG MoM (%) ===")
        for row in conn.execute("SELECT * FROM vw_price_monthly_trend ORDER BY year_num, month_num"):
            mom = f"{row['mom_price_change_pct']:+.2f}%" if row["mom_price_change_pct"] is not None else "N/A"
            print(
                f"  {row['month_label']} ({row['season_name']:<10}) | "
                f"Giá TB: {int(row['avg_observed_price_vnd']):>10,} đ | MoM: {mom:>7} | Bản ghi: {row['record_count']}"
            )

        print("\n=== 2. GIÁ PHÒNG TRUNG BÌNH THEO THÀNH PHỐ ===")
        city_rows = conn.execute(
            """
            SELECT city, SUM(hotel_count) AS hotels, ROUND(AVG(avg_observed_price_vnd), 0) AS avg_price
            FROM vw_price_by_city_segment
            GROUP BY city
            ORDER BY avg_price DESC
            """
        ).fetchall()
        for row in city_rows:
            print(f"  - {row['city']:<18}: {row['hotels']:>2} khách sạn | Giá TB quan sát: {int(row['avg_price']):>10,} đ")

        print("\n=== 3. TOP 5 KHÁCH SẠN THEO REVPAR (DỮ LIỆU MÔ PHỎNG) ===")
        for row in conn.execute("SELECT * FROM vw_performance_hotel_ranking ORDER BY revpar_rank LIMIT 5"):
            print(
                f"  #{row['revpar_rank']} {row['hotel_name']:<38} | "
                f"ADR: {int(row['avg_adr_vnd']):>10,} đ | Occ: {row['avg_occupancy_rate_pct']:>5.1f}% | "
                f"RevPAR: {int(row['avg_revpar_vnd']):>10,} đ"
            )


def main() -> None:
    parser = argparse.ArgumentParser(description="Quản lý CSDL Hệ thống BI Khách sạn (Nhóm 10 - 65HTTT)")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH, help="Đường dẫn tệp SQLite (mặc định: hotel_bi.db)")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="Khởi tạo schema, nạp dữ liệu mẫu và tạo KPI Views")
    sub.add_parser("validate", help="Kiểm tra chất lượng dữ liệu và nhất quán KPI")
    imp = sub.add_parser("import", help="Nhập bổ sung dữ liệu giá phòng từ tệp CSV")
    imp.add_argument("csv_file", type=Path, help="Đường dẫn tệp CSV")
    sub.add_parser("report", help="Chạy báo cáo tổng hợp KPI từ các View phân tích")

    args = parser.parse_args()
    if args.command == "init":
        cmd_init(args.db)
    elif args.command == "validate":
        cmd_validate(args.db)
    elif args.command == "import":
        cmd_import(args.db, args.csv_file)
    elif args.command == "report":
        cmd_report(args.db)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
