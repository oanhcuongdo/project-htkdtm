"""
Unit tests cho AI-ANOM-01: Hoàn thiện ZScoreDetector.
Kiểm tra ngưỡng 2.5 sigma, phân nhóm danh mục, Leave-One-Out, chống nhìn tương lai theo thời gian,
xử lý dữ liệu rỗng/ít mẫu/std=0/số âm/NaN/Inf, quy tắc ban đêm và tương thích Isolation Forest.
"""

from datetime import date

import numpy as np
import pandas as pd

from ai_service.anomaly_detection.zscore_detector import ZScoreDetector


def test_normal_and_anomalous_transactions_small_group_no_masking():
    # Nhóm chỉ có 6 mẫu (5 bình thường + 1 đột biến): công thức inclusive cũ không bao giờ vượt 2.5σ (Z_max=2.04)
    # Với Leave-One-Out, giao dịch đột biến không làm phình std tham chiếu nên được phát hiện chính xác.
    df = pd.DataFrame(
        [
            {"transaction_id": 1, "category_id": 1, "abs_amount": 48_000.0, "hour": 12},
            {"transaction_id": 2, "category_id": 1, "abs_amount": 50_000.0, "hour": 12},
            {"transaction_id": 3, "category_id": 1, "abs_amount": 52_000.0, "hour": 12},
            {"transaction_id": 4, "category_id": 1, "abs_amount": 49_000.0, "hour": 12},
            {"transaction_id": 5, "category_id": 1, "abs_amount": 51_000.0, "hour": 12},
            {"transaction_id": 6, "category_id": 1, "abs_amount": 200_000.0, "hour": 12},
        ]
    )
    scored = ZScoreDetector.compute_category_zscores(df)
    normal = scored[scored["transaction_id"] != 6]
    outlier = scored[scored["transaction_id"] == 6].iloc[0]

    assert not normal["is_zscore_anomaly"].any()
    assert bool(outlier["is_zscore_anomaly"]) is True
    assert outlier["z_score"] > ZScoreDetector.Z_THRESHOLD
    assert np.isclose(outlier["cat_mean"], 50_000.0)


def test_threshold_boundary_at_exactly_2_5_sigma():
    # Tạo 4 mẫu lịch sử có mean = 100_000, sample std (ddof=1) = 10_000:
    # [90k, 90k, 110k, 110k] -> mean=100k, var=400M/3 => std = sqrt(400_000_000 / 3)
    hist = [90_000.0, 90_000.0, 110_000.0, 110_000.0]
    ref_mean = float(np.mean(hist))
    ref_std = float(np.std(hist, ddof=1))

    exact_boundary = ref_mean + 2.5 * ref_std
    above_boundary = ref_mean + 2.51 * ref_std

    df_exact = pd.DataFrame(
        [
            {"transaction_id": i + 1, "category_id": 1, "abs_amount": v, "hour": 10, "full_date": date(2026, 11, i + 1)}
            for i, v in enumerate(hist)
        ]
        + [{"transaction_id": 5, "category_id": 1, "abs_amount": exact_boundary, "hour": 10, "full_date": date(2026, 11, 5)}]
    )
    df_above = pd.DataFrame(
        [
            {"transaction_id": i + 1, "category_id": 1, "abs_amount": v, "hour": 10, "full_date": date(2026, 11, i + 1)}
            for i, v in enumerate(hist)
        ]
        + [{"transaction_id": 5, "category_id": 1, "abs_amount": above_boundary, "hour": 10, "full_date": date(2026, 11, 5)}]
    )

    res_exact = ZScoreDetector.compute_category_zscores(df_exact).iloc[-1]
    res_above = ZScoreDetector.compute_category_zscores(df_above).iloc[-1]

    assert np.isclose(res_exact["z_score"], 2.5, atol=1e-9)
    assert bool(res_exact["is_zscore_anomaly"]) is False
    assert res_above["z_score"] > 2.5
    assert bool(res_above["is_zscore_anomaly"]) is True


