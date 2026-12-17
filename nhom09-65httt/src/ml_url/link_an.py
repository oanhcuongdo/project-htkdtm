"""
TV3 - Phát hiện link ẩn bên trong một URL khác (chuyển hướng, open redirect).

Ví dụ: hxxps://trang-that[.]vn/login?next=https://trang-gia[.]top/qua-tang
Người dùng thấy tên miền quen thuộc ở đầu, nhưng có thể bị đưa tới địa chỉ nằm phía sau.
check_url chỉ xét tên miền bên ngoài, nên nếu đó là tên miền chính thức thì điểm bị hạ xuống "Thấp".

check_url_day_du(url) chấm cả link bên ngoài lẫn link ẩn và lấy điểm cao nhất.
Kết quả có đủ các khóa của check_url, thêm khóa "link_an".

AN TOÀN: chỉ tách chuỗi ký tự, không truy cập mạng, không đi theo chuyển hướng. Vì vậy không
biết trang ngoài có thật sự chuyển hướng hay không; link rút gọn và link mã hóa base64 cũng
không nhìn thấy được.

Chạy thử: python ml_url/link_an.py "hxxps://vi-du[.]vn/?next=hxxps://abc[.]top/login"
"""
import os
import re
import sys
from urllib.parse import unquote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from predict import check_url, muc_do_va_khuyen_cao  # noqa: E402
from url_features import defang, parse, refang, registered_domain  # noqa: E402

_LINK_RE = re.compile(r"h(?:tt|xx)ps?://", re.IGNORECASE)
SO_LAN_GIAI_MA = 3  # kẻ lừa đảo có thể mã hóa %xx nhiều lớp
SO_LINK_TOI_DA = 5


def _cat_link(doan: str, trong_tham_so: bool) -> str:
    """Bỏ các tham số của URL bên ngoài đứng sau link ẩn."""
    doan = re.split(r"[\s\"'<>]", doan)[0]
    return re.split(r"[&;]", doan)[0] if trong_tham_so else doan


def tim_link_an(url: str) -> list[str]:
    """Trả về các link nằm bên trong URL và có tên miền gốc KHÁC tên miền bên ngoài."""
    ngoai = refang(url)
    mien_ngoai = registered_domain(ngoai)
    m = re.match(r"^[a-z][a-z0-9+.-]*://", ngoai, re.IGNORECASE)
    phan_sau = ngoai[m.end():] if m else ngoai

    ket_qua, da_thay = [], {mien_ngoai}
    for _ in range(SO_LAN_GIAI_MA + 1):
        vi_tri = [k.start() for k in _LINK_RE.finditer(phan_sau)]
        for i, bat_dau in enumerate(vi_tri):
            ket_thuc = vi_tri[i + 1] if i + 1 < len(vi_tri) else len(phan_sau)
            link = refang(_cat_link(phan_sau[bat_dau:ket_thuc], "?" in phan_sau[:bat_dau]))
            mien = registered_domain(link) if parse(link)[2] else ""
            if "." in mien and mien not in da_thay:
                da_thay.add(mien)
                ket_qua.append(link)
        giai_ma = unquote(phan_sau)
        if giai_ma == phan_sau:
            break
        phan_sau = giai_ma
    return ket_qua[:SO_LINK_TOI_DA]


def check_url_day_du(url: str) -> dict:
    """
    Như check_url, thêm "link_an": list[{url_hien_thi, diem_nghi_ngo, muc_do, bang_chung}].
    Điểm cuối = điểm cao nhất giữa link bên ngoài và các link ẩn (không bao giờ hạ điểm).
    Ném ValueError như check_url nếu URL bên ngoài không hợp lệ.
    """
    kq = check_url(url)
    kq["link_an"] = []
    for link in tim_link_an(url):
        try:
            con = check_url(link)
        except ValueError:
            continue
        kq["link_an"].append({k: con[k] for k in ("url_hien_thi", "diem_nghi_ngo", "muc_do", "bang_chung")})
    if not kq["link_an"]:
        return kq

    nang = max(kq["link_an"], key=lambda d: d["diem_nghi_ngo"])
    mien = defang(registered_domain(nang["url_hien_thi"]))
    kq["bang_chung"] = [f"Bên trong URL có link tới tên miền khác: {mien} (mức {nang['muc_do']})", *kq["bang_chung"]]
    if nang["diem_nghi_ngo"] > kq["diem_nghi_ngo"]:
        kq["diem_nghi_ngo"] = nang["diem_nghi_ngo"]
        kq["muc_do"], kq["khuyen_cao"] = muc_do_va_khuyen_cao(nang["diem_nghi_ngo"])
        kq["dieu_chinh"] = [*kq["dieu_chinh"], f"Nâng điểm lên {nang['diem_nghi_ngo']:.0%} theo link ẩn tới {mien}"]
    return kq


if __name__ == "__main__":
    for u in sys.argv[1:] or ["hxxps://shopee[.]vn/buyer/login?next=hxxps://shopee-trian[.]com/qua-tang"]:
        r = check_url_day_du(u)
        print(f"{r['muc_do']} ({r['diem_nghi_ngo']:.1%})  {r['url_hien_thi']}")
        for dong in r["bang_chung"] + r["dieu_chinh"]:
            print("  -", dong)
