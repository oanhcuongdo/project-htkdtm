"""
TV3 - Phát hiện tên miền giả mạo bằng ký tự gần giống (typosquatting / homoglyph).

Ví dụ kẻ lừa đảo hay dùng:
    vietc0mbank   (số 0 thay chữ o)        vletcombank  (l thay i)
    vietcombannk  (gõ thừa 1 chữ)          vietcombank.top (đúng tên, sai đuôi)
    xn--vietcmbank-...  (punycode, chữ Cyrillic giả chữ Latin)

Module chỉ xử lý chuỗi ký tự, không truy cập mạng, không phân giải DNS.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from url_features import _EXTRACT, parse  # noqa: E402

# Thương hiệu hay bị giả mạo -> các tên miền chính thức (registered domain)
OFFICIAL_BRAND_DOMAINS = {
    "vietcombank": {"vietcombank.com.vn"},
    "techcombank": {"techcombank.com.vn", "techcombank.com"},
    "vietinbank": {"vietinbank.vn"},
    "agribank": {"agribank.com.vn"},
    "sacombank": {"sacombank.com.vn", "sacombank.com"},
    "mbbank": {"mbbank.com.vn"},
    "tpbank": {"tpb.vn", "tpbank.vn"},
    "vpbank": {"vpbank.com.vn"},
    "bidv": {"bidv.com.vn", "bidv.vn"},
    "shopee": {"shopee.vn", "shopee.com"},
    "lazada": {"lazada.vn", "lazada.com"},
    "momo": {"momo.vn"},
    "zalopay": {"zalopay.vn", "zalopay.com.vn"},
    "viettel": {"viettel.vn", "viettel.com.vn"},
    "mobifone": {"mobifone.vn"},
    "vneid": {"vneid.gov.vn"},
    "dichvucong": {"dichvucong.gov.vn"},
    "paypal": {"paypal.com"},
    "facebook": {"facebook.com"},
    "microsoft": {"microsoft.com"},
    "netflix": {"netflix.com"},
    "binance": {"binance.com"},
}

# Thương hiệu quốc tế có nhiều tên miền quốc gia hợp lệ (microsoft.us, facebook.de...)
# -> không áp dụng luật "đúng tên nhưng sai đuôi" để tránh báo nhầm
GLOBAL_BRANDS = {"paypal", "facebook", "microsoft", "netflix", "binance"}

# Ký tự hay bị dùng để giả chữ cái (số, chữ Cyrillic/Hy Lạp nhìn giống chữ Latin)
HOMOGLYPHS = {
    "0": "o", "1": "l", "3": "e", "4": "a", "5": "s", "7": "t", "8": "b", "9": "g",
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x", "у": "y",
    "і": "i", "ј": "j", "ѕ": "s", "ԁ": "d", "ɡ": "g", "ο": "o", "ν": "v",
}
MULTI_GLYPHS = {"rn": "m", "vv": "w", "cl": "d"}


def levenshtein(a: str, b: str) -> int:
    """Khoảng cách chỉnh sửa (số lần thêm/xóa/sửa 1 ký tự để a thành b)."""
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def decode_punycode(host: str) -> str:
    """Giải mã nhãn xn-- về chữ Unicode để thấy ký tự giả. Lỗi thì giữ nguyên."""
    parts = []
    for p in host.split("."):
        if p.startswith("xn--"):
            try:
                p = p.encode("ascii").decode("idna")
            except (UnicodeError, ValueError):
                pass
        parts.append(p)
    return ".".join(parts)


def normalize_glyphs(s: str) -> str:
    """Đổi các ký tự giả về chữ cái thật: vietc0mbank -> vietcombank."""
    s = "".join(HOMOGLYPHS.get(ch, ch) for ch in s.lower())
    for k, v in MULTI_GLYPHS.items():
        s = s.replace(k, v)
    return s


def _max_distance(brand: str) -> int:
    # Tên càng ngắn càng dễ trùng tên hợp lệ khác (mbbank ~ mbank.pl, tpbank ~ vrbank.de)
    # -> tên ngắn chỉ xét khớp sau khi chuẩn hóa ký tự giả, không xét lệch chữ
    if len(brand) >= 11:
        return 2
    if len(brand) >= 7:
        return 1
    return 0


def check_lookalike(url: str) -> dict | None:
    """
    Trả về None nếu không thấy dấu hiệu, ngược lại trả dict:
      thuong_hieu        : thương hiệu bị nghi giả mạo
      kieu               : cách giả mạo
      ten_mien_nghi_ngo  : tên miền trong URL
      ten_mien_chinh_thuc: tên miền thật của thương hiệu
    """
    _, _, host, _ = parse(url)
    if not host:
        return None
    ext = _EXTRACT(host)
    reg_domain = (ext.top_domain_under_public_suffix or host).lower()
    label = (ext.domain or "").lower()

    # Tên miền chính thức -> không nghi ngờ
    for official in OFFICIAL_BRAND_DOMAINS.values():
        if reg_domain in official:
            return None

    decoded = decode_punycode(label) if label.startswith("xn--") else label
    is_puny = decoded != label
    # Xét cả tên miền chính và từng cụm giữa dấu gạch ngang: "vietc0mbank-xacminh"
    candidates = {decoded, *[t for t in decoded.split("-") if len(t) >= 4]}

    for brand, official in OFFICIAL_BRAND_DOMAINS.items():
        ket_qua = {
            "thuong_hieu": brand,
            "ten_mien_nghi_ngo": reg_domain,
            "ten_mien_chinh_thuc": ", ".join(sorted(official)),
        }
        for c in candidates:
            if c == brand:
                if c == decoded and not is_puny and brand not in GLOBAL_BRANDS:
                    return {**ket_qua, "kieu": "Đúng tên thương hiệu nhưng sai đuôi tên miền"}
                if is_puny:
                    return {**ket_qua, "kieu": "Tên miền punycode giả chữ cái của thương hiệu"}
                continue  # tên thương hiệu là 1 cụm trong tên miền -> đã có đặc trưng brand_not_in_domain
            if normalize_glyphs(c) == brand:
                kieu = ("Tên miền punycode giả chữ cái của thương hiệu" if is_puny
                        else "Thay chữ cái bằng số/ký tự nhìn giống")
                return {**ket_qua, "kieu": kieu}
            d = _max_distance(brand)
            # Giữ nguyên chữ cái đầu (kiểu gõ nhầm/giả mạo phổ biến), tránh nhầm finance ~ binance
            if (d and c[0] == brand[0] and c not in OFFICIAL_BRAND_DOMAINS
                    and abs(len(c) - len(brand)) <= d and 0 < levenshtein(c, brand) <= d):
                return {**ket_qua, "kieu": f"Gần giống tên thương hiệu (lệch {levenshtein(c, brand)} ký tự)"}
    return None


if __name__ == "__main__":
    for u in sys.argv[1:] or ["hxxp://vietc0mbank[.]com/login", "vletcombank-xacminh[.]top",
                              "vietcombank[.]top", "hxxps://www[.]vietcombank[.]com[.]vn/"]:
        print(u, "->", check_lookalike(u))
