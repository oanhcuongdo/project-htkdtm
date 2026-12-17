"""
TV2 - Giải thích vì sao mô hình TF-IDF + từ khóa + LR chọn một nhóm thủ đoạn.

    from explain import explain_article
    gt = explain_article("Giả danh công an gọi điện yêu cầu chuyển tiền ...")
    # gt["ung_ho"]: các từ đẩy điểm của nhóm lên, gt["phan_doi"]: các từ kéo điểm xuống

Mô hình là tuyến tính nên điểm của nhóm c = hệ số chặn + tổng (giá trị đặc trưng x hệ số).
Đóng góp được so với trung bình 10 nhóm, vì chỉ chênh lệch giữa các nhóm mới ảnh hưởng tới kết quả.
Đây là giải thích cách MÔ HÌNH tính điểm, không phải bằng chứng rằng nội dung là lừa đảo.
Luôn dùng mô hình TF-IDF, không giải thích được PhoBERT.

Chạy thử: python nlp/explain.py "nội dung bài viết"
"""
import os
import sys

import joblib
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from keyword_features import GUIDE_KEYWORDS  # noqa: E402
from manual_labels import GROUPS  # noqa: E402
from text_utils import tokenize  # noqa: E402

MODEL_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models", "nlp_tfidf_lr.pkl")
_cache = {}


def _load():
    if not _cache:
        bundle = joblib.load(MODEL_PATH)
        union, lr = bundle["model"][0], bundle["model"][-1]
        _cache.update(
            union=union, lr=lr, name=bundle["name"],
            words=list(union.transformer_list[0][1].get_feature_names_out()),
            coef=lr.coef_ - lr.coef_.mean(axis=0),
            bias=lr.intercept_ - lr.intercept_.mean(),
        )
    return _cache


def explain_article(text: str, nhom: str = None, top_n: int = 5) -> dict:
    """
    nhom: nhóm cần giải thích, mặc định là nhóm mô hình chọn.
    ung_ho / phan_doi: list[{tu, loai, dong_gop}], sắp theo mức ảnh hưởng giảm dần.
    loai: "từ trong bài" (TF-IDF) hoặc "từ khóa nhóm X" (đặc trưng từ khóa theo định nghĩa nhãn).
    diem_nhom = he_so_chan + tổng mọi đóng góp (kể cả các từ không được liệt kê).
    """
    m = _load()
    tokens = tokenize(text or "")
    x = m["union"].transform([tokens])
    x = np.asarray(x.todense()).ravel()
    labels = list(m["lr"].classes_)
    proba = m["lr"].predict_proba(x.reshape(1, -1))[0]
    if nhom is None:
        nhom = labels[int(np.argmax(proba))]
    elif nhom not in labels:
        raise ValueError(f"Không có nhóm: {nhom}")
    c = labels.index(nhom)
    contrib = x * m["coef"][c]

    n_words, plain = len(m["words"]), tokens.replace("_", " ").lower()
    items = []
    for i in np.flatnonzero(contrib):
        if i < n_words:
            name, kind = m["words"][i].replace("_", " "), "từ trong bài"
        else:
            code = list(GUIDE_KEYWORDS)[i - n_words]
            name = ", ".join(w for w in GUIDE_KEYWORDS[code] if w in plain)
            kind = f"từ khóa nhóm {GROUPS[code][0]}"
        items.append({"tu": name, "loai": kind, "dong_gop": round(float(contrib[i]), 4)})
    items.sort(key=lambda d: -abs(d["dong_gop"]))
    return {
        "nhom": nhom,
        "do_tin_cay": round(float(proba[c]), 4),
        "ung_ho": [d for d in items if d["dong_gop"] > 0][:top_n],
        "phan_doi": [d for d in items if d["dong_gop"] < 0][:top_n],
        "diem_nhom": round(float(m["bias"][c] + contrib.sum()), 4),
        "he_so_chan": round(float(m["bias"][c]), 4),
        "so_dac_trung_nhan_ra": len(items),
        "mo_hinh": m["name"],
    }


if __name__ == "__main__":
    for t in sys.argv[1:] or ["Giả danh công an gọi điện yêu cầu chuyển tiền để phục vụ điều tra"]:
        r = explain_article(t)
        print(f"\n{t}\n=> {r['nhom']} ({r['do_tin_cay']:.1%}), nhận ra {r['so_dac_trung_nhan_ra']} đặc trưng")
        for title, key in (("Ủng hộ", "ung_ho"), ("Phản đối", "phan_doi")):
            print(f"  {title}:", "; ".join(f"{d['tu']} [{d['loai']}] {d['dong_gop']:+.2f}" for d in r[key]) or "(không có)")
