"""CF-013D-F: Phân tích xu hướng giá cà phê (MA7, MA14, biến động có dấu, độ lệch chuẩn, tổng hợp tuần/tháng)."""

from __future__ import annotations

import pandas as pd

from analytics.descriptive_stats import validate_series_dataframe


def compute_trend_metrics(df: pd.DataFrame, *, decimals: int = 4) -> pd.DataFrame:
    """Tính MA7, MA14 theo số quan sát và biến động có dấu theo từng ngày quan sát."""
    validated = validate_series_dataframe(df)
    if validated.empty:
        result = validated.copy()
        for col in ("ma7", "ma14", "signed_change", "signed_pct_change"):
            result[col] = pd.Series(dtype="float64")
        return result

    result = validated.copy()
    result["ma7"] = result["value"].rolling(window=7, min_periods=7).mean().round(decimals)
    result["ma14"] = result["value"].rolling(window=14, min_periods=14).mean().round(decimals)

    prev_value = result["value"].shift(1)
    result["signed_change"] = (result["value"] - prev_value).round(decimals)
    result["signed_pct_change"] = (((result["value"] - prev_value) / prev_value) * 100).round(decimals)
    return result


def compute_volatility_std(df: pd.DataFrame, *, decimals: int = 4) -> float | None:
    """Tính độ lệch chuẩn mẫu (ddof=1) của chuỗi giá; trả None nếu có ít hơn 2 quan sát."""
    validated = validate_series_dataframe(df)
    if len(validated) < 2:
        return None
    return round(float(validated["value"].std(ddof=1)), decimals)


def aggregate_period_summary(
    df: pd.DataFrame,
    *,
    period: str = "W",
    decimals: int = 4,
) -> pd.DataFrame:
    """Tổng hợp thống kê theo tuần ('W') hoặc tháng ('M') kèm số quan sát, không cộng giá hay điền thiếu."""
    if period not in {"W", "M"}:
        raise ValueError("period chi ho tro 'W' (tuan) hoac 'M' (thang).")

    validated = validate_series_dataframe(df)
    columns = [
        "period_label",
        "source_code",
        "series_code",
        "unit",
        "observation_count",
        "mean",
        "min_value",
        "max_value",
    ]
    if validated.empty:
        return pd.DataFrame(columns=columns)

    work = validated.copy()
    dt_index = pd.to_datetime(work["effective_date"])
    work["period_label"] = dt_index.dt.to_period(period).astype(str)

    grouped = (
        work.groupby(["period_label", "source_code", "series_code", "unit"], sort=True)["value"]
        .agg(
            observation_count="count",
            mean="mean",
            min_value="min",
            max_value="max",
        )
        .reset_index()
    )
    for col in ("mean", "min_value", "max_value"):
        grouped[col] = grouped[col].round(decimals)
    return grouped[columns]