def test_category_grouping_isolates_statistics_between_categories():
    # Danh mục 1 (ăn uống ~50k) vs Danh mục 2 (tiền nhà ~3.5tr..3.7tr)
    # Giao dịch 300k ở danh mục 1 là bất thường, nhưng 3.6tr ở danh mục 2 là bình thường.
    rows = [
        {"transaction_id": 1, "category_id": 1, "abs_amount": 48_000.0, "hour": 12, "full_date": date(2026, 11, 1)},
        {"transaction_id": 2, "category_id": 1, "abs_amount": 50_000.0, "hour": 12, "full_date": date(2026, 11, 2)},
        {"transaction_id": 3, "category_id": 1, "abs_amount": 52_000.0, "hour": 12, "full_date": date(2026, 11, 3)},
        {"transaction_id": 4, "category_id": 1, "abs_amount": 300_000.0, "hour": 12, "full_date": date(2026, 11, 4)},
        {"transaction_id": 5, "category_id": 2, "abs_amount": 3_500_000.0, "hour": 9, "full_date": date(2026, 8, 1)},
        {"transaction_id": 6, "category_id": 2, "abs_amount": 3_550_000.0, "hour": 9, "full_date": date(2026, 9, 1)},
        {"transaction_id": 7, "category_id": 2, "abs_amount": 3_650_000.0, "hour": 9, "full_date": date(2026, 10, 1)},
        {"transaction_id": 8, "category_id": 2, "abs_amount": 3_600_000.0, "hour": 9, "full_date": date(2026, 11, 1)},
    ]
    scored = ZScoreDetector.compute_category_zscores(pd.DataFrame(rows))

    tx_food_spike = scored[scored["transaction_id"] == 4].iloc[0]
    tx_rent_normal = scored[scored["transaction_id"] == 8].iloc[0]

    assert bool(tx_food_spike["is_zscore_anomaly"]) is True
    assert bool(tx_rent_normal["is_zscore_anomaly"]) is False


def test_historical_reference_never_uses_future_transactions():
    # Giao dịch ngày 4 (120k) là bất thường so với 3 ngày trước (50k, 52k, 48k),
    # kể cả khi tương lai ngày 5 xuất hiện giao dịch 50,000,000 làm lệch thống kê toàn cục.
    df = pd.DataFrame(
        [
            {"transaction_id": 5, "category_id": 1, "abs_amount": 50_000_000.0, "hour": 12, "full_date": date(2026, 11, 5)},
            {"transaction_id": 1, "category_id": 1, "abs_amount": 50_000.0, "hour": 12, "full_date": date(2026, 11, 1)},
            {"transaction_id": 2, "category_id": 1, "abs_amount": 52_000.0, "hour": 12, "full_date": date(2026, 11, 2)},
            {"transaction_id": 3, "category_id": 1, "abs_amount": 48_000.0, "hour": 12, "full_date": date(2026, 11, 3)},
            {"transaction_id": 4, "category_id": 1, "abs_amount": 120_000.0, "hour": 12, "full_date": date(2026, 11, 4)},
        ]
    )
    scored = ZScoreDetector.compute_category_zscores(df)

    # Giữ nguyên thứ tự hàng gốc của DataFrame đầu vào
    assert scored["transaction_id"].tolist() == [5, 1, 2, 3, 4]

    tx4 = scored[scored["transaction_id"] == 4].iloc[0]
    assert np.isclose(tx4["cat_mean"], 50_000.0)
    assert tx4["cat_count"] == 3
    assert tx4["z_score"] > ZScoreDetector.Z_THRESHOLD
    assert bool(tx4["is_zscore_anomaly"]) is True


