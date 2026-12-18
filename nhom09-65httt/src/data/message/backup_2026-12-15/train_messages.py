"""
Mức 3 - Huấn luyện mô hình phân loại TIN NHẮN: rác/lừa đảo (1) vs hợp lệ (0).

Dữ liệu: CHỈ file tin nhắn của nhóm data/message/vietnamese_scam_messages_candidates.csv (verified, 260 tin)
  - 80% huấn luyện + chọn mô hình bằng 5-fold CV, 20% giữ riêng để đánh giá
  - Kiểm tra ngoài: test.csv của bộ vietnamese_sms_dataset (CC BY 4.0), bỏ các tin đã có trong file nhóm
    -> chỉ dùng để đo, không dùng để học

So sánh:
  (0) Bộ chấm dấu hiệu (nlp/message_signals.py) - mức 1
  (1) TF-IDF từ (1-2 gram) + Logistic Regression
  (2) TF-IDF từ + ký tự (2-5 gram) + Logistic Regression  (chịu được tin không dấu, viết lệch kiểu "Vietc0mbank")

Chạy (đứng ở src/): python nlp/train_messages.py
Kết quả: models/message_scam_clf.pkl, reports/message/*.csv|json
"""
import json
import os
import sys

import joblib
import numpy as np
import pandas as pd
from scipy.sparse import hstack
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, confusion_matrix, f1_score,
                             precision_score, recall_score)
from sklearn.model_selection import StratifiedKFold, train_test_split

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from message_signals import score_message  # noqa: E402
from message_model import THRESHOLD, TextClf, norm  # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(BASE, "data", "message", "public_vietnamese_sms_dataset")
OWN = os.path.join(BASE, "data", "message", "vietnamese_scam_messages_candidates.csv")
REP = os.path.join(BASE, "reports", "message")
MODEL_PATH = os.path.join(BASE, "models", "message_scam_clf.pkl")
SEED = 42


def metrics(y, score, pred):
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {"Precision": round(precision_score(y, pred, zero_division=0), 4),
            "Recall": round(recall_score(y, pred), 4),
            "F1": round(f1_score(y, pred), 4),
            "FPR (báo nhầm tin hợp lệ)": round(fp / max(fp + tn, 1), 4),
            "PR_AUC": round(average_precision_score(y, score), 4) if score is not None else None,
            "TP": int(tp), "FP": int(fp), "TN": int(tn), "FN": int(fn)}


def signal_score(texts):
    order = {"Thấp": 0.0, "Trung bình": 0.5, "Cao": 1.0}
    s = np.array([order[score_message(t)["muc_do"]] for t in texts])
    return s, (s >= 0.5).astype(int)


