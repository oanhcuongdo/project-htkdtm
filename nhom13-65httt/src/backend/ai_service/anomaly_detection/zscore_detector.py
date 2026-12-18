import heapq
from typing import Optional, Tuple
import numpy as np
import pandas as pd


class _RunningMedian:
    """Duy trì trung vị động bằng hai heap trong O(log N) mỗi bước thêm."""

    def __init__(self) -> None:
        self._low: list[float] = []   # max-heap (lưu giá trị âm)
        self._high: list[float] = []  # min-heap

    def add(self, value: float) -> None:
        if not self._low or value <= -self._low[0]:
            heapq.heappush(self._low, -value)
        else:
            heapq.heappush(self._high, value)

        if len(self._low) > len(self._high) + 1:
            heapq.heappush(self._high, -heapq.heappop(self._low))
        elif len(self._high) > len(self._low):
            heapq.heappush(self._low, -heapq.heappop(self._high))

    def median(self) -> float:
        if not self._low:
            return 0.0
        if len(self._low) > len(self._high):
            return float(-self._low[0])
        return float((-self._low[0] + self._high[0]) / 2.0)


class ZScoreDetector:
    """
    Phát hiện giao dịch chi tiêu đột biến bằng thống kê Z-Score theo từng danh mục chi tiêu.
    Ngưỡng cảnh báo chuẩn theo Đề cương: Z > 2.5 sigma (chi tiêu tăng đột biến so với mức tham chiếu)
    kết hợp quy tắc giao dịch giá trị cao vào khung giờ khuya (0h–4h, >= 1.000.000 VND).
    """

    Z_THRESHOLD: float = 2.5
    MIN_REFERENCE_SAMPLES: int = 3
    MIN_STD: float = 1.0
    LATE_NIGHT_HOURS = frozenset({0, 1, 2, 3, 4})
    LATE_NIGHT_MIN_AMOUNT: float = 1_000_000.0
    TIME_COLUMNS = ("full_date", "transaction_time", "created_at")

    @classmethod
    def _extract_abs_amounts(cls, df: pd.DataFrame) -> pd.Series:
        """Chuẩn hóa cột giá trị chi tiêu về trị tuyệt đối hữu hạn (NaN cho giá trị thiếu/Inf)."""
        if "abs_amount" in df.columns:
            raw = pd.to_numeric(df["abs_amount"], errors="coerce")
        elif "amount" in df.columns:
            raw = pd.to_numeric(df["amount"], errors="coerce")
        else:
            raw = pd.Series(np.nan, index=df.index, dtype=float)

        clean = raw.astype(float).replace([np.inf, -np.inf], np.nan)
        return clean.abs()

    @classmethod
    def _detect_time_column(cls, df: pd.DataFrame) -> Optional[str]:
        for col in cls.TIME_COLUMNS:
            if col in df.columns:
                parsed = pd.to_datetime(df[col], errors="coerce")
                if parsed.notna().any():
                    return col
        return None

    CLOCK_INFERRED_COLUMNS = ("transaction_clock_inferred", "is_clock_inferred", "clock_inferred")

    @staticmethod
    def _parse_bool_flag(value: object) -> bool:
        """Chuyển đổi an toàn giá trị boolean/chuỗi/NA; chỉ trả True với giá trị khẳng định."""
        if value is None or pd.isna(value):
            return False
        if isinstance(value, (bool, np.bool_)):
            return bool(value)
        if isinstance(value, (int, float, np.integer, np.floating)):
            return float(value) == 1.0
        if isinstance(value, str):
            return value.strip().lower() in {"true", "1"}
        return False

    @classmethod
    def _is_clock_inferred_series(cls, df: pd.DataFrame) -> pd.Series:
        """Trả về mask True cho các dòng có giờ bị suy diễn mặc định (thiếu thông tin giờ gốc)."""
        inferred = pd.Series(False, index=df.index, dtype=bool)
        for col in cls.CLOCK_INFERRED_COLUMNS:
            if col in df.columns:
                col_mask = df[col].map(cls._parse_bool_flag).astype(bool)
                inferred = inferred | col_mask
        return inferred

    @classmethod
    def _is_late_night_series(cls, df: pd.DataFrame) -> pd.Series:
        if "hour" not in df.columns:
            return pd.Series(False, index=df.index, dtype=bool)
        hours = pd.to_numeric(df["hour"], errors="coerce").astype(float)
        finite_int = np.isfinite(hours) & (hours == np.floor(hours))
        inferred_clock = cls._is_clock_inferred_series(df)
        return finite_int & hours.isin(cls.LATE_NIGHT_HOURS) & (~inferred_clock)

    @classmethod
    def _build_timestamp_keys(
        cls,
        df: pd.DataFrame,
        time_col: str,
        pos_list: list[int],
        parsed_time: pd.Series,
    ) -> dict[int, Optional[Tuple[pd.Timestamp, int]]]:
        """
        Tạo khóa thời gian theo bucket cho từng dòng trong nhóm.
        - Nếu time_col == 'full_date' và mọi dòng có ngày hợp lệ đều có 'hour' nguyên 0..23 -> bucket theo (ngày, giờ).
        - Ngược lại -> bucket theo chính parsed_time (không suy diễn thứ tự từ vị trí hàng khi trùng mốc thời gian).
        - Dòng thiếu/sai timestamp trả về None (không xếp về tương lai).
        """
        use_hour_bucket = False
        parsed_hour: Optional[pd.Series] = None
        if time_col == "full_date" and "hour" in df.columns:
            parsed_hour = pd.to_numeric(df["hour"], errors="coerce").astype(float)
            valid_date_pos = [p for p in pos_list if pd.notna(parsed_time.iloc[p])]
            if valid_date_pos and all(
                np.isfinite(parsed_hour.iloc[p])
                and parsed_hour.iloc[p] == np.floor(parsed_hour.iloc[p])
                and 0 <= int(parsed_hour.iloc[p]) <= 23
                for p in valid_date_pos
            ):
                use_hour_bucket = True

        keys: dict[int, Optional[Tuple[pd.Timestamp, int]]] = {}
        for p in pos_list:
            ts = parsed_time.iloc[p]
            if pd.isna(ts):
                keys[p] = None
            elif use_hour_bucket and parsed_hour is not None:
                keys[p] = (pd.Timestamp(ts).normalize(), int(parsed_hour.iloc[p]))
            else:
                keys[p] = (pd.Timestamp(ts), 0)
        return keys

    @staticmethod
    def _loo_median(sorted_vals: np.ndarray, val: float) -> float:
        """Tính trung vị Leave-One-Out trong O(1) từ mảng đã sắp xếp độ dài M >= 2."""
        m = len(sorted_vals)
        mid = m // 2
        if m % 2 == 0:
            # M chẵn -> sau khi bỏ 1 phần tử còn lẻ (2k - 1)
            return float(sorted_vals[mid]) if val <= sorted_vals[mid - 1] else float(sorted_vals[mid - 1])
        # M lẻ -> sau khi bỏ 1 phần tử còn chẵn (2k)
        if val < sorted_vals[mid]:
            return float(0.5 * (sorted_vals[mid] + sorted_vals[mid + 1]))
        if val > sorted_vals[mid]:
            return float(0.5 * (sorted_vals[mid - 1] + sorted_vals[mid]))
        return float(0.5 * (sorted_vals[mid - 1] + sorted_vals[mid + 1]))

    @classmethod
    def compute_category_zscores(cls, df: pd.DataFrame) -> pd.DataFrame:
        """
        Nhận DataFrame chứa tối thiểu cột ['category_id'] và ['abs_amount'] (hoặc ['amount']),
        tùy chọn ['hour', 'full_date' / 'transaction_time' / 'created_at', 'transaction_id'].
        Trả về DataFrame bổ sung ['cat_mean', 'cat_std', 'cat_median', 'cat_count', 'z_score', 'is_zscore_anomaly']:
        - Không để giao dịch đang đánh giá làm lệch mean/std tham chiếu của chính nó.
        - Khi có cột thời gian, gom theo bucket thời gian thực và chỉ dùng lịch sử chặt (< t) bằng
          thuật toán trực tuyến Welford + hai heap trong O(N log N); không dùng thứ tự hàng tùy ý
          khi trùng timestamp; dòng thiếu/sai timestamp không sử dụng dữ liệu tương lai.
        - Khi không có cột thời gian, dùng Leave-One-Out (LOO) trong O(N log N) trong cùng danh mục.
        - Đảm bảo z_score và các thống kê tham chiếu luôn hữu hạn (không NaN/Inf).
        """
        result = df.copy()
        if result.empty:
            result["cat_mean"] = pd.Series(dtype=float)
            result["cat_std"] = pd.Series(dtype=float)
            result["cat_median"] = pd.Series(dtype=float)
            result["cat_count"] = pd.Series(dtype=int)
            result["z_score"] = pd.Series(dtype=float)
            result["is_zscore_anomaly"] = pd.Series(dtype=bool)
            return result

        abs_amounts = cls._extract_abs_amounts(result)
        result["abs_amount"] = abs_amounts.fillna(0.0)
        valid_amount_mask = abs_amounts.notna()

        n = len(result)
        cat_mean = np.zeros(n, dtype=float)
        cat_std = np.zeros(n, dtype=float)
        cat_median = np.zeros(n, dtype=float)
        cat_count = np.zeros(n, dtype=int)
        z_scores = np.zeros(n, dtype=float)

        if "category_id" not in result.columns:
            result["cat_mean"] = cat_mean
            result["cat_std"] = cat_std
            result["cat_median"] = cat_median
            result["cat_count"] = cat_count
            result["z_score"] = z_scores
            is_late_night = cls._is_late_night_series(result)
            result["is_zscore_anomaly"] = (
                valid_amount_mask & is_late_night & (result["abs_amount"] >= cls.LATE_NIGHT_MIN_AMOUNT)
            )
            return result

        time_col = cls._detect_time_column(result)
        parsed_time = pd.to_datetime(result[time_col], errors="coerce") if time_col is not None else None

        # Gom nhóm theo category_id bằng vị trí hàng (an toàn cả khi DataFrame có index trùng lặp)
        cat_series = result["category_id"]
        valid_cat_mask = cat_series.notna()
        cat_groups: dict = {}
        for p in np.flatnonzero(valid_cat_mask.to_numpy()):
            cat_groups.setdefault(cat_series.iloc[p], []).append(int(p))

        for _, pos_list in cat_groups.items():
            if time_col is not None and parsed_time is not None:
                ts_keys = cls._build_timestamp_keys(result, time_col, pos_list, parsed_time)
                buckets: dict[Tuple[pd.Timestamp, int], list[int]] = {}
                invalid_ts_pos: list[int] = []

                for p in pos_list:
                    key = ts_keys[p]
                    if key is None:
                        invalid_ts_pos.append(p)
                    else:
                        buckets.setdefault(key, []).append(p)

                # Dòng thiếu hoặc sai timestamp không suy diễn thứ tự và không đọc dữ liệu tương lai
                for p in invalid_ts_pos:
                    val = float(abs_amounts.iloc[p]) if valid_amount_mask.iloc[p] else np.nan
                    cat_count[p] = 0
                    if np.isfinite(val):
                        cat_mean[p] = val
                        cat_median[p] = val
                    cat_std[p] = 0.0
                    z_scores[p] = 0.0

                # Duyệt từng bucket thời gian tăng dần: chấm điểm toàn bộ bucket trên lịch sử chặt (< t), sau đó mới cập nhật
                running_n = 0
                running_mean = 0.0
                running_m2 = 0.0
                running_med = _RunningMedian()

                for ts_key in sorted(buckets.keys()):
                    bucket_positions = buckets[ts_key]
                    ref_n = running_n
                    mean_val = running_mean
                    std_val = float(np.sqrt(running_m2 / (ref_n - 1))) if ref_n >= 2 else 0.0
                    med_val = running_med.median() if ref_n > 0 else 0.0

                    for p in bucket_positions:
                        val = float(abs_amounts.iloc[p]) if valid_amount_mask.iloc[p] else np.nan
                        cat_count[p] = ref_n

                        if ref_n > 0:
                            cat_mean[p] = mean_val
                            cat_median[p] = med_val
                            cat_std[p] = std_val
                            if (
                                np.isfinite(val)
                                and ref_n >= cls.MIN_REFERENCE_SAMPLES
                                and np.isfinite(std_val)
                                and std_val >= cls.MIN_STD
                            ):
                                z = (val - mean_val) / std_val
                                z_scores[p] = float(z) if np.isfinite(z) else 0.0
                        elif np.isfinite(val):
                            cat_mean[p] = val
                            cat_median[p] = val
                            cat_std[p] = 0.0

                    # Cập nhật thống kê lịch sử (Welford + 2-heap) sau khi đã chấm điểm xong cả bucket
                    for p in bucket_positions:
                        if valid_amount_mask.iloc[p]:
                            val = float(abs_amounts.iloc[p])
                            running_n += 1
                            delta = val - running_mean
                            running_mean += delta / running_n
                            delta2 = val - running_mean
                            running_m2 += delta * delta2
                            running_med.add(val)
            else:
                # Không có cột thời gian -> Leave-One-Out trong O(N log N)
                valid_positions = [p for p in pos_list if valid_amount_mask.iloc[p]]
                valid_set = set(valid_positions)
                m = len(valid_positions)

                if m > 0:
                    vals = np.array([float(abs_amounts.iloc[p]) for p in valid_positions], dtype=float)
                    sorted_vals = np.sort(vals)
                    global_mean = float(np.mean(vals))
                    shifted = vals - global_mean
                    global_ss = float(np.sum(shifted * shifted))
                    global_std = float(np.sqrt(global_ss / (m - 1))) if m >= 2 else 0.0
                    global_med = float(np.median(sorted_vals))
                else:
                    sorted_vals = np.array([], dtype=float)
                    global_mean = 0.0
                    global_ss = 0.0
                    global_std = 0.0
                    global_med = 0.0

                for p in pos_list:
                    if p not in valid_set:
                        # Dòng có amount không hợp lệ (NaN/Inf): tham chiếu toàn bộ mẫu hợp lệ của nhóm nhưng z_score = 0.0
                        cat_count[p] = m
                        cat_mean[p] = global_mean
                        cat_std[p] = global_std
                        cat_median[p] = global_med
                        z_scores[p] = 0.0
                        continue

                    val = float(abs_amounts.iloc[p])
                    ref_n = m - 1
                    cat_count[p] = ref_n

                    if ref_n == 0:
                        cat_mean[p] = val
                        cat_median[p] = val
                        cat_std[p] = 0.0
                        z_scores[p] = 0.0
                        continue

                    u = val - global_mean
                    mean_val = global_mean - (u / ref_n)
                    if ref_n >= 2:
                        ss_loo = max(0.0, global_ss - (m / ref_n) * (u * u))
                        std_val = float(np.sqrt(ss_loo / (ref_n - 1)))
                    else:
                        std_val = 0.0
                    med_val = cls._loo_median(sorted_vals, val)

                    cat_mean[p] = mean_val
                    cat_median[p] = med_val
                    cat_std[p] = std_val

                    if ref_n >= cls.MIN_REFERENCE_SAMPLES and np.isfinite(std_val) and std_val >= cls.MIN_STD:
                        z = (val - mean_val) / std_val
                        z_scores[p] = float(z) if np.isfinite(z) else 0.0

        result["cat_mean"] = cat_mean
        result["cat_std"] = cat_std
        result["cat_median"] = cat_median
        result["cat_count"] = cat_count
        result["z_score"] = z_scores

        is_late_night = cls._is_late_night_series(result)
        result["is_zscore_anomaly"] = valid_amount_mask & (
            (result["z_score"] > cls.Z_THRESHOLD)
            | (is_late_night & (result["abs_amount"] >= cls.LATE_NIGHT_MIN_AMOUNT))
        )
        return result
