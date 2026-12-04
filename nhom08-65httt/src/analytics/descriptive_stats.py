"""CF-013A-C: Đọc dữ liệu sạch một chuỗi giá cà phê và tính thống kê mô tả bằng Pandas."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import pandas as pd

REQUIRED_COLUMNS = ("source_code", "series_code", "unit", "effective_date", "value")


@dataclass(frozen=True)
class DescriptiveStats:
    """Kết quả thống kê mô tả cho một chuỗi giá đơn nhất."""

    source_code: str | None
    series_code: str | None
    unit: str | None
    period_start: str | None
    period_end: str | None
    count: int
    mean: float | None
    median: float | None
    min_value: float | None
    max_value: float | None


def validate_series_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Kiểm tra hợp lệ dữ liệu đầu vào: đúng cột, một chuỗi, một đơn vị, không null/âm/trùng ngày."""
    missing_cols = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_cols:
        raise ValueError(f"Thieu cot bat buoc: {', '.join(missing_cols)}")

    if df.empty:
        return df.copy()

    cleaned = df.copy()

    if cleaned["source_code"].isna().any() or cleaned["series_code"].isna().any() or cleaned["unit"].isna().any():
        raise ValueError("Thieu thong tin source_code, series_code hoac unit.")

    if cleaned["source_code"].nunique() > 1 or cleaned["series_code"].nunique() > 1:
        raise ValueError("Khong duoc tron nhieu chuoi hoac nhieu nguon trong mot lan thong ke.")

    if cleaned["unit"].nunique() > 1:
        raise ValueError("Khong duoc tron nhieu don vi trong mot lan thong ke.")

    parsed_dates = pd.to_datetime(cleaned["effective_date"], errors="coerce")
    if parsed_dates.isna().any():
        raise ValueError("Ton tai ngay effective_date khong hop le hoac rong.")
    cleaned["effective_date"] = parsed_dates.dt.date

    if cleaned["effective_date"].duplicated().any():
        raise ValueError("Ton tai ngay effective_date bi trung trong chuoi.")

    numeric_values = pd.to_numeric(cleaned["value"], errors="coerce")
    if numeric_values.isna().any() or (numeric_values <= 0).any():
        raise ValueError("Gia tri value phai la so duong va khong duoc rong.")
    cleaned["value"] = numeric_values.astype(float)

    return cleaned.sort_values("effective_date").reset_index(drop=True)


def load_series_csv(csv_path: str | Path) -> pd.DataFrame:
    """Đọc tệp CSV sạch một chuỗi giá cà phê và kiểm tra tính hợp lệ."""
    df = pd.read_csv(csv_path)
    return validate_series_dataframe(df)


def compute_descriptive_stats(df: pd.DataFrame, *, decimals: int = 4) -> DescriptiveStats:
    """Tính count, mean, median, min, max bằng Pandas cho một chuỗi giá đã kiểm tra."""
    validated = validate_series_dataframe(df)
    if validated.empty:
        return DescriptiveStats(
            source_code=None,
            series_code=None,
            unit=None,
            period_start=None,
            period_end=None,
            count=0,
            mean=None,
            median=None,
            min_value=None,
            max_value=None,
        )

    series_values = validated["value"]
    return DescriptiveStats(
        source_code=str(validated["source_code"].iloc[0]),
        series_code=str(validated["series_code"].iloc[0]),
        unit=str(validated["unit"].iloc[0]),
        period_start=validated["effective_date"].iloc[0].isoformat(),
        period_end=validated["effective_date"].iloc[-1].isoformat(),
        count=int(series_values.count()),
        mean=round(float(series_values.mean()), decimals),
        median=round(float(series_values.median()), decimals),
        min_value=round(float(series_values.min()), decimals),
        max_value=round(float(series_values.max()), decimals),
    )


def build_dataframe_from_records(records: Iterable[dict]) -> pd.DataFrame:
    """Tạo DataFrame từ danh sách dict bản ghi đọc được từ SQL/API để kiểm thử."""
    return pd.DataFrame(list(records), columns=list(REQUIRED_COLUMNS))

