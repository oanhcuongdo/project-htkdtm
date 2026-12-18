"""
TV3 - "Mổ xẻ" URL: tách link thành từng phần và chỉ ra tên miền THẬT.

Kẻ lừa đảo hay đặt tên thương hiệu ở đầu link:
    hxxps://vietcombank[.]com[.]vn[.]xacthuc-otp[.]com/login
Tên miền thật là phần cuối của host (xacthuc-otp[.]com); phần đứng trước chỉ là tên miền phụ,
chủ tên miền đặt thế nào cũng được.

mo_xe_url(url) KHÔNG chấm điểm và không thay đổi kết quả của check_url, chỉ giúp người dùng
tự đọc link. Chỉ xử lý chuỗi ký tự, không truy cập mạng.

Chạy thử: python ml_url/mo_xe.py "hxxps://vietcombank[.]com[.]vn[.]xacthuc-otp[.]com/login"
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lookalike import OFFICIAL_BRAND_DOMAINS, check_lookalike  # noqa: E402
from url_features import _EXTRACT, _IP_RE, BRANDS, FREE_HOSTING, defang, refang  # noqa: E402
from whitelist import la_ten_mien_chinh_thuc  # noqa: E402

THUONG_HIEU = sorted(set(BRANDS) | set(OFFICIAL_BRAND_DOMAINS), key=len, reverse=True)

# loại phần -> (tên hiển thị, giải thích)
LOAI = {
    "giao_thuc": ("Giao thức", "https chỉ cho biết đường truyền được mã hóa, không chứng minh trang đáng tin."),
    "tai_khoan": ("Phần trước ký tự @", "Trình duyệt không dùng phần này làm địa chỉ trang. Nó hay bị lợi dụng để đánh lừa."),
    "ten_mien_phu": ("Tên miền phụ", "Chủ tên miền tự đặt tùy ý, kể cả tên của tổ chức khác."),
    "ten_mien_that": ("Tên miền thật", "Đây mới là phần cho biết link thuộc về ai."),
    "cong": ("Cổng", "Trang web thông thường hiếm khi ghi rõ cổng."),
    "duong_dan": ("Đường dẫn", "Vị trí trang bên trong website, chủ website tự đặt."),
    "tham_so": ("Tham số", "Dữ liệu gửi kèm theo link."),
    "neo": ("Vị trí trong trang", "Phần sau ký tự #."),
}


def _tach_chuoi(url: str) -> list[tuple[str, str]]:
    """Tách thành list[(loại, chữ)]; ghép các chữ lại đúng bằng URL ban đầu."""
    m = re.match(r"^([a-z][a-z0-9+.-]*://)", url, re.IGNORECASE)
    giao_thuc = m.group(1) if m else ""
    con_lai = url[len(giao_thuc):]
    # Trình duyệt coi "\" như "/", nên host cũng kết thúc tại đó
    ket = re.search(r"[/\\?#]", con_lai)
    i = ket.start() if ket else len(con_lai)
    may_chu, duoi = con_lai[:i], con_lai[i:]

    phan = [("giao_thuc", giao_thuc)]
    if "@" in may_chu:
        j = may_chu.rindex("@") + 1
        phan.append(("tai_khoan", may_chu[:j]))
        may_chu = may_chu[j:]
    cong = re.search(r":\d*$", may_chu)
    cong = cong.group(0) if cong and not may_chu.endswith("]") else ""
    host = may_chu[:len(may_chu) - len(cong)] if cong else may_chu

    that = host
    if not _IP_RE.match(host) and not host.startswith("["):
        that = _EXTRACT(host).top_domain_under_public_suffix or host
        that = host[len(host) - len(that):] if host.lower().endswith(that.lower()) else host
    phan += [("ten_mien_phu", host[:len(host) - len(that)]), ("ten_mien_that", that), ("cong", cong)]

    duong_dan, thang, neo = duoi.partition("#")
    duong_dan, hoi, tham_so = duong_dan.partition("?")
    phan += [("duong_dan", duong_dan), ("tham_so", hoi + tham_so), ("neo", thang + neo)]
    return [(loai, chu) for loai, chu in phan if chu]


def _tim_thuong_hieu(chuoi: str) -> str | None:
    """Tên ngắn (acb, evn...) phải đứng riêng một cụm để tránh trùng ngẫu nhiên."""
    cum = [c for c in re.split(r"[^a-z0-9]+", chuoi.lower()) if c]
    return next((b for b in THUONG_HIEU if any(b == c or (len(b) >= 6 and b in c) for c in cum)), None)


def mo_xe_url(url: str) -> dict:
    """
    Trả về:
      phan            : list[{loai, ten, chu, giai_thich, dang_chu_y}] theo đúng thứ tự trong link;
                        "chu" đã che ([.], hxxp), ghép lại thành url_hien_thi
      ten_mien_that   : tên miền thật, đã che
      ten_mien_chinh_thuc: True nếu khớp danh sách tên miền chính thức của dự án
      thuong_hieu_muon: thương hiệu xuất hiện trong link nhưng không khớp tên miền thật, hoặc None
      ket_luan        : một câu dễ hiểu cho người dùng
    Ném ValueError nếu URL rỗng hoặc không tách được tên miền.
    """
    if not isinstance(url, str) or not url.strip():
        raise ValueError("URL rỗng, vui lòng nhập URL cần kiểm tra.")
    phan = _tach_chuoi(refang(url))
    chu = dict(phan)
    that = chu.get("ten_mien_that", "").lower()
    if not that.strip(".") or re.search(r"\s", that):
        raise ValueError("Không tách được tên miền từ URL đã nhập.")

    host = chu.get("ten_mien_phu", "").lower() + that
    chinh_thuc = la_ten_mien_chinh_thuc("http://" + host) is not None
    la_ip = bool(_IP_RE.match(that)) or that.startswith("[")
    hosting = any(h in host for h in FREE_HOSTING)
    nhan = that.split(".")[0]
    hien = defang(that)

    chu_y, muon = set(), None
    if not chinh_thuc:
        for loai in ("tai_khoan", "ten_mien_phu"):
            b = _tim_thuong_hieu(chu.get(loai, ""))
            if b and b != nhan:
                muon = muon or b
                chu_y.add(loai)
    if "tai_khoan" in chu:
        chu_y.add("tai_khoan")
    gia = None if la_ip or chinh_thuc else check_lookalike("http://" + host)
    cum_nhan = re.split(r"[^a-z0-9]+", nhan)
    muon_nhan = None if chinh_thuc or la_ip else next((b for b in THUONG_HIEU if b in cum_nhan and b != nhan), None)
    if la_ip or gia or muon_nhan:
        chu_y.add("ten_mien_that")

    if "tai_khoan" in chu:
        ket_luan = f"Phần trước ký tự @ không phải địa chỉ trang. Link thực ra thuộc {hien}."
    elif la_ip:
        ket_luan = f"Link dùng địa chỉ IP {hien} thay cho tên miền, nên không biết trang thuộc về ai."
    elif gia:
        ket_luan = (f"Tên miền thật là {hien}, trông giống {gia['thuong_hieu']} nhưng khác tên miền chính thức "
                    f"({defang(gia['ten_mien_chinh_thuc'])}).")
    elif muon:
        ket_luan = f"Link có chữ \"{muon}\" ở tên miền phụ, nhưng tên miền thật là {hien}."
    elif muon_nhan:
        ket_luan = (f"Tên miền thật là {hien}. Tên này có chữ \"{muon_nhan}\" nhưng không nằm trong "
                    f"danh sách tên miền chính thức của dự án.")
    elif chinh_thuc:
        ket_luan = f"Tên miền thật là {hien}, có trong danh sách chính thức. Vẫn cần xem phần phía sau tên miền."
    elif hosting:
        ket_luan = f"Trang nằm trên {hien}, nơi ai cũng có thể tự tạo trang. Tên đứng trước không nói lên chủ trang là ai."
    else:
        ket_luan = f"Tên miền thật là {hien}. Hãy so với địa chỉ chính thức mà bạn biết."

    ds = []
    for i, (loai, c) in enumerate(phan):
        c = defang(c) if i == 0 and loai == "giao_thuc" else c.replace(".", "[.]")
        c = re.sub(r"http(?=s?(?::|%3a))", "hxxp", c, flags=re.IGNORECASE)
        ds.append({"loai": loai, "ten": LOAI[loai][0], "chu": c, "giai_thich": LOAI[loai][1], "dang_chu_y": loai in chu_y})
    return {
        "url_hien_thi": "".join(p["chu"] for p in ds),
        "phan": ds,
        "ten_mien_that": hien,
        "ten_mien_chinh_thuc": chinh_thuc,
        "thuong_hieu_muon": muon or muon_nhan or (gia["thuong_hieu"] if gia else None),
        "ket_luan": ket_luan,
    }


if __name__ == "__main__":
    for u in sys.argv[1:] or ["hxxps://vietcombank[.]com[.]vn[.]xacthuc-otp[.]com/login"]:
        r = mo_xe_url(u)
        print(f"\n{r['url_hien_thi']}")
        for p in r["phan"]:
            print(f"  {'(!)' if p['dang_chu_y'] else '   '} {p['ten']:<20} {p['chu']}")
        print("  =>", r["ket_luan"])
