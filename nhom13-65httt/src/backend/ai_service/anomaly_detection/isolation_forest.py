import time
from datetime import datetime
from typing import Dict, Any, List
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from sqlalchemy import text

from api.dependencies import get_db_session
from .zscore_detector import ZScoreDetector


class AnomalyDetectionService:
    """
    Dịch vụ phát hiện giao dịch bất thường kết hợp:
    1. Isolation Forest đa chiều (Số tiền log, tỷ lệ so với trung vị danh mục, khung giờ khuya, Z-Score).
    2. Z-Score thống kê theo từng danh mục (> 2.5 sigma).
    Hỗ trợ 2 chế độ:
    - mode='batch' (mặc định cho detect_and_update_db): fit IsolationForest trên toàn bộ kỳ của user_id.
    - mode='historical': fit IsolationForest chỉ trên lịch sử chặt (< t) để tránh rò rỉ tương lai khi đánh giá.
    Tự động cập nhật cờ is_anomaly và anomaly_score ngược lại vào bảng fact_transactions theo đúng user_id.
    """

    MIN_ISOLATION_FOREST_SAMPLES: int = 5
    RATIO_TO_MEDIAN_THRESHOLD: float = 4.0
    VALID_MODES = frozenset({"batch", "historical"})

    def __init__(self, contamination: float = 0.03, min_anomaly_amount: float = 1_000_000.0):
        if isinstance(contamination, bool) or not isinstance(contamination, (int, float)):
            raise ValueError("contamination phải là số thực trong khoảng (0, 0.5].")
        contamination_f = float(contamination)
        if not np.isfinite(contamination_f) or contamination_f <= 0.0 or contamination_f > 0.5:
            raise ValueError("contamination phải nằm trong khoảng (0, 0.5].")

        if isinstance(min_anomaly_amount, bool) or not isinstance(min_anomaly_amount, (int, float)):
            raise ValueError("min_anomaly_amount phải là số không âm hữu hạn.")
        min_amt_f = float(min_anomaly_amount)
        if not np.isfinite(min_amt_f) or min_amt_f < 0.0:
            raise ValueError("min_anomaly_amount phải là số không âm hữu hạn.")

        self.contamination = contamination_f
        self.min_anomaly_amount = min_amt_f

    @staticmethod
    def _safe_ratio_to_median(abs_amount: pd.Series, cat_median: pd.Series, cat_count: pd.Series) -> pd.Series:
        """Tính tỷ lệ abs_amount / cat_median an toàn: trả về 1.0 khi median <= 0, không hữu hạn hoặc cold-start."""
        amt = pd.to_numeric(abs_amount, errors="coerce").astype(float).replace([np.inf, -np.inf], np.nan)
        med = pd.to_numeric(cat_median, errors="coerce").astype(float).replace([np.inf, -np.inf], np.nan)
        cnt = pd.to_numeric(cat_count, errors="coerce").fillna(0).astype(int)

        valid = amt.notna() & med.notna() & (amt > 0.0) & (med > 0.0) & (cnt > 0)
        ratio = pd.Series(1.0, index=abs_amount.index, dtype=float)
        if valid.any():
            computed = (amt[valid] / med[valid]).replace([np.inf, -np.inf], 1.0).fillna(1.0)
            ratio.loc[valid] = np.clip(computed, 0.0, 1e6)
        return ratio

    @staticmethod
    def _safe_weekend_series(df: pd.DataFrame) -> pd.Series:
        if "is_weekend" not in df.columns:
            return pd.Series(0.0, index=df.index, dtype=float)
        raw = df["is_weekend"].map(
            lambda v: 1.0 if (v is True or v == 1 or str(v).strip().lower() in {"true", "1"}) else 0.0
        )
        return raw.astype(float)

    def _fit_and_score_isolation_forest_batch(self, X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        n = len(X)
        if n < self.MIN_ISOLATION_FOREST_SAMPLES:
            return np.ones(n, dtype=int), np.zeros(n, dtype=float)

        # Dữ liệu phương sai bằng 0 trên mọi đặc trưng -> không tách bất thường bằng IF
        if np.all(np.ptp(X, axis=0) == 0.0):
            return np.ones(n, dtype=int), np.zeros(n, dtype=float)

        scaler = StandardScaler()
        X_scaled = np.nan_to_num(scaler.fit_transform(X), nan=0.0, posinf=0.0, neginf=0.0)

        iso = IsolationForest(
            n_estimators=150,
            contamination=self.contamination,
            random_state=42,
        )
        if_preds = iso.fit_predict(X_scaled)  # -1 = anomaly, 1 = normal
        raw_decision = np.nan_to_num(iso.decision_function(X_scaled), nan=0.0, posinf=0.0, neginf=0.0)

        min_d, max_d = float(raw_decision.min()), float(raw_decision.max())
        if max_d > min_d:
            if_scores = (max_d - raw_decision) / (max_d - min_d)
        else:
            if_scores = np.zeros(n, dtype=float)
        return if_preds, np.clip(if_scores, 0.0, 1.0)

    def _fit_and_score_isolation_forest_historical(
        self, df: pd.DataFrame, X: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray]:
        """
        Đánh giá Isolation Forest theo lịch sử (walk-forward theo bucket thời gian):
        mỗi bucket thời gian t chỉ dùng các giao dịch chặt < t để fit StandardScaler + IsolationForest,
        tránh rò rỉ dữ liệu tương lai trong quá trình đánh giá lịch sử.
        """
        n = len(X)
        if_preds = np.ones(n, dtype=int)
        if_scores = np.zeros(n, dtype=float)

        time_col = ZScoreDetector._detect_time_column(df)
        if time_col is None or n < self.MIN_ISOLATION_FOREST_SAMPLES:
            return if_preds, if_scores

        parsed_time = pd.to_datetime(df[time_col], errors="coerce")
        all_positions = list(range(n))
        ts_keys = ZScoreDetector._build_timestamp_keys(df, time_col, all_positions, parsed_time)

        buckets: dict = {}
        for p in all_positions:
            key = ts_keys[p]
            if key is not None:
                buckets.setdefault(key, []).append(p)

        history_positions: list[int] = []
        for ts_key in sorted(buckets.keys()):
            bucket_pos = buckets[ts_key]
            if len(history_positions) >= self.MIN_ISOLATION_FOREST_SAMPLES:
                X_hist = X[history_positions]
                if not np.all(np.ptp(X_hist, axis=0) == 0.0):
                    scaler = StandardScaler()
                    X_hist_scaled = np.nan_to_num(scaler.fit_transform(X_hist), nan=0.0, posinf=0.0, neginf=0.0)
                    X_cur_scaled = np.nan_to_num(scaler.transform(X[bucket_pos]), nan=0.0, posinf=0.0, neginf=0.0)

                    iso = IsolationForest(
                        n_estimators=150,
                        contamination=self.contamination,
                        random_state=42,
                    )
                    iso.fit(X_hist_scaled)
                    hist_dec = np.nan_to_num(iso.decision_function(X_hist_scaled), nan=0.0, posinf=0.0, neginf=0.0)
                    cur_preds = iso.predict(X_cur_scaled)
                    cur_dec = np.nan_to_num(iso.decision_function(X_cur_scaled), nan=0.0, posinf=0.0, neginf=0.0)

                    min_d, max_d = float(hist_dec.min()), float(hist_dec.max())
                    if max_d > min_d:
                        cur_scores = np.clip((max_d - cur_dec) / (max_d - min_d), 0.0, 1.0)
                    else:
                        cur_scores = np.where(cur_preds == -1, 1.0, 0.0)

                    for idx_in_bucket, pos in enumerate(bucket_pos):
                        if_preds[pos] = int(cur_preds[idx_in_bucket])
                        if_scores[pos] = float(cur_scores[idx_in_bucket])

            history_positions.extend(bucket_pos)

        return if_preds, np.clip(if_scores, 0.0, 1.0)

    def score_dataframe(self, df: pd.DataFrame, mode: str = "batch") -> pd.DataFrame:
        """
        Chấm điểm bất thường Ensemble (Z-Score + Isolation Forest + quy tắc giờ khuya) trên DataFrame.
        - mode='batch': fit Isolation Forest trên toàn bộ DataFrame đầu vào.
        - mode='historical': fit Isolation Forest theo cửa sổ mở rộng quá khứ (< t), không nhìn tương lai.
        """
        if mode not in self.VALID_MODES:
            raise ValueError(f"mode không hợp lệ: {mode}. Chỉ hỗ trợ {sorted(self.VALID_MODES)}.")

        if df.empty:
            empty = ZScoreDetector.compute_category_zscores(df)
            for col, dtype in (
                ("log_amount", float),
                ("ratio_to_median", float),
                ("is_late_night", float),
                ("is_weekend_num", float),
                ("if_pred", int),
                ("if_score", float),
                ("anomaly_score", float),
                ("is_anomaly", bool),
                ("anomaly_reason", object),
            ):
                empty[col] = pd.Series(dtype=dtype)
            return empty

        # Bước 1: Tính Z-Score theo từng danh mục
        scored = ZScoreDetector.compute_category_zscores(df)

        # Bước 2: Xây dựng đặc trưng đa chiều an toàn, hữu hạn cho Isolation Forest
        safe_abs = np.clip(pd.to_numeric(scored["abs_amount"], errors="coerce").fillna(0.0).astype(float), 0.0, None)
        scored["log_amount"] = np.log1p(safe_abs)
        scored["ratio_to_median"] = self._safe_ratio_to_median(
            scored["abs_amount"], scored["cat_median"], scored["cat_count"]
        )
        scored["is_late_night"] = ZScoreDetector._is_late_night_series(scored).astype(float)
        scored["is_weekend_num"] = self._safe_weekend_series(scored)

        feature_cols = ["log_amount", "ratio_to_median", "z_score", "is_late_night", "is_weekend_num"]
        X = scored[feature_cols].replace([np.inf, -np.inf], np.nan).fillna(0.0).to_numpy(dtype=float)

        if mode == "historical":
            if_preds, if_scores = self._fit_and_score_isolation_forest_historical(scored, X)
        else:
            if_preds, if_scores = self._fit_and_score_isolation_forest_batch(X)

        # Chuẩn hóa điểm Z-Score về thang [0.0, 1.0]
        z_vals = np.nan_to_num(scored["z_score"].to_numpy(dtype=float), nan=0.0, posinf=0.0, neginf=0.0)
        z_scores_norm = np.clip(z_vals / 5.0, 0.0, 1.0)

        # Điểm tổng hợp Ensemble hữu hạn trong [0.0, 0.9999]
        ensemble_scores = np.clip(0.55 * if_scores + 0.45 * z_scores_norm, 0.0, 0.9999)
        ensemble_scores = np.nan_to_num(ensemble_scores, nan=0.0, posinf=0.9999, neginf=0.0)

        scored["if_pred"] = if_preds
        scored["if_score"] = np.round(if_scores, 4)
        scored["anomaly_score"] = np.round(ensemble_scores, 4)

        has_cat_name = "category_name" in scored.columns

        def _decide(row):
            reasons = []
            is_anom = False
            amt = float(row["abs_amount"])
            cat_label = row["category_name"] if has_cat_name else f"ID {row.get('category_id', '?')}"

            if row["z_score"] > ZScoreDetector.Z_THRESHOLD and amt >= self.min_anomaly_amount:
                is_anom = True
                reasons.append(
                    f"Chi tiêu vượt ngưỡng {row['z_score']:.2f}σ so với trung bình danh mục '{cat_label}'"
                )

            if row["is_late_night"] == 1.0 and amt >= self.min_anomaly_amount:
                is_anom = True
                hour_val = pd.to_numeric(row.get("hour", 0), errors="coerce")
                hour_int = int(hour_val) if np.isfinite(hour_val) else 0
                reasons.append(f"Phát sinh giao dịch giá trị cao ({amt:,.0f} VND) lúc {hour_int}h đêm")

            if (
                row["if_pred"] == -1
                and row["ratio_to_median"] >= self.RATIO_TO_MEDIAN_THRESHOLD
                and amt >= self.min_anomaly_amount
            ):
                is_anom = True
                reasons.append(
                    f"Isolation Forest phát hiện lệch chuẩn gấp {row['ratio_to_median']:.1f}x trung vị danh mục"
                )

            return is_anom, "; ".join(reasons)

        decisions = scored.apply(_decide, axis=1)
        scored["is_anomaly"] = [bool(d[0]) for d in decisions]
        scored["anomaly_reason"] = [d[1] for d in decisions]

        # Tăng điểm tin cậy lên >= 0.82 đối với các giao dịch đã xác định bất thường rõ ràng
        scored.loc[scored["is_anomaly"], "anomaly_score"] = np.maximum(
            scored.loc[scored["is_anomaly"], "anomaly_score"], 0.82
        ).round(4)
        return scored

    def detect_and_update_db(self, user_id: int, persist: bool = True, mode: str = "batch") -> Dict[str, Any]:
        if user_id is None or isinstance(user_id, bool) or not isinstance(user_id, int) or user_id <= 0:
            raise ValueError("user_id phải là số nguyên dương hợp lệ.")
        if mode not in self.VALID_MODES:
            raise ValueError(f"mode không hợp lệ: {mode}. Chỉ hỗ trợ {sorted(self.VALID_MODES)}.")

        t0 = time.time()
        started_at = datetime.now()

        with get_db_session() as db:
            rows = db.execute(
                text("""
                    SELECT
                        f.transaction_id,
                        f.category_id,
                        c.category_name,
                        ABS(f.amount)::FLOAT AS abs_amount,
                        f.amount::FLOAT AS signed_amount,
                        f.clean_description,
                        f.raw_description,
                        d.full_date,
                        d.hour,
                        d.is_weekend,
                        a.account_name
                    FROM fact_transactions f
                    JOIN dim_date d ON f.date_id = d.date_id
                    JOIN dim_category c ON f.category_id = c.category_id
                    JOIN dim_account a ON f.account_id = a.account_id
                    WHERE f.user_id = :uid
                      AND f.direction = 'EXPENSE'
                      AND f.is_internal_transfer = FALSE
                    ORDER BY f.transaction_id
                """),
                {"uid": user_id},
            ).mappings().all()

            if not rows:
                return {
                    "status": "empty",
                    "user_id": user_id,
                    "total_evaluated": 0,
                    "anomalies_detected": 0,
                    "anomalies": [],
                }

            df = self.score_dataframe(pd.DataFrame([dict(r) for r in rows]), mode=mode)

            if persist:
                # Chỉ reset trạng thái cũ và cập nhật giao dịch thuộc đúng user_id
                db.execute(
                    text("UPDATE fact_transactions SET is_anomaly = FALSE, anomaly_score = 0.0 WHERE user_id = :uid"),
                    {"uid": user_id},
                )
                for _, row in df.iterrows():
                    db.execute(
                        text("""
                            UPDATE fact_transactions
                            SET is_anomaly = :is_anom, anomaly_score = :score
                            WHERE transaction_id = :tx_id AND user_id = :uid
                        """),
                        {
                            "is_anom": bool(row["is_anomaly"]),
                            "score": float(row["anomaly_score"]),
                            "tx_id": int(row["transaction_id"]),
                            "uid": user_id,
                        },
                    )

                duration = round(time.time() - t0, 2)
                db.execute(
                    text("""
                        INSERT INTO pipeline_execution_logs (
                            pipeline_name, status, records_processed, records_failed,
                            duration_seconds, started_at, finished_at
                        ) VALUES (
                            'AI_Anomaly_Detection', 'SUCCESS', :proc, 0, :dur, :start_at, :end_at
                        )
                    """),
                    {
                        "proc": len(df),
                        "dur": duration,
                        "start_at": started_at,
                        "end_at": datetime.now(),
                    },
                )

            anomalies_df = df[df["is_anomaly"]].sort_values("anomaly_score", ascending=False)
            anomalies_list: List[Dict[str, Any]] = [
                {
                    "transaction_id": int(r["transaction_id"]),
                    "full_date": str(r["full_date"]),
                    "hour": int(r["hour"]) if pd.notna(r["hour"]) else 0,
                    "account_name": r["account_name"],
                    "category_name": r["category_name"],
                    "amount": float(r["signed_amount"]),
                    "description": r["clean_description"] or r["raw_description"],
                    "z_score": round(float(r["z_score"]), 2),
                    "anomaly_score": float(r["anomaly_score"]),
                    "reason": r["anomaly_reason"],
                }
                for _, r in anomalies_df.iterrows()
            ]

        return {
            "model": "Ensemble IsolationForest + Category Z-Score (>2.5σ)",
            "evaluation_mode": mode,
            "user_id": user_id,
            "total_evaluated": int(len(df)),
            "anomalies_detected": len(anomalies_list),
            "anomaly_rate_pct": round(len(anomalies_list) * 100.0 / max(len(df), 1), 2),
            "persisted_to_db": persist,
            "duration_seconds": round(time.time() - t0, 2),
            "anomalies": anomalies_list,
        }
