"""
Unit tests cho AI-ANOM-02: Hoàn thiện Isolation Forest & Ensemble AnomalyDetectionService.
Kiểm tra validate tham số, cold-start, dữ liệu phương sai bằng 0, ratio_to_median khi median=0,
dữ liệu thiếu/NaN/Inf/giá trị cực đoan, chế độ batch vs historical và tính hữu hạn của anomaly_score.
"""

from datetime import date

import numpy as np
import pandas as pd
import pytest

from ai_service.anomaly_detection.isolation_forest import AnomalyDetectionService


def test_parameter_validation_rejects_invalid_contamination_and_min_amount():
    with pytest.raises(ValueError):
        AnomalyDetectionService(contamination=0.0)
    with pytest.raises(ValueError):
        AnomalyDetectionService(contamination=0.6)
    with pytest.raises(ValueError):
        AnomalyDetectionService(contamination=float("nan"))
    with pytest.raises(ValueError):
        AnomalyDetectionService(min_anomaly_amount=-100.0)
    with pytest.raises(ValueError):
        AnomalyDetectionService().score_dataframe(pd.DataFrame(), mode="unknown")


def test_cold_start_and_empty_dataframe_handled_safely():
    svc = AnomalyDetectionService()
    empty = pd.DataFrame(columns=["transaction_id", "category_id", "abs_amount", "hour", "is_weekend"])
    res_empty = svc.score_dataframe(empty)
    assert res_empty.empty
    assert "anomaly_score" in res_empty.columns and "is_anomaly" in res_empty.columns

    # Cold-start (< 5 giao dịch): bỏ qua IsolationForest, vẫn giữ điểm hữu hạn và quy tắc ban đêm
    small_df = pd.DataFrame(
        [
            {"transaction_id": 1, "category_id": 1, "category_name": "Ăn uống", "abs_amount": 50_000.0, "hour": 12, "is_weekend": False},
            {"transaction_id": 2, "category_id": 1, "category_name": "Ăn uống", "abs_amount": 60_000.0, "hour": 12, "is_weekend": False},
            {"transaction_id": 3, "category_id": 1, "category_name": "Ăn uống", "abs_amount": 2_000_000.0, "hour": 2, "is_weekend": True},
        ]
    )
    res_small = svc.score_dataframe(small_df)
    assert (res_small["if_pred"] == 1).all()
    assert np.all(np.isfinite(res_small["anomaly_score"].to_numpy()))
    assert bool(res_small[res_small["transaction_id"] == 3].iloc[0]["is_anomaly"]) is True


def test_zero_variance_constant_category_produces_finite_zero_anomalies():
    # Chi tiêu cố định (tiền nhà 3.5tr lặp lại 10 tháng, cùng giờ, cùng ngày thường) -> phương sai bằng 0
    df = pd.DataFrame(
        [
            {
                "transaction_id": i,
                "category_id": 2,
                "category_name": "Tiền thuê nhà",
                "abs_amount": 3_500_000.0,
                "hour": 9,
                "is_weekend": False,
                "full_date": date(2026, i, 1),
            }
            for i in range(1, 11)
        ]
    )
    res = AnomalyDetectionService().score_dataframe(df, mode="batch")
    assert np.all(np.isfinite(res["anomaly_score"].to_numpy()))
    assert not res["is_anomaly"].any()
    assert (res["if_pred"] == 1).all()


def test_ratio_to_median_when_median_zero_or_missing_and_extreme_values():
    df = pd.DataFrame(
        [
            {"transaction_id": 1, "category_id": 1, "category_name": "Ăn uống", "abs_amount": 0.0, "hour": 12, "is_weekend": None},
            {"transaction_id": 2, "category_id": 1, "category_name": "Ăn uống", "abs_amount": 0.0, "hour": 12, "is_weekend": False},
            {"transaction_id": 3, "category_id": 1, "category_name": "Ăn uống", "abs_amount": 0.0, "hour": 12, "is_weekend": False},
            {"transaction_id": 4, "category_id": 1, "category_name": "Ăn uống", "abs_amount": np.nan, "hour": np.nan, "is_weekend": None},
            {"transaction_id": 5, "category_id": 1, "category_name": "Ăn uống", "abs_amount": np.inf, "hour": 12, "is_weekend": False},
            {"transaction_id": 6, "category_id": 1, "category_name": "Ăn uống", "abs_amount": 500_000.0, "hour": 12, "is_weekend": False},
        ]
    )
    res = AnomalyDetectionService().score_dataframe(df, mode="batch")
    # Khi cat_median == 0, ratio_to_median phải là 1.0 (không chia cho 1.0 tạo tỷ lệ 500,000x)
    tx6 = res[res["transaction_id"] == 6].iloc[0]
    assert tx6["ratio_to_median"] == 1.0
    assert np.all(np.isfinite(res["anomaly_score"].to_numpy()))
    assert ((res["anomaly_score"] >= 0.0) & (res["anomaly_score"] <= 0.9999)).all()


def test_historical_mode_does_not_leak_future_transactions_into_isolation_forest():
    # 12 giao dịch bình thường (~50k) ngày 1..12, giao dịch #13 (2,000,000) ngày 13,
    # và một chuỗi giao dịch tương lai cực lớn (50,000,000) ở ngày 14..18.
    base_rows = [
        {
            "transaction_id": i,
            "category_id": 1,
            "category_name": "Ăn uống",
            "abs_amount": 48_000.0 + (i % 5) * 1_000.0,
            "hour": 12,
            "is_weekend": False,
            "full_date": date(2026, 11, i),
        }
        for i in range(1, 13)
    ]
    tx13 = {
        "transaction_id": 13,
        "category_id": 1,
        "category_name": "Ăn uống",
        "abs_amount": 2_000_000.0,
        "hour": 12,
        "is_weekend": False,
        "full_date": date(2026, 11, 13),
    }
    future_rows = [
        {
            "transaction_id": 13 + j,
            "category_id": 1,
            "category_name": "Ăn uống",
            "abs_amount": 50_000_000.0,
            "hour": 12,
            "is_weekend": False,
            "full_date": date(2026, 11, 13 + j),
        }
        for j in range(1, 6)
    ]

    svc = AnomalyDetectionService(contamination=0.1)
    res_without_future = svc.score_dataframe(pd.DataFrame(base_rows + [tx13]), mode="historical")
    res_with_future = svc.score_dataframe(pd.DataFrame(base_rows + [tx13] + future_rows), mode="historical")

    row_a = res_without_future[res_without_future["transaction_id"] == 13].iloc[0]
    row_b = res_with_future[res_with_future["transaction_id"] == 13].iloc[0]

    # Ở mode='historical', điểm số của tx #13 hoàn toàn bất biến trước việc thêm giao dịch tương lai
    assert row_a["if_pred"] == row_b["if_pred"]
    assert np.isclose(row_a["if_score"], row_b["if_score"])
    assert np.isclose(row_a["anomaly_score"], row_b["anomaly_score"])
    assert bool(row_b["is_anomaly"]) is True
