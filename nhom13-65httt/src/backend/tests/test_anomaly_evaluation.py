"""
Unit tests cho AI-ANOM-03: Tập đánh giá giả lập có nhãn và so sánh Z-score, Isolation Forest, Ensemble.
"""

from ai_service.anomaly_detection.eval_benchmark import (
    build_synthetic_anomaly_benchmark,
    evaluate_anomaly_detectors,
)


def test_synthetic_anomaly_benchmark_is_reproducible_and_covers_all_scenarios():
    df1 = build_synthetic_anomaly_benchmark(seed=42)
    df2 = build_synthetic_anomaly_benchmark(seed=42)

    assert df1.equals(df2)
    assert len(df1) == 104
    assert int(df1["is_true_anomaly"].sum()) == 10
    assert int((~df1["is_true_anomaly"]).sum()) == 94

    scenarios = set(df1["scenario"].unique())
    expected = {
        "normal_food",
        "normal_transport",
        "normal_shopping",
        "fixed_recurring_rent",
        "low_sample_category_normal",
        "small_late_night_normal",
        "spike_daytime_food",
        "spike_daytime_shopping",
        "spike_daytime_transport",
        "late_night_high_value",
        "late_night_low_sample_cat",
        "spike_fixed_category",
    }
    assert expected.issubset(scenarios)


def test_evaluate_anomaly_detectors_returns_complete_comparison_metrics():
    rep1 = evaluate_anomaly_detectors(seed=42)
    rep2 = evaluate_anomaly_detectors(seed=42)
    assert rep1 == rep2

    methods = rep1["methods"]
    for name in (
        "zscore_only",
        "isolation_forest_only_batch",
        "isolation_forest_only_historical",
        "ensemble_batch",
        "ensemble_historical",
    ):
        m = methods[name]
        assert 0.0 <= m["precision"] <= 1.0
        assert 0.0 <= m["recall"] <= 1.0
        assert 0.0 <= m["f1_score"] <= 1.0
        assert m["tn"] + m["fp"] + m["fn"] + m["tp"] == 104
        assert len(m["confusion_matrix"]) == 2
        assert len(m["fp_scenarios"]) == m["fp"]
        assert len(m["fn_scenarios"]) == m["fn"]

    # Ensemble phải phát hiện tốt hơn hoặc bằng Z-score đơn lẻ trên tập kịch bản tổng hợp
    assert methods["ensemble_batch"]["f1_score"] >= methods["zscore_only"]["f1_score"]
    assert methods["ensemble_batch"]["recall"] >= 0.8
    assert methods["ensemble_historical"]["recall"] >= 0.8