def test_empty_small_group_and_zero_std_handled_safely():
    empty_df = pd.DataFrame(columns=["transaction_id", "category_id", "abs_amount", "hour"])
    res_empty = ZScoreDetector.compute_category_zscores(empty_df)
    assert res_empty.empty
    for col in ("cat_mean", "cat_std", "cat_median", "cat_count", "z_score", "is_zscore_anomaly"):
        assert col in res_empty.columns

    # Nhóm ít mẫu (< 3 mẫu tham chiếu) và nhóm độ lệch chuẩn bằng 0 (tiền nhà cố định)
    df = pd.DataFrame(
        [
            {"transaction_id": 1, "category_id": 9, "abs_amount": 500_000.0, "hour": 10},
            {"transaction_id": 2, "category_id": 9, "abs_amount": 9_000_000.0, "hour": 10},
            {"transaction_id": 3, "category_id": 2, "abs_amount": 3_500_000.0, "hour": 9},
            {"transaction_id": 4, "category_id": 2, "abs_amount": 3_500_000.0, "hour": 9},
            {"transaction_id": 5, "category_id": 2, "abs_amount": 3_500_000.0, "hour": 9},
            {"transaction_id": 6, "category_id": 2, "abs_amount": 3_500_000.0, "hour": 9},
        ]
    )
    scored = ZScoreDetector.compute_category_zscores(df)
    assert np.all(np.isfinite(scored["z_score"].values))
    assert (scored["z_score"] == 0.0).all()
    assert not scored["is_zscore_anomaly"].any()


def test_negative_expense_nan_and_infinity_do_not_corrupt_scores():
    df = pd.DataFrame(
        [
            {"transaction_id": 1, "category_id": 1, "amount": -48_000.0, "hour": 12},
            {"transaction_id": 2, "category_id": 1, "amount": -50_000.0, "hour": 12},
            {"transaction_id": 3, "category_id": 1, "amount": -52_000.0, "hour": 12},
            {"transaction_id": 4, "category_id": 1, "amount": np.nan, "hour": 2},
            {"transaction_id": 5, "category_id": 1, "amount": np.inf, "hour": 2},
            {"transaction_id": 6, "category_id": 1, "amount": -np.inf, "hour": 12},
            {"transaction_id": 7, "category_id": 1, "amount": -300_000.0, "hour": 12},
        ]
    )
    scored = ZScoreDetector.compute_category_zscores(df)

    assert np.all(np.isfinite(scored["z_score"].values))
    assert np.all(np.isfinite(scored["cat_mean"].values))
    assert np.all(np.isfinite(scored["cat_std"].values))
    assert np.all(np.isfinite(scored["cat_median"].values))

    for bad_id in (4, 5, 6):
        bad_row = scored[scored["transaction_id"] == bad_id].iloc[0]
        assert bad_row["z_score"] == 0.0
        assert bool(bad_row["is_zscore_anomaly"]) is False

    spike_row = scored[scored["transaction_id"] == 7].iloc[0]
    assert spike_row["abs_amount"] == 300_000.0
    assert spike_row["z_score"] > ZScoreDetector.Z_THRESHOLD
    assert bool(spike_row["is_zscore_anomaly"]) is True


