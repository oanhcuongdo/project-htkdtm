"""
Kiểm thử tự động cho module ml_url (TV3).

Chạy (đứng ở thư mục src/):
    python -m pytest -q ml_url/test_ml_url.py
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from predict import check_url, validate_url  # noqa: E402
from predict_batch import kiem_tra_hang_loat  # noqa: E402
from url_features import FEATURE_NAMES, defang, extract_features, refang  # noqa: E402


# ---------- url_features ----------
def test_refang_defang_hai_chieu():
    goc = "http://vi-du.xyz/login"
    da_che = defang(goc)
    assert "[.]" in da_che and da_che.startswith("hxxp")
    assert refang(da_che) == goc


def test_trich_du_dac_trung():
    f = extract_features("hxxp://vietcombank-xacminh[.]top/login")
    for ten in FEATURE_NAMES:
        assert ten in f, f"Thiếu đặc trưng {ten}"


# ---------- validate_url ----------
@pytest.mark.parametrize("dau_vao", ["", "   ", None, 123, "http://"])
def test_url_khong_hop_le_bi_tu_choi(dau_vao):
    with pytest.raises(ValueError):
        validate_url(dau_vao)


def test_url_duoc_bo_khoang_trang():
    assert validate_url("  vi-du.com  ") == "vi-du.com"


# ---------- check_url ----------
def test_url_gia_mao_bi_danh_gia_cao():
    kq = check_url("hxxp://vietcombank-xacminh-taikhoan[.]top/login[.]php")
    assert kq["muc_do"] == "Cao"
    assert kq["diem_nghi_ngo"] >= 0.7
    assert len(kq["bang_chung"]) > 0


def test_url_chinh_thuc_bi_danh_gia_thap():
    kq = check_url("hxxps://www[.]vietcombank[.]com[.]vn/")
    assert kq["muc_do"] == "Thấp"


def test_url_hien_thi_luon_duoc_che():
    kq = check_url("  HTTP://VIETCOMBANK-XACMINH.TOP/LOGIN  ")
    assert kq["url_hien_thi"].lower().startswith("hxxp")
    assert "." not in kq["url_hien_thi"].replace("[.]", "")


# ---------- predict_batch ----------
def test_kiem_tra_hang_loat_khong_dung_khi_gap_url_loi():
    df = kiem_tra_hang_loat([
        "hxxps://www[.]vietcombank[.]com[.]vn/",
        "",
        "hxxp://vietcombank-xacminh-taikhoan[.]top/login[.]php",
    ])
    assert len(df) == 3
    assert (df["muc_do"] == "Không hợp lệ").sum() == 1
    # URL nguy hiểm nhất được xếp lên đầu
    assert df.iloc[0]["muc_do"] == "Cao"


# ---------- lookalike: tên miền giả mạo ký tự gần giống ----------
from lookalike import check_lookalike, levenshtein, normalize_glyphs  # noqa: E402


def test_levenshtein_va_chuan_hoa_ky_tu():
    assert levenshtein("vletcombank", "vietcombank") == 1
    assert normalize_glyphs("vietc0mbank") == "vietcombank"
    assert normalize_glyphs("m0m0") == "momo"


@pytest.mark.parametrize("url, thuong_hieu", [
    ("hxxp://vietc0mbank[.]com/login", "vietcombank"),   # số 0 thay chữ o
    ("hxxps://vletcombank[.]com/", "vietcombank"),        # l thay i
    ("vietcombank[.]top", "vietcombank"),                 # đúng tên, sai đuôi
    ("techc0mbank[.]vip", "techcombank"),
    ("m0m0[.]vn", "momo"),
    ("hxxps://netfiix-gt[.]com/", "netflix"),
])
def test_phat_hien_ten_mien_gia_mao(url, thuong_hieu):
    kq = check_lookalike(url)
    assert kq is not None and kq["thuong_hieu"] == thuong_hieu


@pytest.mark.parametrize("url", [
    "hxxps://www[.]vietcombank[.]com[.]vn/",   # tên miền chính thức
    "hxxps://abbank[.]vn",                     # ngân hàng khác, tên ngắn
    "hxxps://finance[.]yahoo[.]com",           # finance ~ binance nhưng khác chữ đầu
    "hxxps://www[.]microsoft[.]us/",           # thương hiệu quốc tế, tên miền quốc gia hợp lệ
])
def test_khong_bao_nham_ten_mien_hop_le(url):
    assert check_lookalike(url) is None


def test_check_url_nang_diem_khi_gia_mao():
    kq = check_url("hxxps://vletcombank[.]com/")
    assert kq["gia_mao_ten_mien"]["thuong_hieu"] == "vietcombank"
    assert kq["diem_nghi_ngo"] >= 0.5 > kq["diem_mo_hinh"]
    assert kq["muc_do"] != "Thấp"
    assert kq["dieu_chinh"]


# ---------- giải thích vì sao điểm cao/thấp ----------
from giai_thich import TEN_DE_HIEU, dinh_dang  # noqa: E402


def test_moi_dac_trung_deu_co_ten_de_hieu():
    assert set(FEATURE_NAMES) <= set(TEN_DE_HIEU)


def test_giai_thich_url_gia_mao_chu_yeu_tang_nghi_ngo():
    gt = check_url("hxxp://vietcombank-xacminh-taikhoan[.]top/login[.]php")["giai_thich"]
    assert len(gt) == 5
    assert sum(g["huong"] == "Tăng nghi ngờ" for g in gt) >= 4
    assert gt[0]["ty_trong"] >= gt[-1]["ty_trong"]          # xếp từ ảnh hưởng mạnh nhất
    assert any(g["dac_trung"] == "risky_tld" for g in gt)   # đuôi .top phải nằm trong top 5


def test_giai_thich_url_chinh_thuc_chu_yeu_giam_nghi_ngo():
    gt = check_url("hxxps://www[.]vietcombank[.]com[.]vn/")["giai_thich"]
    assert gt[0]["huong"] == "Giảm nghi ngờ"
    assert all(dong[0] in "▲▼" for dong in dinh_dang(gt))


# ---------- danh sách trắng tên miền chính thức ----------
from whitelist import DIEM_TOI_DA, la_ten_mien_chinh_thuc  # noqa: E402


@pytest.mark.parametrize("url, ten_mien", [
    ("hxxps://viettelpost[.]com[.]vn/tra-cuu", "viettelpost.com.vn"),
    ("hxxps://zalopay[.]com[.]vn/", "zalopay.com.vn"),
    ("hxxps://dichvucong[.]gov[.]vn/p/home", "dichvucong.gov.vn"),
    ("hxxps://thuedientu[.]gdt[.]gov[.]vn/", "gdt.gov.vn"),
])
def test_nhan_dien_ten_mien_chinh_thuc(url, ten_mien):
    assert la_ten_mien_chinh_thuc(url) == ten_mien


@pytest.mark.parametrize("url", [
    "hxxp://viettelpost-com-vn[.]top/nhan-hang",       # chứa tên nhưng không phải tên miền thật
    "hxxp://gov[.]vn[.]dichvucong-xacminh[.]com",      # .gov.vn nằm ở đầu, tên miền thật là .com
    "hxxp://zalopay[.]com[.]vn@evil[.]top/login",      # dùng @ che địa chỉ thật
    "hxxp://zalopay[.]com[.]vn:8080/",                 # cổng riêng
    "hxxps://sites[.]google[.]com/view/vietcombank",   # nền tảng tự tạo trang
])
def test_khong_dua_url_gia_vao_danh_sach_trang(url):
    assert la_ten_mien_chinh_thuc(url) is None


def test_check_url_ha_diem_ten_mien_chinh_thuc():
    kq = check_url("hxxps://viettelpost[.]com[.]vn/")
    assert kq["ten_mien_chinh_thuc"] == "viettelpost.com.vn"
    assert kq["diem_nghi_ngo"] <= DIEM_TOI_DA
    assert kq["muc_do"] == "Thấp"


def test_danh_sach_trang_khong_nuot_url_phishing_trong_du_lieu():
    import pandas as pd
    df = pd.read_csv(os.path.join(os.path.dirname(__file__), "..", "data", "ml_url", "url_labeled.csv"))
    phishing = df[df["label"] == 1]["url_defanged"]
    assert phishing.map(la_ten_mien_chinh_thuc).notna().sum() == 0
