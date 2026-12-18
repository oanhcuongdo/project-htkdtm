"""
Mức 3 - Huấn luyện mô hình "phát hiện tin RÁC HOẶC NGHI NGỜ LỪA ĐẢO" (1) vs tin hợp lệ (0).

Vì sao không gọi là "phát hiện lừa đảo": nhãn 1 của bộ công khai gộp quảng cáo rác với lừa đảo,
và nhóm chưa đọc lại để tách. Xem data/message/REVIEW_2026-12-14.md, mục E.

Dữ liệu (file của nhóm data/message/vietnamese_scam_messages_candidates.csv):
  - HỌC: 250 dòng source_type=public_dataset (nhãn của tác giả bộ vietnamese_sms_dataset, CC BY 4.0)
    + các dòng source_type=synthetic_train (tin AI sinh, chủ yếu tin nhắn cá nhân; TẠM THỜI vì bộ công khai
      gần như không có tin cá nhân, khiến mô hình báo nhầm mọi tin cá nhân)
  - KIỂM TRA ĐỘC LẬP: 10 tin lừa đảo trích từ báo (source_type=news). Không bao giờ dùng để học.
    Chỉ có tin lừa đảo, nên chỉ đo được tỉ lệ bắt được (recall).
  - KIỂM TRA CÙNG NGUỒN: test.csv của bộ công khai, bỏ mọi tin trùng/gần giống với dữ liệu học.
    Cùng nguồn với dữ liệu học nên KHÔNG phải tập độc lập.

  - Tin nhóm tự thu thập (self_collected) và tin do AI sinh (synthetic): KHÔNG dùng để học, mỗi loại đo riêng.
    Tin AI sinh không phải tin thật, chỉ để thử các tình huống khó (vay mượn, chuyển tiền hộ...).

Chống rò rỉ: tin trùng và gần giống (giống ≥ 80% theo cụm 5 ký tự, sau khi bỏ dấu và che số) được gom
thành một nhóm; cả nhóm nằm cùng một phía khi chia train/test và khi chia fold CV.

So sánh: bộ chấm dấu hiệu, 2 mô hình TF-IDF + LR, và mức nguy cơ kết hợp đang dùng trên web
(nlp.message_model.combine_risk; "báo" = Trung bình hoặc Cao).

Chạy (đứng ở src/): python nlp/train_messages.py
Kết quả: models/message_scam_clf.pkl, reports/message/
"""
import json
import os
import re
import sys

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import (average_precision_score, confusion_matrix, f1_score,
                             precision_score, recall_score)
from sklearn.model_selection import GroupShuffleSplit, StratifiedGroupKFold

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from message_model import THRESHOLD, TextClf, combine_risk, norm  # noqa: E402
from message_signals import score_message  # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE not in sys.path:
    sys.path.insert(0, BASE)
from ml_url.predict import check_url  # noqa: E402
PUB = os.path.join(BASE, "data", "message", "public_vietnamese_sms_dataset")
OWN = os.path.join(BASE, "data", "message", "vietnamese_scam_messages_candidates.csv")
REP = os.path.join(BASE, "reports", "message")
MODEL_PATH = os.path.join(BASE, "models", "message_scam_clf.pkl")
SEED, NEAR_DUP = 42, 0.8
CANDIDATES = {"TF-IDF từ + LR": dict(use_char=False), "TF-IDF từ + ký tự + LR": dict(use_char=True)}


# ---------------------------------------------------------------- gom tin gần giống
def _shingles(t: str) -> set:
    t = re.sub(r"\[[a-z_]+\]|\d+", "#", norm(t))
    return {t[i:i + 5] for i in range(max(len(t) - 4, 1))}