def test_late_night_rule_hours_and_amount_threshold():
    # Đặt mỗi giao dịch ở danh mục riêng (< 3 mẫu tham chiếu => z_score = 0.0) để kiểm tra độc lập quy tắc ban đêm
    df = pd.DataFrame(
        [
            # 2h sáng nhưng < 1,000,000 -> không bật cờ ban đêm
            {"transaction_id": 1, "category_id": 6, "abs_amount": 999_999.0, "hour": 2},
            # 2h sáng và >= 1,000,000 -> bật cờ ban đêm
            {"transaction_id": 2, "category_id": 7, "abs_amount": 1_000_000.0, "hour": 2},
            # 5h sáng (ngoài 0..4) và >= 1,000,000 -> không bật cờ ban đêm
            {"transaction_id": 3, "category_id": 8, "abs_amount": 1_200_000.0, "hour": 5},
            # hour NaN -> an toàn, không lỗi và không bật cờ ban đêm
            {"transaction_id": 4, "category_id": 9, "abs_amount": 1_500_000.0, "hour": np.nan},
        ]
    )
    scored = ZScoreDetector.compute_category_zscores(df)

    assert (scored["z_score"] == 0.0).all()
    assert bool(scored[scored["transaction_id"] == 1].iloc[0]["is_zscore_anomaly"]) is False
    assert bool(scored[scored["transaction_id"] == 2].iloc[0]["is_zscore_anomaly"]) is True
    assert bool(scored[scored["transaction_id"] == 3].iloc[0]["is_zscore_anomaly"]) is False
    assert bool(scored[scored["transaction_id"] == 4].iloc[0]["is_zscore_anomaly"]) is False


def test_compatible_with_anomaly_detection_service_and_finite_scores():
    from contextlib import contextmanager
    from unittest.mock import patch

    from ai_service.anomaly_detection import isolation_forest as iso_mod
    from ai_service.anomaly_detection.isolation_forest import AnomalyDetectionService

    rows = [
        {
            "transaction_id": i,
            "category_id": 1,
            "category_name": "Ăn uống & Cà phê",
            "abs_amount": 50_000.0 + i * 1_000.0,
            "signed_amount": -(50_000.0 + i * 1_000.0),
            "clean_description": f"Com trua #{i}",
            "raw_description": f"Com trua #{i}",
            "full_date": date(2026, 11, i),
            "hour": 12,
            "is_weekend": False,
            "account_name": "VCB",
        }
        for i in range(1, 7)
    ]
    rows.append(
        {
            "transaction_id": 99,
            "category_id": 1,
            "category_name": "Ăn uống & Cà phê",
            "abs_amount": 3_000_000.0,
            "signed_amount": -3_000_000.0,
            "clean_description": "Chi tieu dot bien",
            "raw_description": "Chi tieu dot bien",
            "full_date": date(2026, 11, 10),
            "hour": 14,
            "is_weekend": False,
            "account_name": "VCB",
        }
    )

    class _MockResult:
        def mappings(self):
            return self

        def all(self):
            return rows

    class _MockDB:
        def execute(self, statement, params=None):
            return _MockResult()

    @contextmanager
    def _fake_db():
        yield _MockDB()

    with patch.object(iso_mod, "get_db_session", _fake_db):
        res = AnomalyDetectionService().detect_and_update_db(user_id=7, persist=False)

    assert res["user_id"] == 7
    assert res["total_evaluated"] == 7
    assert res["anomalies_detected"] == 1
    anom = res["anomalies"][0]
    assert anom["transaction_id"] == 99
    assert np.isfinite(anom["z_score"]) and anom["z_score"] > 2.5
    assert np.isfinite(anom["anomaly_score"]) and 0.0 <= anom["anomaly_score"] <= 1.0


