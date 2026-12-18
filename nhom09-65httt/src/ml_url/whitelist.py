"""
TV3 - Danh sách trắng tên miền chính thức tại Việt Nam.

Mục đích: giảm báo nhầm. Một số trang thật có URL "trông giống lừa đảo" theo mô hình
lexical (nhiều gạch ngang, tên dài, có tên thương hiệu...), ví dụ viettelpost.com.vn,
zalopay.com.vn. Nếu tên miền đăng ký (registered domain) nằm trong danh sách này thì
check_url hạ điểm nghi ngờ xuống tối đa DIEM_TOI_DA.

Danh sách chỉ gồm tên miền chính thức của ngân hàng, ví điện tử, nhà mạng, sàn TMĐT
lớn và cơ quan nhà nước (đuôi .gov.vn). KHÔNG đưa các nền tảng cho người dùng tự tạo
trang (google.com, github.io, blogspot...) vì kẻ lừa đảo hay đặt trang giả trên đó.

Module chỉ xử lý chuỗi ký tự, không truy cập mạng.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lookalike import OFFICIAL_BRAND_DOMAINS  # noqa: E402
from url_features import _EXTRACT, _IP_RE, FREE_HOSTING, parse  # noqa: E402

DIEM_TOI_DA = 0.2  # điểm nghi ngờ tối đa cho URL thuộc tên miền chính thức

# Đuôi tên miền chỉ cơ quan nhà nước được cấp
HAU_TO_CHINH_THUC = (".gov.vn",)

TEN_MIEN_CHINH_THUC = set().union(*OFFICIAL_BRAND_DOMAINS.values()) | {
    # Ngân hàng
    "acb.com.vn", "shb.com.vn", "hdbank.com.vn", "vib.com.vn", "ocb.com.vn",
    "msb.com.vn", "seabank.com.vn", "abbank.vn", "lpbank.com.vn", "eximbank.com.vn",
    "vietabank.com.vn", "namabank.com.vn", "bacabank.com.vn", "pvcombank.com.vn",
    "sbv.gov.vn",
    # Ví điện tử, thanh toán
    "zalopay.com.vn", "vnpay.vn", "shopeepay.vn", "viettelmoney.vn", "napas.com.vn",
    # Nhà mạng, bưu chính
    "vnpt.vn", "vnpt.com.vn", "vnpt-technology.vn", "vinaphone.com.vn",
    "vietteltelecom.vn", "viettelpost.com.vn", "vietnampost.vn", "fpt.vn", "fpt.com",
    # Thương mại điện tử, ứng dụng phổ biến
    "tiki.vn", "sendo.vn", "shopeefood.vn", "zalo.me", "zalo.vn",
    "thegioididong.com", "dienmayxanh.com", "fptshop.com.vn", "cellphones.com.vn",
    # Điện lực, thuế, bảo hiểm xã hội (ngoài .gov.vn)
    "evn.com.vn", "evnhanoi.vn", "evnhcmc.vn", "baohiemxahoi.gov.vn",
}


def la_ten_mien_chinh_thuc(url: str) -> str | None:
    """
    Trả về tên miền chính thức khớp được (vd "viettelpost.com.vn"), hoặc None.
    Không áp dụng cho URL có dấu hiệu che giấu địa chỉ thật (@, IP, cổng riêng,
    hosting miễn phí) vì khi đó tên miền nhìn thấy chưa chắc là nơi URL dẫn tới.
    """
    u, sp, host, port = parse(url)
    if not host or "@" in sp.netloc or port is not None or _IP_RE.match(host):
        return None
    if any(h in host for h in FREE_HOSTING):
        return None
    reg = (_EXTRACT(host).top_domain_under_public_suffix or "").lower()
    if reg in TEN_MIEN_CHINH_THUC:
        return reg
    if any(host.endswith(h) for h in HAU_TO_CHINH_THUC):
        return reg or host
    return None
