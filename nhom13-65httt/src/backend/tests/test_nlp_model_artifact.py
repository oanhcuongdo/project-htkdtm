"""
Unit tests cho AI-NLP-05: Kiểm tra tập đánh giá giả lập độc lập, nạp artifact thật,
dự đoán 15 danh mục (bao gồm ID 9 và ID 11) và ràng buộc direction.
"""

from collections import Counter

from ai_service.category_classifier.eval_benchmark import INDEPENDENT_VN_BENCHMARK
from ai_service.category_classifier.nlp_classifier import (
    EXPENSE_CATEGORIES,
    INCOME_CATEGORIES,
    TRANSFER_CATEGORY,
    VietnameseTransactionClassifier,
)
from ai_service.category_classifier.rule_based_matcher import CATEGORY_NAMES
from ai_service.category_classifier.train_classifier import (
    CURATED_VN_DATASET,
    build_template_group_key,
    deduplicate_and_group_dataset,
)
from ai_service.category_classifier.vietnamese_text import preprocess_banking_text


def test_independent_benchmark_has_zero_overlap_with_training_dataset():
    assert len(INDEPENDENT_VN_BENCHMARK) == 75
    cat_counts = Counter(cat_id for _, cat_id, _ in INDEPENDENT_VN_BENCHMARK)
    assert set(cat_counts.keys()) == set(CATEGORY_NAMES.keys())
    assert all(cnt == 5 for cnt in cat_counts.values())

    train_texts, _, train_groups, _ = deduplicate_and_group_dataset(CURATED_VN_DATASET)
    bench_texts = [preprocess_banking_text(text) for text, _, _ in INDEPENDENT_VN_BENCHMARK]
    bench_groups = [build_template_group_key(text) for text, _, _ in INDEPENDENT_VN_BENCHMARK]

    assert all(bench_texts)
    assert len(set(bench_texts)) == 75
    assert set(bench_texts).isdisjoint(set(train_texts))
    assert set(bench_groups).isdisjoint(set(train_groups))


def test_saved_model_artifact_loads_and_supports_all_15_classes():
    clf = VietnameseTransactionClassifier()
    assert clf.pipeline is not None
    assert set(int(c) for c in clf.pipeline.classes_) == set(CATEGORY_NAMES.keys())
    assert 9 in set(int(c) for c in clf.pipeline.classes_)
    assert 11 in set(int(c) for c in clf.pipeline.classes_)

    report = clf.load_evaluation_report()
    assert report is not None
    assert report["num_classes"] == 15
    assert report["total_samples"] == 288
    assert report["metrics"]["f1_weighted"] >= 0.85
    assert report["leakage_audit"]["group_overlap_count"] == 0
    assert report["leakage_audit"]["text_overlap_count"] == 0
    assert report["independent_benchmark"]["overlap_with_training_texts"] == 0
    assert report["independent_benchmark"]["overlap_with_training_groups"] == 0
    assert "training_metadata" in report


def test_saved_model_predicts_15_classes_including_9_and_11():
    clf = VietnameseTransactionClassifier()
    assert clf.pipeline is not None

    samples = [
        ("dat ve may bay khu hoi ha noi phu quoc bamboo", "EXPENSE", 9),
        ("tt phong khach san 4 sao gan bien da nang", "EXPENSE", 9),
        ("nop tien vao tai khoan chung khoan ssi mua co phieu", "EXPENSE", 11),
        ("dau tu tich san mua trai phieu doanh nghiep tcbs", "EXPENSE", 11),
    ]
    for desc, direction, expected_id in samples:
        res_ml = clf.predict(desc, direction=direction, use_rules_first=False)
        res_hybrid = clf.predict(desc, direction=direction, use_rules_first=True)
        for res in (res_ml, res_hybrid):
            assert res["category_id"] == expected_id
            assert 0.0 <= res["confidence"] <= 1.0
            assert len(res.get("top_predictions", [])) >= 1


def test_saved_model_enforces_direction_constraints():
    clf = VietnameseTransactionClassifier()
    assert clf.pipeline is not None

    res_tour_income = clf.predict("dat phong khach san phu quoc", direction="INCOME")
    assert res_tour_income["category_id"] in INCOME_CATEGORIES

    res_stock_income = clf.predict("nap tien chung khoan vps mua co phieu", direction="INCOME")
    assert res_stock_income["category_id"] in INCOME_CATEGORIES

    res_salary_expense = clf.predict("cong ty chi tra luong thang 11", direction="EXPENSE")
    assert res_salary_expense["category_id"] in EXPENSE_CATEGORIES

    res_transfer = clf.predict("chuyen tien noi bo sang vi momo", direction="TRANSFER")
    assert res_transfer["category_id"] == TRANSFER_CATEGORY