def test_same_timestamp_transactions_do_not_depend_on_row_order():
    # 3 giao dịch lịch sử ngày 1..3, sau đó 2 giao dịch CÙNG ngày 4, cùng giờ 12h (1 bình thường, 1 đột biến 50tr).
    # Đảo thứ tự 2 dòng cùng timestamp KHÔNG được làm thay đổi thống kê tham chiếu hay kết quả của nhau.
    base_history = [
        {"transaction_id": 1, "category_id": 1, "abs_amount": 48_000.0, "hour": 12, "full_date": date(2026, 11, 1)},
        {"transaction_id": 2, "category_id": 1, "abs_amount": 50_000.0, "hour": 12, "full_date": date(2026, 11, 2)},
        {"transaction_id": 3, "category_id": 1, "abs_amount": 52_000.0, "hour": 12, "full_date": date(2026, 11, 3)},
    ]
    tx_normal_same_ts = {"transaction_id": 4, "category_id": 1, "abs_amount": 51_000.0, "hour": 12, "full_date": date(2026, 11, 4)}
    tx_spike_same_ts = {"transaction_id": 5, "category_id": 1, "abs_amount": 50_000_000.0, "hour": 12, "full_date": date(2026, 11, 4)}

    res_ab = ZScoreDetector.compute_category_zscores(pd.DataFrame(base_history + [tx_normal_same_ts, tx_spike_same_ts]))
    res_ba = ZScoreDetector.compute_category_zscores(pd.DataFrame(base_history + [tx_spike_same_ts, tx_normal_same_ts]))

    for tx_id in (4, 5):
        r1 = res_ab[res_ab["transaction_id"] == tx_id].iloc[0]
        r2 = res_ba[res_ba["transaction_id"] == tx_id].iloc[0]
        assert r1["cat_count"] == 3 and r2["cat_count"] == 3
        assert np.isclose(r1["cat_mean"], 50_000.0) and np.isclose(r2["cat_mean"], 50_000.0)
        assert np.isclose(r1["z_score"], r2["z_score"])
        assert bool(r1["is_zscore_anomaly"]) == bool(r2["is_zscore_anomaly"])


def test_missing_or_invalid_timestamp_and_missing_category_handled_safely():
    df = pd.DataFrame(
        [
            {"transaction_id": 1, "category_id": 1, "abs_amount": 48_000.0, "hour": 12, "full_date": date(2026, 11, 1)},
            {"transaction_id": 2, "category_id": 1, "abs_amount": 50_000.0, "hour": 12, "full_date": date(2026, 11, 2)},
            {"transaction_id": 3, "category_id": 1, "abs_amount": 52_000.0, "hour": 12, "full_date": date(2026, 11, 3)},
            # Timestamp không hợp lệ -> không được đẩy về tương lai dùng lịch sử ngày 1..3, không gây nhiễu ngày 4
            {"transaction_id": 4, "category_id": 1, "abs_amount": 90_000_000.0, "hour": 12, "full_date": "not-a-date"},
            # Ngày 4 hợp lệ -> chỉ tham chiếu ngày 1..3 (mean = 50k), không bị nhiễm bởi tx #4 (90tr)
            {"transaction_id": 5, "category_id": 1, "abs_amount": 200_000.0, "hour": 12, "full_date": date(2026, 11, 4)},
            # Thiếu category_id -> an toàn, z_score = 0.0
            {"transaction_id": 6, "category_id": None, "abs_amount": 500_000.0, "hour": 12, "full_date": date(2026, 11, 4)},
        ]
    )
    scored = ZScoreDetector.compute_category_zscores(df)

    tx4 = scored[scored["transaction_id"] == 4].iloc[0]
    tx5 = scored[scored["transaction_id"] == 5].iloc[0]
    tx6 = scored[scored["transaction_id"] == 6].iloc[0]

    assert tx4["cat_count"] == 0 and tx4["z_score"] == 0.0 and bool(tx4["is_zscore_anomaly"]) is False
    assert tx5["cat_count"] == 3 and np.isclose(tx5["cat_mean"], 50_000.0) and bool(tx5["is_zscore_anomaly"]) is True
    assert tx6["cat_count"] == 0 and tx6["z_score"] == 0.0 and bool(tx6["is_zscore_anomaly"]) is False


