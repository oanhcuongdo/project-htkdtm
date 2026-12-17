"""Kiểm thử link_an.py. Chạy ở src/: python -m unittest ml_url/test_link_an.py"""
import os
import sys
import unittest
from urllib.parse import quote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from link_an import check_url_day_du, tim_link_an  # noqa: E402
from predict import check_url  # noqa: E402

XAU = "https://vietcombank-xacminh.top/login"


class LinkAnTest(unittest.TestCase):
    def test_tim_link_o_moi_dang(self):
        for u in (f"https://shopee.vn/login?next={XAU}",
                  f"https://shopee.vn/login?next={quote(XAU, safe='')}&lang=vi",
                  f"https://shopee.vn/login?next={quote(quote(XAU, safe=''), safe='')}",
                  f"https://shopee.vn/go/{XAU}",
                  f"https://shopee.vn/login#{XAU}",
                  "hxxps://shopee[.]vn/login?next=hxxps://vietcombank-xacminh[.]top/login"):
            self.assertEqual(tim_link_an(u), [XAU], u)

    def test_bo_qua_link_cung_ten_mien_va_url_thuong(self):
        for u in ("https://shopee.vn/buyer/login?next=https%3A%2F%2Fshopee.vn%2F",
                  "https://id.zalo.me/login?continue=https://chat.zalo.me/",
                  "https://vnexpress.net/bai-viet.html", "http://a.vn/?u=http://", "shopee.vn"):
            self.assertEqual(tim_link_an(u), [], u)

    def test_link_xau_giau_trong_ten_mien_chinh_thuc(self):
        u = f"https://shopee.vn/buyer/login?next={XAU}"
        self.assertEqual(check_url(u)["muc_do"], "Thấp")
        r = check_url_day_du(u)
        self.assertEqual(r["muc_do"], "Cao")
        self.assertIn("vietcombank-xacminh[.]top", r["bang_chung"][0])

    def test_link_that_ben_trong_khong_bi_nang(self):
        r = check_url_day_du("https://www.facebook.com/sharer.php?u=https://www.vietcombank.com.vn/")
        self.assertEqual(r["muc_do"], "Thấp")

    def test_url_khong_co_link_an_giu_nguyen_ket_qua(self):
        for u in ("https://www.vietcombank.com.vn/", XAU):
            r = check_url_day_du(u)
            self.assertEqual(r.pop("link_an"), [])
            self.assertEqual(r, check_url(u))

    def test_url_khong_hop_le(self):
        for u in ("", None, "http://"):
            with self.assertRaises(ValueError):
                check_url_day_du(u)


if __name__ == "__main__":
    unittest.main()
