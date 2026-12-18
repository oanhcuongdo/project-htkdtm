"""
Tập đánh giá giả lập có nhãn cố định và khả năng tái lập cho Anomaly Detection (AI-ANOM-03).
- Nhãn ground-truth (is_true_anomaly) được định nghĩa độc lập theo kịch bản nghiệp vụ,
  KHÔNG sinh từ đầu ra của Z-score hay Isolation Forest.
- Bao gồm đủ 5 nhóm tình huống: giao dịch bình thường, chi tiêu đột biến, giao dịch giờ khuya,
  nhóm ít dữ liệu và nhóm chi tiêu cố định (std = 0).
- Chỉ dùng đánh giá nội bộ trên dữ liệu giả lập, không đại diện kết quả production.
"""

from datetime import date, timedelta
from typing import Any, Dict, List

import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score

from .isolation_forest import AnomalyDetectionService
from .zscore_detector import ZScoreDetector


def build_synthetic_anomaly_benchmark(seed: int = 42) -> pd.DataFrame:
    """
    Tạo tập đánh giá giả lập cố định gồm 104 giao dịch chi tiêu (94 bình thường, 10 bất thường)
    với kịch bản phân bố theo thời gian liên tục (2026-01-01 đến 2026-11-30).
    """
    rng = np.random.default_rng(seed)
    rows: List[Dict[str, Any]] = []
    tx_id = 1

    # 1. Danh mục 1 — Ăn uống & Cà phê: 40 giao dịch bình thường (~40k..85k, ban ngày)
    start_food = date(2026, 1, 2)
    for i in range(40):
        amt = float(np.round(rng.uniform(42_000.0, 82_000.0), -2))
        d = start_food + timedelta(days=i * 7)
        rows.append(
            {
                "transaction_id": tx_id,
                "category_id": 1,
                "category_name": "Ăn uống & Cà phê",
                "abs_amount": amt,
                "signed_amount": -amt,
                "full_date": d,
                "hour": int(rng.choice([8, 12, 13, 18, 19])),
                "is_weekend": d.weekday() >= 5,
                "scenario": "normal_food",
                "is_true_anomaly": False,
            }
        )
        tx_id += 1

    # 2. Danh mục 4 — Xăng xe & Đi lại: 20 giao dịch bình thường (~45k..120k, ban ngày)
    start_trans = date(2026, 1, 5)
    for i in range(20):
        amt = float(np.round(rng.uniform(48_000.0, 118_000.0), -2))
        d = start_trans + timedelta(days=i * 14)
        rows.append(
            {
                "transaction_id": tx_id,
                "category_id": 4,
                "category_name": "Xăng xe & Đi lại",
                "abs_amount": amt,
                "signed_amount": -amt,
                "full_date": d,
                "hour": int(rng.choice([7, 8, 17, 18])),
                "is_weekend": d.weekday() >= 5,
                "scenario": "normal_transport",
                "is_true_anomaly": False,
            }
        )
        tx_id += 1

    # 3. Danh mục 6 — Mua sắm & Đồ dùng: 20 giao dịch bình thường (~150k..450k, ban ngày)
    start_shop = date(2026, 1, 10)
    for i in range(20):
        amt = float(np.round(rng.uniform(160_000.0, 440_000.0), -2))
        d = start_shop + timedelta(days=i * 14)
        rows.append(
            {
                "transaction_id": tx_id,
                "category_id": 6,
                "category_name": "Mua sắm & Đồ dùng",
                "abs_amount": amt,
                "signed_amount": -amt,
                "full_date": d,
                "hour": int(rng.choice([10, 14, 16, 20])),
                "is_weekend": d.weekday() >= 5,
                "scenario": "normal_shopping",
                "is_true_anomaly": False,
            }
        )
        tx_id += 1

    # 4. Nhóm chi tiêu cố định (Danh mục 2 — Tiền thuê nhà): 10 tháng cố định đúng 3,500,000 (std = 0)
    for month in range(1, 11):
        d = date(2026, month, 1)
        rows.append(
            {
                "transaction_id": tx_id,
                "category_id": 2,
                "category_name": "Tiền thuê nhà & Phòng trọ",
                "abs_amount": 3_500_000.0,
                "signed_amount": -3_500_000.0,
                "full_date": d,
                "hour": 9,
                "is_weekend": d.weekday() >= 5,
                "scenario": "fixed_recurring_rent",
                "is_true_anomaly": False,
            }
        )
        tx_id += 1

    # 5. Nhóm ít dữ liệu (Danh mục 9 — Du lịch & Nghỉ dưỡng): 2 giao dịch ban ngày bình thường
    for d, amt in ((date(2026, 4, 30), 1_200_000.0), (date(2026, 8, 15), 1_500_000.0)):
        rows.append(
            {
                "transaction_id": tx_id,
                "category_id": 9,
                "category_name": "Du lịch & Nghỉ dưỡng",
                "abs_amount": amt,
                "signed_amount": -amt,
                "full_date": d,
                "hour": 14,
                "is_weekend": d.weekday() >= 5,
                "scenario": "low_sample_category_normal",
                "is_true_anomaly": False,
            }
        )
        tx_id += 1

    # 6. Giao dịch giá trị nhỏ ban đêm (< 1,000,000 VND): 2 giao dịch bình thường (không cảnh báo)
    for d, amt, h in ((date(2026, 5, 12), 65_000.0, 1), (date(2026, 7, 20), 180_000.0, 2)):
        rows.append(
            {
                "transaction_id": tx_id,
                "category_id": 1,
                "category_name": "Ăn uống & Cà phê",
                "abs_amount": amt,
                "signed_amount": -amt,
                "full_date": d,
                "hour": h,
                "is_weekend": d.weekday() >= 5,
                "scenario": "small_late_night_normal",
                "is_true_anomaly": False,
            }
        )
        tx_id += 1

    # 7. 10 giao dịch bất thường thực sự theo kịch bản nghiệp vụ (độc lập với thuật toán)
    anomaly_specs = [
        # Đột biến chi tiêu ban ngày (ăn uống / mua sắm / đi lại)
        (1, "Ăn uống & Cà phê", 2_800_000.0, date(2026, 10, 18), 19, "spike_daytime_food"),
        (1, "Ăn uống & Cà phê", 3_500_000.0, date(2026, 11, 2), 20, "spike_daytime_food"),
        (1, "Ăn uống & Cà phê", 4_200_000.0, date(2026, 11, 15), 12, "spike_daytime_food"),
        (6, "Mua sắm & Đồ dùng", 6_500_000.0, date(2026, 10, 25), 15, "spike_daytime_shopping"),
        (6, "Mua sắm & Đồ dùng", 8_000_000.0, date(2026, 11, 18), 16, "spike_daytime_shopping"),
        (4, "Xăng xe & Đi lại", 2_400_000.0, date(2026, 11, 9), 11, "spike_daytime_transport"),
        # Giao dịch giá trị cao vào khung giờ khuya (0h..4h, >= 1,000,000 VND)
        (6, "Mua sắm & Đồ dùng", 1_800_000.0, date(2026, 11, 5), 2, "late_night_high_value"),
        (1, "Ăn uống & Cà phê", 2_200_000.0, date(2026, 11, 12), 1, "late_night_high_value"),
        (9, "Du lịch & Nghỉ dưỡng", 3_200_000.0, date(2026, 11, 22), 3, "late_night_low_sample_cat"),
        # Đột biến trên nhóm chi tiêu cố định (tiền thuê nhà bình thường 3.5tr cố định -> đột biến 15tr)
        (2, "Tiền thuê nhà & Phòng trọ", 15_000_000.0, date(2026, 11, 1), 9, "spike_fixed_category"),
    ]
    for cat_id, cat_name, amt, d, h, scen in anomaly_specs:
        rows.append(
            {
                "transaction_id": tx_id,
                "category_id": cat_id,
                "category_name": cat_name,
                "abs_amount": amt,
                "signed_amount": -amt,
                "full_date": d,
                "hour": h,
                "is_weekend": d.weekday() >= 5,
                "scenario": scen,
                "is_true_anomaly": True,
            }
        )
        tx_id += 1

    return pd.DataFrame(rows)