def test_large_category_performance_and_exactness():
    # Kiểm chứng O(N log N) chạy nhanh trên 1,500 giao dịch và khớp tuyệt đối với công thức numpy
    rng = np.random.default_rng(42)
    amounts = rng.normal(loc=100_000.0, scale=10_000.0, size=1500).clip(min=10_000.0)
    amounts[-1] = 500_000.0

    # 1. Chế độ LOO (không có cột thời gian)
    df_loo = pd.DataFrame(
        {"transaction_id": np.arange(1, 1501), "category_id": 1, "abs_amount": amounts, "hour": 12}
    )
    res_loo = ZScoreDetector.compute_category_zscores(df_loo)
    ref_last = amounts[:-1]
    expected_z = (amounts[-1] - float(np.mean(ref_last))) / float(np.std(ref_last, ddof=1))
    assert np.isclose(res_loo.iloc[-1]["cat_mean"], float(np.mean(ref_last)), rtol=1e-9)
    assert np.isclose(res_loo.iloc[-1]["cat_std"], float(np.std(ref_last, ddof=1)), rtol=1e-9)
    assert np.isclose(res_loo.iloc[-1]["cat_median"], float(np.median(ref_last)), rtol=1e-9)
    assert np.isclose(res_loo.iloc[-1]["z_score"], expected_z, rtol=1e-9)

    # 2. Chế độ theo thời gian (1,500 mốc thời gian tăng dần)
    ts = pd.date_range("2026-01-01", periods=1500, freq="h")
    df_ts = pd.DataFrame(
        {"transaction_id": np.arange(1, 1501), "category_id": 1, "abs_amount": amounts, "hour": 12, "transaction_time": ts}
    )
    res_ts = ZScoreDetector.compute_category_zscores(df_ts)
    assert np.isclose(res_ts.iloc[-1]["cat_mean"], float(np.mean(ref_last)), rtol=1e-9)
    assert np.isclose(res_ts.iloc[-1]["cat_std"], float(np.std(ref_last, ddof=1)), rtol=1e-9)
    assert np.isclose(res_ts.iloc[-1]["cat_median"], float(np.median(ref_last)), rtol=1e-9)
    assert np.isclose(res_ts.iloc[-1]["z_score"], expected_z, rtol=1e-9)


def test_inferred_midnight_clock_does_not_trigger_late_night_while_real_midnight_still_does():
    """
    Phân biệt giao dịch thiếu giờ bị gán mặc định 00:00 (transaction_clock_inferred=True)
    với giao dịch thực sự phát sinh lúc 00:00 (transaction_clock_inferred=False).
    """
    from ai_service.anomaly_detection.isolation_forest import AnomalyDetectionService

    df = pd.DataFrame(
        [
            {"transaction_id": 1, "category_id": 2, "abs_amount": 1_200_000.0, "hour": 10, "transaction_clock_inferred": False},
            {"transaction_id": 2, "category_id": 2, "abs_amount": 1_250_000.0, "hour": 14, "transaction_clock_inferred": False},
            {"transaction_id": 3, "category_id": 2, "abs_amount": 1_150_000.0, "hour": 16, "transaction_clock_inferred": False},
            # Giao dịch thiếu giờ trên biên lai OCR (mặc định 00:00) -> không được gắn cờ giờ khuya
            {"transaction_id": 4, "category_id": 2, "abs_amount": 1_200_000.0, "hour": 0, "transaction_clock_inferred": True},
            # Giao dịch thực sự phát sinh lúc 00:00 -> vẫn áp dụng quy tắc giờ khuya
            {"transaction_id": 5, "category_id": 2, "abs_amount": 1_200_000.0, "hour": 0, "transaction_clock_inferred": False},
        ]
    )

    z_res = ZScoreDetector.compute_category_zscores(df)
    assert bool(z_res.loc[z_res["transaction_id"] == 4, "is_zscore_anomaly"].iloc[0]) is False
    assert bool(z_res.loc[z_res["transaction_id"] == 5, "is_zscore_anomaly"].iloc[0]) is True

    ens_res = AnomalyDetectionService().score_dataframe(df, mode="batch")
    assert float(ens_res.loc[ens_res["transaction_id"] == 4, "is_late_night"].iloc[0]) == 0.0
    assert bool(ens_res.loc[ens_res["transaction_id"] == 4, "is_anomaly"].iloc[0]) is False
    assert float(ens_res.loc[ens_res["transaction_id"] == 5, "is_late_night"].iloc[0]) == 1.0
    assert bool(ens_res.loc[ens_res["transaction_id"] == 5, "is_anomaly"].iloc[0]) is True