def load():
    """Chỉ học từ file tin nhắn của nhóm (verified). Tách 20% làm tập kiểm tra giữ riêng.
    Kiểm tra ngoài: test.csv của bộ công khai, bỏ các tin đã có trong file của nhóm."""
    own = pd.read_csv(OWN, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    own = own[own.verification_status == "verified"].copy()
    own = own.rename(columns={"text": "message"})
    own["label"] = own.is_scam.astype(int)
    own["k"] = own.message.map(norm)
    n0 = len(own)
    own = own.drop_duplicates("k")
    tr, te = train_test_split(own, test_size=0.2, stratify=own.label, random_state=SEED)
    ext = pd.read_csv(os.path.join(PUB, "test.csv")).dropna(subset=["message"])
    ext["k"] = ext.message.map(norm)
    ext = ext.drop_duplicates("k")
    ext = ext[~ext.k.isin(set(own.k))]
    print(f"File của nhóm: {n0} tin -> {len(own)} sau khi bỏ trùng -> train {len(tr)} / test {len(te)}; "
          f"kiểm tra ngoài {len(ext)} tin")
    return tr, te, ext, {"file_nhom": n0, "train": len(tr), "test_giu_rieng": len(te), "kiem_tra_ngoai": len(ext)}


def main():
    os.makedirs(REP, exist_ok=True)
    tr, te, ext, sizes = load()
    Xtr, ytr = tr.message.tolist(), tr.label.values
    Xte, yte = te.message.tolist(), te.label.values

    candidates = {"TF-IDF từ + LR": dict(use_char=False), "TF-IDF từ + ký tự + LR": dict(use_char=True)}

    # --- chọn mô hình bằng 5-fold CV trên train
    cv = StratifiedKFold(5, shuffle=True, random_state=SEED)
    cv_rows = []
    for name, kw in candidates.items():
        f1s = []
        for a, b in cv.split(Xtr, ytr):
            m = TextClf(**kw).fit([Xtr[i] for i in a], ytr[a])
            f1s.append(f1_score(ytr[b], m.predict([Xtr[i] for i in b])))
        cv_rows.append({"Mô hình": name, "F1 CV TB": round(np.mean(f1s), 4), "± độ lệch": round(np.std(f1s), 4)})
    cv_df = pd.DataFrame(cv_rows)
    print(cv_df.to_string(index=False))
    best_name = cv_df.sort_values("F1 CV TB", ascending=False).iloc[0]["Mô hình"]

    # --- đánh giá cuối trên test
    rows, fitted = [], {}
    s, p = signal_score(Xte)
    rows.append({"Mô hình": "Bộ chấm dấu hiệu (mức 1)", **metrics(yte, s, p)})
    for name, kw in candidates.items():
        m = TextClf(**kw).fit(Xtr, ytr)
        sc = m.predict_proba(Xte)[:, 1]
        rows.append({"Mô hình": name, **metrics(yte, sc, (sc >= THRESHOLD).astype(int))})
        fitted[name] = m
    res = pd.DataFrame(rows)
    print("\n=== Đánh giá trên 20% giữ riêng của file nhóm ===\n" + res.to_string(index=False))
    res.to_csv(os.path.join(REP, "ket_qua_test.csv"), index=False, encoding="utf-8-sig")
    cv_df.to_csv(os.path.join(REP, "ket_qua_cv.csv"), index=False, encoding="utf-8-sig")

    best = fitted[best_name]
    # kiểm tra ngoài: tin mô hình chưa từng thấy, cùng nguồn công khai
    ext_rows = []
    s_, p_ = signal_score(ext.message.tolist())
    ext_rows.append({"Mô hình": "Bộ chấm dấu hiệu (mức 1)", **metrics(ext.label.values, s_, p_)})
    for name, m in fitted.items():
        sc_ = m.predict_proba(ext.message.tolist())[:, 1]
        ext_rows.append({"Mô hình": name, **metrics(ext.label.values, sc_, (sc_ >= THRESHOLD).astype(int))})
    ext_res = pd.DataFrame(ext_rows)
    print("\n=== Kiểm tra ngoài (test.csv công khai, bỏ tin trùng) ===\n" + ext_res.to_string(index=False))
    ext_res.to_csv(os.path.join(REP, "ket_qua_kiem_tra_ngoai.csv"), index=False, encoding="utf-8-sig")

    # lỗi trên test để phân tích
    sc = best.predict_proba(Xte)[:, 1]
    err = te.assign(diem=sc.round(4), du_doan=(sc >= THRESHOLD).astype(int))
    err[err.du_doan != err.label][["message", "label", "du_doan", "diem"]].to_csv(
        os.path.join(REP, "loi_du_doan_test.csv"), index=False, encoding="utf-8-sig")

    # mô hình bàn giao: huấn luyện lại trên toàn bộ file của nhóm
    all_txt = Xtr + Xte
    all_y = np.concatenate([ytr, yte])
    final = TextClf(**candidates[best_name]).fit(all_txt, all_y)
    joblib.dump({"model": final, "threshold": THRESHOLD, "ten": best_name, "version": "1.0",
                 "nhan": {0: "hợp lệ", 1: "rác/lừa đảo"},
                 "nguon_du_lieu": "file tin nhắn của nhóm (vietnamese_scam_messages_candidates.csv, verified)"}, MODEL_PATH)
    summary = {"mo_hinh_chon": best_name, "kich_thuoc": sizes, "nguong": THRESHOLD,
               "test": res.set_index("Mô hình").to_dict(orient="index"),
               "kiem_tra_ngoai": ext_res.set_index("Mô hình").to_dict(orient="index")}
    json.dump(summary, open(os.path.join(REP, "tom_tat.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("Đã lưu", MODEL_PATH)


if __name__ == "__main__":
    main()
