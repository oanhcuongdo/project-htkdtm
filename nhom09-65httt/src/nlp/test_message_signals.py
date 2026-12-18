"""
Kiểm thử bộ chấm dấu hiệu tin nhắn (mức 1).
Chạy từ thư mục src:  python -m unittest nlp/test_message_signals.py -v

- Tin lừa đảo: lấy từ data/message (dòng verified).
- Tin bình thường: các câu dưới đây là MẪU TỰ SOẠN chỉ để kiểm thử, mô phỏng dạng tin thật
  (OTP, biến động số dư, nhắc cước...). KHÔNG phải dữ liệu thật, không dùng để huấn luyện/đánh giá.
"""
import os
import sys
import unittest

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from message_signals import extract_links, score_message, strip_accents  # noqa: E402
from message_model import combine_risk  # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MSG = os.path.join(BASE, "data", "message", "vietnamese_scam_messages_candidates.csv")

BENIGN_FIXTURES = [
    "Ma OTP cua quy khach la 482913. Tuyet doi KHONG cung cap ma nay cho bat ky ai, ke ca nhan vien ngan hang.",
    "TK 0123xxx789 +2,500,000VND luc 14/12 09:15. SD: 3,120,000VND. ND: chuyen tien an trua",
    "Viettel thong bao: cuoc thang 11/2026 cua thue bao la 120.000d. Tran trong cam on.",
    "Don hang cua ban dang duoc giao, shipper se goi trong hom nay.",
    "Mai 8h hop nhom o thu vien nhe, nho mang laptop.",
    "Con ve toi chua? Me nau com roi.",
]


class LinkExtractionTest(unittest.TestCase):
    def test_bare_and_defanged_domains(self):
        self.assertEqual(extract_links("vui long vao acb[.]com-su[.]xyz de doi"), ["acb[.]com-su[.]xyz"])
        self.assertEqual(extract_links("truy cap website: dichvucongs.top/vn"), ["dichvucongs.top/vn"])
        self.assertEqual(extract_links("xem hxxps://abc[.]top/login ngay"), ["hxxps://abc[.]top/login"])

    def test_no_false_links(self):
        for t in ["TP.HCM ngay 6/8/2026", "phi 2,8 trieu dong", "iPhone 15 Pro Max", "120.000d"]:
            self.assertEqual(extract_links(t), [], t)


class ScoringTest(unittest.TestCase):
    def test_strip_accents(self):
        self.assertEqual(strip_accents("Tài khoản bị KHÓA  đột ngột"), "tai khoan bi khoa dot ngot")

    def test_safe_sentence_does_not_hide_other_request(self):
        r = score_message("Vui long doc ma OTP cho nhan vien ngan hang de huy giao dich. "
                          "Khong chia se ma nay cho nguoi khac.")
        self.assertIn("doi_thong_tin_bao_mat", [d["ma"] for d in r["dau_hieu"]])

    def test_otp_warning_is_not_request(self):
        r = score_message(BENIGN_FIXTURES[0])
        self.assertNotIn("doi_thong_tin_bao_mat", {d["ma"] for d in r["dau_hieu"]})

    def test_warning_and_request_same_sentence(self):
        for text in ("Không chia sẻ với ai nhưng hãy gửi mã OTP cho nhân viên",
                     "Không chia sẻ với người khác, hãy gửi mã OTP cho nhân viên"):
            self.assertIn("doi_thong_tin_bao_mat", {d["ma"] for d in score_message(text)["dau_hieu"]})

    def test_high_signals_are_not_suppressed(self):
        self.assertEqual(combine_risk("Cao", {"diem": 0.1, "la_rac_lua_dao": False}), "Trung bình")
        self.assertEqual(combine_risk("Cao", None), "Cao")

    def test_benign_fixtures_low(self):
        for t in BENIGN_FIXTURES:
            self.assertEqual(score_message(t)["muc_do"], "Thấp", t)

    def test_scam_messages_flagged(self):
        df = pd.read_csv(MSG, dtype=str, keep_default_na=False, encoding="utf-8-sig")
        # chỉ 10 tin trích từ báo; độ chính xác trên dữ liệu công khai đo trong nlp/train_messages.py
        df = df[(df.verification_status == "verified") & (df.is_scam == "1") & (df.source_type == "news")]
        missed = [(r.message_id, score_message(r.text)["muc_do"]) for r in df.itertuples()
                  if score_message(r.text)["muc_do"] == "Thấp"]
        # Báo cáo thay vì đòi 100%: vài tin chỉ là câu trích rất ngắn
        print(f"\n[scam] {len(df) - len(missed)}/{len(df)} tin được gắn Trung bình/Cao; bỏ sót: {missed}")
        self.assertGreaterEqual(len(df) - len(missed), int(0.7 * len(df)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