def test_inferred_clock_still_detects_statistical_zscore_spike():
    """Giao dịch thiếu giờ (transaction_clock_inferred=True) nhưng chi tiêu đột biến > 2.5σ vẫn phải bị bắt bởi Z-score."""
    df = pd.DataFrame(
        [
            {"transaction_id": 1, "category_id": 1, "abs_amount": 50_000.0, "hour": 12, "is_clock_inferred": False},
            {"transaction_id": 2, "category_id": 1, "abs_amount": 52_000.0, "hour": 12, "is_clock_inferred": False},
            {"transaction_id": 3, "category_id": 1, "abs_amount": 48_000.0, "hour": 12, "is_clock_inferred": False},
            {"transaction_id": 4, "category_id": 1, "abs_amount": 51_000.0, "hour": 12, "is_clock_inferred": False},
            {"transaction_id": 5, "category_id": 1, "abs_amount": 5_000_000.0, "hour": 0, "is_clock_inferred": True},
        ]
    )
    res = ZScoreDetector.compute_category_zscores(df)
    row5 = res.loc[res["transaction_id"] == 5].iloc[0]
    assert float(row5["z_score"]) > ZScoreDetector.Z_THRESHOLD
    assert bool(row5["is_zscore_anomaly"]) is True


def test_clock_inferred_flag_handles_none_nan_na_and_strings_safely():
    """Kiểm tra xử lý an toàn True, False, None, NaN, pd.NA và chuỗi ký tự cho cờ suy diễn giờ."""
    df = pd.DataFrame(
        [
            {"transaction_id": 1, "category_id": 2, "abs_amount": 1_200_000.0, "hour": 0, "transaction_clock_inferred": True},
            {"transaction_id": 2, "category_id": 2, "abs_amount": 1_200_000.0, "hour": 0, "transaction_clock_inferred": "true"},
            {"transaction_id": 3, "category_id": 2, "abs_amount": 1_200_000.0, "hour": 0, "transaction_clock_inferred": "1"},
            {"transaction_id": 4, "category_id": 2, "abs_amount": 1_200_000.0, "hour": 0, "transaction_clock_inferred": False},
            {"transaction_id": 5, "category_id": 2, "abs_amount": 1_200_000.0, "hour": 0, "transaction_clock_inferred": "false"},
            {"transaction_id": 6, "category_id": 2, "abs_amount": 1_200_000.0, "hour": 0, "transaction_clock_inferred": "0"},
            {"transaction_id": 7, "category_id": 2, "abs_amount": 1_200_000.0, "hour": 0, "transaction_clock_inferred": None},
            {"transaction_id": 8, "category_id": 2, "abs_amount": 1_200_000.0, "hour": 0, "transaction_clock_inferred": np.nan},
            {"transaction_id": 9, "category_id": 2, "abs_amount": 1_200_000.0, "hour": 0, "transaction_clock_inferred": pd.NA},
            {"transaction_id": 10, "category_id": 2, "abs_amount": 1_200_000.0, "hour": 0, "transaction_clock_inferred": "unknown"},
        ]
    )
    res = ZScoreDetector.compute_category_zscores(df)
    flagged = dict(zip(res["transaction_id"], res["is_zscore_anomaly"]))
    # True / "true" / "1" -> suy diễn giờ -> không gắn cờ giờ khuya
    assert flagged[1] is False
    assert flagged[2] is False
    assert flagged[3] is False
    # False / "false" / "0" / None / NaN / pd.NA / "unknown" -> giữ quy tắc giờ khuya hợp lệ
    for tx_id in (4, 5, 6, 7, 8, 9, 10):
        assert flagged[tx_id] is True
