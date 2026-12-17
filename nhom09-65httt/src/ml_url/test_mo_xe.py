"""Kiểm thử mo_xe.py. Chạy ở src/: python -m unittest ml_url/test_mo_xe.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mo_xe import _tach_chuoi, mo_xe_url  # noqa: E402


class MoXeTest(unittest.TestCase):
    def test_ten_mien_that(self):
        for u, that in (("https://vietcombank.com.vn.xacthuc-otp.com/login", "xacthuc-otp[.]com"),
                        ("hxxps://www[.]vietcombank[.]com[.]vn/", "vietcombank[.]com[.]vn"),
                        ("https://vietcombank.com.vn@trang-la.top/x", "trang-la[.]top"),
                        ("https://trang-la.top\\@vietcombank.com.vn/", "trang-la[.]top"),
                        ("http://192.168.1.1:8080/login", "192[.]168[.]1[.]1"),
                        ("shopee.vn", "shopee[.]vn"),
                        ("HTTP://WWW.Shopee-TriAn.COM/a", "shopee-trian[.]com")):
            self.assertEqual(mo_xe_url(u)["ten_mien_that"], that, u)

    def test_tach_du_moi_phan(self):
        u = "https://ten:mk@a.b.vi-du.com:8443/x/y.php?q=1#z"
        self.assertEqual([p for p, _ in _tach_chuoi(u)], ["giao_thuc", "tai_khoan", "ten_mien_phu", "ten_mien_that",
                                                          "cong", "duong_dan", "tham_so", "neo"])
        self.assertEqual("".join(c for _, c in _tach_chuoi(u)), u)

    def test_nhan_ra_muon_ten_thuong_hieu(self):
        for u in ("https://vietcombank.com.vn.xacthuc-otp.com/", "https://mbbank-khuyenmai.vip/",
                  "https://vietcombank.top/", "https://vietc0mbank.com/"):
            r = mo_xe_url(u)
            self.assertIsNotNone(r["thuong_hieu_muon"], u)
            self.assertTrue(any(p["dang_chu_y"] for p in r["phan"]), u)

    def test_trang_chinh_thuc_khong_bi_gan_co(self):
        for u in ("https://www.vietcombank.com.vn/vi-VN", "https://ebanking.mbbank.com.vn/login",
                  "https://dangky.dichvucong.gov.vn/register", "https://accounts.google.com/signin"):
            r = mo_xe_url(u)
            self.assertIsNone(r["thuong_hieu_muon"], u)
            self.assertFalse(any(p["dang_chu_y"] for p in r["phan"]), u)

    def test_luon_che_url(self):
        r = mo_xe_url("https://shopee.vn/login?next=https://shopee-trian.com/a")
        self.assertNotIn("http", r["url_hien_thi"])
        self.assertNotIn(".", r["url_hien_thi"].replace("[.]", ""))

    def test_dau_vao_sai(self):
        for u in ("", "  ", None, 12, "http://"):
            with self.assertRaises(ValueError):
                mo_xe_url(u)


if __name__ == "__main__":
    unittest.main()