def near_dup_groups(texts: list[str]) -> np.ndarray:
    """Union-find: hai tin có Jaccard(cụm 5 ký tự) >= NEAR_DUP thì chung nhóm."""
    sh = [_shingles(t) for t in texts]
    parent = list(range(len(texts)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i in range(len(sh)):
        for j in range(i + 1, len(sh)):
            inter = len(sh[i] & sh[j])
            if inter and inter / len(sh[i] | sh[j]) >= NEAR_DUP:
                parent[find(i)] = find(j)
    return np.array([find(i) for i in range(len(texts))])


# ---------------------------------------------------------------- đo
def metrics(y, score, pred):
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    both = len(set(y)) > 1
    return {"n": len(y), "Precision": round(precision_score(y, pred, zero_division=0), 4) if both else None,
            "Recall": round(recall_score(y, pred, zero_division=0), 4),
            "F1": round(f1_score(y, pred, zero_division=0), 4) if both else None,
            "Báo nhầm tin hợp lệ": round(fp / (fp + tn), 4) if fp + tn else None,
            "PR_AUC": round(average_precision_score(y, score), 4) if both and score is not None else None,
            "TP": int(tp), "FP": int(fp), "TN": int(tn), "FN": int(fn)}


def evaluate(name_set, df, models, rep_rows, err_frames):
    y, texts = df.label.values, df.message.tolist()
    sig = [score_message(t, url_checker=check_url)["muc_do"] for t in texts]
    sig_score = np.array([{"Thấp": 0, "Trung bình": .5, "Cao": 1}[s] for s in sig])
    preds = {"Bộ chấm dấu hiệu": (sig_score, (sig_score >= .5).astype(int))}
    for name, m in models.items():
        p = m.predict_proba(texts)[:, 1]
        preds[name] = (p, (p >= THRESHOLD).astype(int))
    web_name = next(iter(models))  # mô hình được chọn luôn đặt đầu tiên
    p_best = preds[web_name][0]
    web = [combine_risk(s, {"diem": p, "la_rac_lua_dao": p >= THRESHOLD}) for s, p in zip(sig, p_best)]
    web_score = np.array([{"Thấp": 0, "Trung bình": .5, "Cao": 1}[w] for w in web])
    preds["Kết hợp trên web (≥ Trung bình)"] = (web_score, (web_score >= .5).astype(int))
    for name, (sc, pr) in preds.items():
        rep_rows.append({"Tập": name_set, "Cách": name, **metrics(y, sc, pr)})
    # lỗi của mô hình chọn và của kết quả trên web
    for name in (web_name, "Kết hợp trên web (≥ Trung bình)"):
        sc, pr = preds[name]
        e = df.assign(cach=name, diem=np.round(sc, 3), du_doan=pr, muc_web=web, muc_dau_hieu=sig)
        e = e[e.du_doan != e.label].copy()
        e["loai_loi"] = np.where(e.label == 1, "BỎ SÓT tin rác/lừa đảo", "BÁO NHẦM tin hợp lệ")
        err_frames.append(e.assign(tap=name_set)[["tap", "cach", "loai_loi", "message", "label", "diem",
                                                   "muc_dau_hieu", "muc_web"]])


# ---------------------------------------------------------------- dữ liệu
def load():
    allrows = pd.read_csv(OWN, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    allrows = allrows[allrows.verification_status != "rejected"].rename(columns={"text": "message"})
    allrows["label"] = allrows.is_scam.astype(int)
    st, vs = allrows.source_type, allrows.verification_status
    # HỌC: 250 tin công khai (nhãn tác giả) + tin AI sinh dành để học (tạm thời, chưa có tin cá nhân thật)
    learn = allrows[((st == "public_dataset") & vs.isin(["verified", "source_labeled"]))
                    | (st == "synthetic_train")].reset_index(drop=True)
    indep = allrows[(st == "news") & (vs == "verified")].reset_index(drop=True)
    # tự thu thập / AI sinh để kiểm thử: không dùng để học, mỗi loại đo riêng (tính cả dòng pending_review)
    extra = {k: allrows[st == k].reset_index(drop=True) for k in ("self_collected", "synthetic")}
    ext = pd.read_csv(os.path.join(PUB, "test.csv")).dropna(subset=["message"]).reset_index(drop=True)

    parts = [learn, ext, indep, extra["self_collected"], extra["synthetic"]]
    g = near_dup_groups([t for p in parts for t in p.message.tolist()])
    i = 0
    for p in parts:
        p["g"] = g[i:i + len(p)]
        i += len(p)
    learn_groups = set(learn.g)
    n_ext0 = len(ext)
    ext = ext[~ext.g.isin(learn_groups) & ~ext.g.isin(set(indep.g))].drop_duplicates("g")
    leak = {"bao": int(indep.g.isin(learn_groups).sum()),
            "tu_thu_thap": int(extra["self_collected"].g.isin(learn_groups).sum()),
            "ai_sinh_kiem_thu": int(extra["synthetic"].g.isin(learn_groups).sum())}
    # tập kiểm tra không được có tin gần giống dữ liệu học
    for k in ("self_collected", "synthetic"):
        extra[k] = extra[k][~extra[k].g.isin(learn_groups)].reset_index(drop=True)
    indep = indep[~indep.g.isin(learn_groups)].reset_index(drop=True)
    n_syn = int((learn.source_type == "synthetic_train").sum())
    print(f"Học: {len(learn)} tin ({len(learn) - n_syn} công khai + {n_syn} AI sinh; {learn.g.nunique()} nhóm gần giống) | "
          f"độc lập (báo): {len(indep)} | cùng nguồn: {n_ext0} -> {len(ext)} | tin gần giống dữ liệu học đã bỏ khỏi tập kiểm tra: {leak}")
    return learn, indep, ext, extra, {"hoc": len(learn), "hoc_ai_sinh": n_syn, "nhom_gan_giong_hoc": int(learn.g.nunique()),
                                      "doc_lap_bao": len(indep), "gan_giong_da_bo": leak,
                                      "cung_nguon_goc": n_ext0, "cung_nguon_sau_loc": len(ext)}


def main():
    os.makedirs(REP, exist_ok=True)
    learn, indep, ext, extra, sizes = load()

    # 80/20 theo nhóm gần giống
    tr_i, ho_i = next(GroupShuffleSplit(1, test_size=0.2, random_state=SEED).split(learn, learn.label, learn.g))
    tr, ho = learn.iloc[tr_i], learn.iloc[ho_i]
    sizes.update(train=len(tr), giu_rieng=len(ho))
    print(f"train {len(tr)} / giữ riêng {len(ho)} (không nhóm nào nằm ở cả hai phía)")

    # chọn mô hình: 5-fold CV theo nhóm trên train
    cv = StratifiedGroupKFold(5, shuffle=True, random_state=SEED)
    cv_rows = []
    for name, kw in CANDIDATES.items():
        f1s = []
        for a, b in cv.split(tr, tr.label, tr.g):
            m = TextClf(**kw).fit(tr.message.iloc[a].tolist(), tr.label.values[a])
            f1s.append(f1_score(tr.label.values[b], m.predict(tr.message.iloc[b].tolist())))
        cv_rows.append({"Mô hình": name, "F1 CV TB": round(np.mean(f1s), 4), "± độ lệch": round(np.std(f1s), 4)})
    cv_df = pd.DataFrame(cv_rows)
    print(cv_df.to_string(index=False))
    best = cv_df.sort_values("F1 CV TB", ascending=False).iloc[0]["Mô hình"]

    order = [best] + [n for n in CANDIDATES if n != best]
    fitted = {n: TextClf(**CANDIDATES[n]).fit(tr.message.tolist(), tr.label.values) for n in order}
    rows, errs = [], []
    evaluate("Giữ riêng 20% (cùng nguồn)", ho, fitted, rows, errs)
    evaluate("test.csv công khai (cùng nguồn, đã bỏ gần giống)", ext, fitted, rows, errs)
    evaluate("Tin lừa đảo từ báo (ĐỘC LẬP, chỉ có tin lừa đảo)", indep, fitted, rows, errs)
    if len(extra["self_collected"]):
        evaluate("Tin nhóm tự thu thập (ĐỘC LẬP)", extra["self_collected"], fitted, rows, errs)
    if len(extra["synthetic"]):
        evaluate("Tin do AI sinh (tham khảo, không phải tin thật)", extra["synthetic"], fitted, rows, errs)
    sizes.update(tu_thu_thap=len(extra["self_collected"]), ai_sinh=len(extra["synthetic"]))
    res = pd.DataFrame(rows)
    pd.set_option("display.width", 250)
    print(res.drop(columns=["PR_AUC"]).to_string(index=False))
    res.to_csv(os.path.join(REP, "ket_qua_danh_gia.csv"), index=False, encoding="utf-8-sig")
    cv_df.to_csv(os.path.join(REP, "ket_qua_cv.csv"), index=False, encoding="utf-8-sig")
    err = pd.concat(errs, ignore_index=True)
    err[err.loai_loi.str.startswith("BỎ SÓT")].to_csv(os.path.join(REP, "loi_bo_sot.csv"), index=False, encoding="utf-8-sig")
    err[err.loai_loi.str.startswith("BÁO NHẦM")].to_csv(os.path.join(REP, "loi_bao_nham.csv"), index=False, encoding="utf-8-sig")
    for old in ("ket_qua_test.csv", "ket_qua_kiem_tra_ngoai.csv", "loi_du_doan_test.csv"):  # file của lần chạy cũ
        if os.path.exists(os.path.join(REP, old)):
            os.remove(os.path.join(REP, old))

    # Mô hình bàn giao học lại trên toàn bộ tập học; các chỉ số ở trên đo mô hình chỉ học phần train.
    final = TextClf(**CANDIDATES[best]).fit(learn.message.tolist(), learn.label.values)
    joblib.dump({"model": final, "threshold": THRESHOLD, "ten": best, "version": "2.1",
                 "bai_toan": "phát hiện tin rác hoặc nghi ngờ lừa đảo",
                 "nhan": {0: "hợp lệ", 1: "rác hoặc nghi ngờ lừa đảo"},
                 "nguon_du_lieu": "250 tin của bộ vietnamese_sms_dataset (CC BY 4.0, nhãn của tác giả bộ dữ liệu) "
                                  "+ 90 tin do AI sinh (synthetic_train)"}, MODEL_PATH)
    json.dump({"bai_toan": "phát hiện tin rác hoặc nghi ngờ lừa đảo", "mo_hinh_chon": best, "nguong": THRESHOLD,
               "nguong_gan_giong": NEAR_DUP, "kich_thuoc": sizes, "ket_qua": rows},
              open(os.path.join(REP, "tom_tat.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"Bỏ sót: {int(err.loai_loi.str.startswith('BỎ SÓT').sum())} dòng, báo nhầm: "
          f"{int(err.loai_loi.str.startswith('BÁO NHẦM').sum())} dòng (tính cả hai cách) | Đã lưu {MODEL_PATH}")


if __name__ == "__main__":
    main()
