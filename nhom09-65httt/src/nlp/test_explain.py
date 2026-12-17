"""Kiểm thử explain.py. Chạy ở src/: python -m unittest nlp/test_explain.py"""
import os
import sys
import unittest

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from explain import explain_article  # noqa: E402
from text_utils import tokenize  # noqa: E402

TEXT = "Giả danh công an gọi điện yêu cầu chuyển tiền để phục vụ điều tra"


class ExplainTest(unittest.TestCase):
    def test_khop_mo_hinh_tren_moi_bai(self):
        """Nhóm, độ tin cậy và điểm cộng từ các đóng góp phải đúng bằng kết quả của mô hình."""
        import joblib
        model = joblib.load(os.path.join(HERE, "..", "models", "nlp_tfidf_lr.pkl"))["model"]
        labels = list(model.classes_)
        for t in pd.read_csv(os.path.join(HERE, "..", "data", "nlp", "articles_labeled.csv"))["text"]:
            r = explain_article(t, top_n=10_000)
            p, d = model.predict_proba([tokenize(t)])[0], model.decision_function([tokenize(t)])[0]
            c = int(np.argmax(p))
            self.assertEqual(r["nhom"], labels[c])
            self.assertAlmostEqual(r["do_tin_cay"], p[c], places=3)
            total = r["he_so_chan"] + sum(i["dong_gop"] for i in r["ung_ho"] + r["phan_doi"])
            self.assertAlmostEqual(total, d[c] - d.mean(), delta=0.02)  # sai số do làm tròn

    def test_bo_tu_ung_ho_lam_giam_diem(self):
        r = explain_article(TEXT)
        self.assertEqual(r["nhom"], "GIA_DANH_CO_QUAN")
        self.assertLess(explain_article(TEXT.replace("Giả danh công an", ""), r["nhom"])["do_tin_cay"], r["do_tin_cay"])

    def test_chon_nhom_khac_va_dau_vao_rong(self):
        self.assertEqual(explain_article(TEXT, "GIA_BAC_SI_Y_TE")["nhom"], "GIA_BAC_SI_Y_TE")
        with self.assertRaises(ValueError):
            explain_article(TEXT, "KHONG_CO")
        for t in ("", None, "xyzabc qwerty"):
            r = explain_article(t)
            self.assertEqual((r["ung_ho"], r["phan_doi"]), ([], []))


if __name__ == "__main__":
    unittest.main()
