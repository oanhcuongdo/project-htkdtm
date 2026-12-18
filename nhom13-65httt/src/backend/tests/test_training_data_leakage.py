import os
import sys

BACKEND_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_ROOT not in sys.path:
    sys.path.insert(0, BACKEND_ROOT)

from ai_service.category_classifier.rule_based_matcher import CATEGORY_NAMES
from ai_service.category_classifier.train_classifier import (
    CURATED_VN_DATASET,
    _evaluate_grouped_cv,
    build_grouped_calibration_folds,
    build_template_group_key,
    deduplicate_and_group_dataset,
    fit_pipeline_grouped,
    split_train_test_grouped,
    train_and_evaluate_classifier,
)


def test_template_group_key_groups_bank_ref_and_month_variants():
    k1 = build_template_group_key("Thanh toan tien nha thang 10 - FT24001122")
    k2 = build_template_group_key("thanh toan tien nha thang 11 FT99887766")
    assert k1 == k2
    assert "tien nha" in k1


def test_deduplicate_and_group_detects_duplicates_and_label_conflicts():
    samples = [
        ("Tiền nhà tháng 10", 2),
        ("Tiền nhà tháng 10", 2),       # trùng trước và sau tiền xử lý
        ("tien nha thang 10", 2),       # trùng sau tiền xử lý
        ("Tien nha thang 11", 2),       # biến thể cùng template (khác tháng)
        ("Chuyển tiền khác!", 1),
        ("chuyen tien khac", 15),       # mâu thuẫn nhãn sau tiền xử lý
    ]
    texts, labels, groups, audit = deduplicate_and_group_dataset(samples)

    assert audit["raw_duplicate_count"] == 1
    assert audit["preprocessed_duplicate_count"] == 2
    assert audit["label_conflict_count"] == 1
    assert len(texts) == 2
    assert labels == [2, 2]
    assert groups[0] == groups[1]
    assert "chuyen tien khac" not in texts


def test_grouped_split_has_zero_text_and_group_overlap_and_is_reproducible():
    texts, labels, groups, _ = deduplicate_and_group_dataset(CURATED_VN_DATASET)
    split_1 = split_train_test_grouped(texts, labels, groups, test_size=0.20, random_state=42)
    split_2 = split_train_test_grouped(texts, labels, groups, test_size=0.20, random_state=42)

    X_train, X_test, y_train, y_test, g_train, g_test = split_1
    assert split_1 == split_2
    assert set(X_train).isdisjoint(set(X_test))
    assert set(g_train).isdisjoint(set(g_test))
    assert set(y_train) == set(CATEGORY_NAMES.keys())
    assert set(y_test) == set(CATEGORY_NAMES.keys())


def test_tfidf_vocabulary_learns_only_from_training_fold():
    train_texts = [
        "mua ca phe sang f0tokenalpha",
        "an trua com van phong f1tokenbeta",
        "tra sua chieu f2tokengamma",
        "dong tien dien thang 10 f0tokendelta",
        "hoa don nuoc sinh hoat f1tokenepsilon",
        "cuoc internet thang 11 f2tokenzeta",
        "nap tien chung khoan f0tokeneta",
        "dau tu co phieu vnm f1tokentheta",
        "mua chung chi quy f2tokeniota",
    ]
    train_labels = [1, 1, 1, 2, 2, 2, 11, 11, 11]
    train_groups = ["g1", "g2", "g3", "g4", "g5", "g6", "g7", "g8", "g9"]

    cal_folds, overlaps = build_grouped_calibration_folds(
        train_texts, train_labels, train_groups, cv_splits=3, random_state=42
    )
    assert overlaps == [0, 0, 0]

    pipe = fit_pipeline_grouped(train_texts, train_labels, train_groups, cv_splits=3, random_state=42)
    assert len(pipe.calibrated_classifiers_) == len(cal_folds)

    for (tr_idx, va_idx), cal_clf in zip(cal_folds, pipe.calibrated_classifiers_):
        word_vec = dict(cal_clf.estimator.named_steps["features"].transformer_list)["word_tfidf"]
        vocab = word_vec.vocabulary_
        tr_tokens = {tok for i in tr_idx for tok in train_texts[i].split()}
        va_only_tokens = {tok for i in va_idx for tok in train_texts[i].split()} - tr_tokens
        assert va_only_tokens
        for va_tok in va_only_tokens:
            assert va_tok not in vocab
        assert "unseentesttokenxyz" not in vocab

    test_only = ["unseentesttokenxyz giao dich moi"]
    probs = pipe.predict_proba(test_only)
    assert probs.shape == (1, 3)
    for cal_clf in pipe.calibrated_classifiers_:
        word_vec = dict(cal_clf.estimator.named_steps["features"].transformer_list)["word_tfidf"]
        assert "unseentesttokenxyz" not in word_vec.vocabulary_


def test_all_cv_and_calibration_folds_have_zero_group_overlap():
    raw_samples = []
    for m in range(1, 3):
        raw_samples.extend([
            (f"an sang pho bo quan quen dot {m}", 1),
            (f"mua ca phe muoi buoi sang dot {m}", 1),
            (f"dat com trua van phong ngay {m}", 1),
            (f"tra tien nha thang {m} FT00{m}", 2),
            (f"phi quan ly chung cu ky {m}", 2),
            (f"hoa don nuoc sinh hoat thang {m}", 2),
            (f"hoa don dien evn ky {m}", 3),
            (f"cuoc internet viettel thang {m}", 3),
            (f"nap cuoc truyen hinh cap ky {m}", 3),
            (f"chuyen tien noi bo tk tiet kiem lan {m}", 15),
            (f"nap vi momo tu ngan hang lan {m}", 15),
            (f"rut tien ve tai khoan chinh dot {m}", 15),
        ])

    texts, labels, groups, ds_audit = deduplicate_and_group_dataset(raw_samples)
    assert ds_audit["grouped_variant_groups"] == 12
    cal_folds, cal_overlaps = build_grouped_calibration_folds(texts, labels, groups, cv_splits=3, random_state=42)
    assert len(cal_folds) == 3
    assert all(ov == 0 for ov in cal_overlaps)

    scores, cv_overlaps, max_inner_cal_overlap = _evaluate_grouped_cv(
        texts, labels, groups, n_splits=3, random_state=42
    )
    assert len(scores) == 3
    assert all(ov == 0 for ov in cv_overlaps)
    assert max_inner_cal_overlap == 0


def test_train_and_evaluate_classifier_reports_zero_leakage_without_saving_artifacts():
    report = train_and_evaluate_classifier(save_model=False, include_db=False)
    audit = report["leakage_audit"]

    assert report["total_samples"] == audit["dataset"]["unique_samples"]
    assert audit["dataset"]["unique_samples"] == (
        len(CURATED_VN_DATASET) - audit["dataset"]["preprocessed_duplicate_count"]
    )
    assert report["num_classes"] == len(CATEGORY_NAMES)
    assert audit["tfidf_fit_scope"] == "per_calibration_fold_train_only"
    assert audit["group_overlap_count"] == 0
    assert audit["text_overlap_count"] == 0
    assert audit["curated_group_overlap_count"] == 0
    assert audit["curated_text_overlap_count"] == 0
    assert audit["max_cv_group_overlap"] == 0
    assert audit["max_calibration_group_overlap"] == 0
    assert audit["db_samples_added"] == 0
    assert audit["curated_eval_same_as_main_test"] is True
    assert audit["curated_eval_is_independent_from_main_test"] is False
    assert audit["dataset"]["label_conflict_count"] == 0
