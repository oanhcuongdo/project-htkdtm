"""CF-013G-H: Chạy Analytics Lab đọc chỉ đọc từ reporting.v_current_prices (PostgreSQL hoặc CSV)."""

from __future__ import annotations

import argparse
import io
import json
import os
import statistics
import subprocess
import sys
from pathlib import Path

import pandas as pd

from analytics.descriptive_stats import compute_descriptive_stats
from analytics.trend_analysis import compute_trend_metrics, compute_volatility_std

READ_ONLY_SQL = (
    "SELECT source_code, series_code, unit, effective_date, value "
    "FROM reporting.v_current_prices ORDER BY series_code, effective_date"
)


def load_dataframe_from_csv(path: str | Path) -> pd.DataFrame:
    return pd.read_csv(path)


def load_dataframe_from_postgres(dsn: str) -> pd.DataFrame:
    try:
        import psycopg2  # type: ignore
    except ImportError:
        try:
            import psycopg  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "Cần psycopg2 hoặc psycopg để kết nối trực tiếp, hoặc truyền --csv từ nguồn chỉ đọc."
            ) from exc
        with psycopg.connect(dsn, autocommit=False) as conn:
            conn.execute("BEGIN READ ONLY")
            df = pd.read_sql_query(READ_ONLY_SQL, conn)
            conn.rollback()
            return df

    conn = psycopg2.connect(dsn)
    try:
        conn.set_session(readonly=True)
        return pd.read_sql_query(READ_ONLY_SQL, conn)
    finally:
        conn.close()


def analyze_all_series(df: pd.DataFrame) -> list[dict]:
    results = []
    for series_code, group in df.groupby("series_code", sort=True):
        stats = compute_descriptive_stats(group)
        std_val = compute_volatility_std(group)
        trend = compute_trend_metrics(group)
        last = trend.iloc[-1] if not trend.empty else None
        vals = [float(v) for v in group["value"]]
        if vals:
            assert abs(stats.mean - round(statistics.mean(vals), 4)) < 1e-6
            assert abs(stats.median - round(statistics.median(vals), 4)) < 1e-6
            if std_val is not None and len(vals) >= 2:
                assert abs(std_val - round(statistics.stdev(vals), 4)) < 1e-6
        results.append({
            "series_code": series_code,
            "source_code": stats.source_code,
            "unit": stats.unit,
            "period_start": stats.period_start,
            "period_end": stats.period_end,
            "count": stats.count,
            "mean": stats.mean,
            "median": stats.median,
            "min_value": stats.min_value,
            "max_value": stats.max_value,
            "std_dev": std_val,
            "last_ma7": None if last is None or pd.isna(last["ma7"]) else float(last["ma7"]),
            "last_ma14": None if last is None or pd.isna(last["ma14"]) else float(last["ma14"]),
            "last_signed_pct_change": (
                None if last is None or pd.isna(last["signed_pct_change"]) else float(last["signed_pct_change"])
            ),
        })
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Chạy Analytics Lab chỉ đọc từ PostgreSQL/CSV.")
    parser.add_argument("--csv", help="Đường dẫn tệp CSV xuất từ reporting.v_current_prices.")
    parser.add_argument(
        "--dsn-env",
        default="CAFEFLOW_ANALYTICS_DATABASE_URL",
        help="Tên biến môi trường chứa DSN chỉ đọc PostgreSQL (mặc định: CAFEFLOW_ANALYTICS_DATABASE_URL).",
    )
    args = parser.parse_args(argv)

    if args.csv:
        df = load_dataframe_from_csv(args.csv)
    else:
        dsn = os.environ.get(args.dsn_env, "").strip()
        if not dsn:
            raise SystemExit(f"Thiếu biến môi trường {args.dsn_env} hoặc tham số --csv.")
        df = load_dataframe_from_postgres(dsn)

    summary = analyze_all_series(df)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