def _compute_binary_metrics(df: pd.DataFrame, y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, Any]:
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    tn, fp, fn, tp = [int(v) for v in cm.ravel()]

    fp_rows = df[(y_true == 0) & (y_pred == 1)]
    fn_rows = df[(y_true == 1) & (y_pred == 0)]

    return {
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "confusion_matrix": cm.tolist(),
        "fp_scenarios": fp_rows["scenario"].tolist(),
        "fn_scenarios": fn_rows["scenario"].tolist(),
    }


def evaluate_anomaly_detectors(
    seed: int = 42,
    contamination: float = 0.03,
    min_anomaly_amount: float = 1_000_000.0,
) -> Dict[str, Any]:
    """
    So sánh Z-score đơn lẻ, Isolation Forest đơn lẻ và Ensemble (batch & historical)
    trên cùng tập đánh giá giả lập cố định.
    """
    bench = build_synthetic_anomaly_benchmark(seed=seed)
    y_true = bench["is_true_anomaly"].astype(int).to_numpy()

    z_scored = ZScoreDetector.compute_category_zscores(bench)
    y_pred_z = z_scored["is_zscore_anomaly"].astype(int).to_numpy()

    svc = AnomalyDetectionService(contamination=contamination, min_anomaly_amount=min_anomaly_amount)
    ens_batch = svc.score_dataframe(bench, mode="batch")
    y_pred_if_batch = (ens_batch["if_pred"] == -1).astype(int).to_numpy()
    y_pred_ens_batch = ens_batch["is_anomaly"].astype(int).to_numpy()

    ens_hist = svc.score_dataframe(bench, mode="historical")
    y_pred_if_hist = (ens_hist["if_pred"] == -1).astype(int).to_numpy()
    y_pred_ens_hist = ens_hist["is_anomaly"].astype(int).to_numpy()

    return {
        "benchmark_info": {
            "name": "SYNTHETIC_ANOMALY_BENCHMARK_104",
            "seed": seed,
            "total_transactions": int(len(bench)),
            "true_anomalies": int(y_true.sum()),
            "true_normals": int(len(y_true) - y_true.sum()),
            "contamination": contamination,
            "min_anomaly_amount": min_anomaly_amount,
            "scenario_counts": bench["scenario"].value_counts().to_dict(),
            "note": "Du lieu gia lap co nhan doc lap theo kich ban nghiep vu; khong phai ket qua production.",
        },
        "methods": {
            "zscore_only": _compute_binary_metrics(bench, y_true, y_pred_z),
            "isolation_forest_only_batch": _compute_binary_metrics(bench, y_true, y_pred_if_batch),
            "isolation_forest_only_historical": _compute_binary_metrics(bench, y_true, y_pred_if_hist),
            "ensemble_batch": _compute_binary_metrics(bench, y_true, y_pred_ens_batch),
            "ensemble_historical": _compute_binary_metrics(bench, y_true, y_pred_ens_hist),
        },
    }
