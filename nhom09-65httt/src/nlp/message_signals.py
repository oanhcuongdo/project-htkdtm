"""
Mức 1 - Bộ chấm dấu hiệu lừa đảo cho TIN NHẮN (SMS / Zalo / Messenger).

Không phải mô hình học máy: dò các dấu hiệu mà cơ quan chức năng thường cảnh báo,
cộng điểm theo trọng số và giải thích được từng dấu hiệu. Dùng tạm cho tới khi có đủ
dữ liệu tin nhắn để huấn luyện mô hình (xem data/message/README.md).

Hiểu cả tin có dấu lẫn không dấu (so khớp trên văn bản đã bỏ dấu).
Chỉ xử lý chuỗi, không truy cập mạng.

    from nlp.message_signals import score_message
    kq = score_message("Tai khoan cua quy khach bi khoa, vui long xac minh tai abc[.]top")
    kq["muc_do"], kq["diem"], kq["dau_hieu"]
"""
from __future__ import annotations

import re
import unicodedata

# ---------------------------------------------------------------- chuẩn hóa

def strip_accents(s: str) -> str:
    """'Tài khoản bị khóa' -> 'tai khoan bi khoa' (thường, bỏ dấu, gộp khoảng trắng)."""
    s = str(s).replace("đ", "d").replace("Đ", "D")
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", s.lower()).strip()


# ---------------------------------------------------------------- link

_TLDS = (
    "com|net|org|info|biz|vn|top|xyz|site|online|shop|store|click|link|live|life|fun|vip|"
    "icu|cfd|sbs|cyou|buzz|work|tk|ml|ga|cf|gq|pw|cc|me|io|app|dev|ly|gl|co|id|in|asia|pro|win|lat|bond|rest"
)
_LINK_RE = re.compile(
    r"(?:(?:hxxps?|https?)://)?"                      # tiền tố (có thể không có)
    r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\[\.\]|\(\.\)|\.))+"  # các nhãn tên miền
    r"(?:" + _TLDS + r")\b"
    r"(?:/[^\s\"'<>]*)?",
    re.IGNORECASE,
)


# có tiền tố http/hxxp thì nhận mọi đuôi tên miền (vd .vin, .cyou...)
_PREFIXED_RE = re.compile(r"(?:hxxps?|https?)://[^\s<>\"'()]+", re.IGNORECASE)


def extract_links(text: str) -> list[str]:
    """Tách link kể cả khi không có http:// (vd 'shb[.]com-sl[.]info', 'dichvucongs.top/vn')."""
    out, seen = [], set()
    matches = list(_PREFIXED_RE.finditer(text or ""))
    spans = [m.span() for m in matches]
    matches += [m for m in _LINK_RE.finditer(text or "")
                if not any(s <= m.start() < e for s, e in spans)]
    for m in matches:
        u = m.group(0).rstrip(".,;:!?)")
        host = re.sub(r"^(?:hxxps?|https?)://", "", u, flags=re.I).split("/")[0]
        if "." not in host.replace("[.]", ".").replace("(.)", "."):
            continue
        if u.lower() not in seen:
            seen.add(u.lower())
            out.append(u)
    return out


# ---------------------------------------------------------------- dấu hiệu (so trên văn bản đã bỏ dấu)

SIGNALS = {
    "doi_thong_tin_bao_mat": {
        "ten": "Đòi mã OTP / mật khẩu / thông tin thẻ, CCCD",
        "trong_so": 3,
        "mau": r"\b(otp|ma xac (thuc|nhan|minh)|mat khau|password|ma pin|\bpin\b|so the|cvv|ngay het han the|"
               r"thong tin (the|tai khoan|ca nhan)|dang nhap|cap nhat thong tin|xac minh (tai khoan|thong tin|danh tinh)|"
               r"cccd|can cuoc|chup (anh|hinh) (cccd|mat)|cai (dat )?(app|ung dung)|tai (app|ung dung)|\.apk)\b",
    },
    "yeu_cau_tien": {
        "ten": "Yêu cầu chuyển tiền / nộp phạt / đóng phí / nạp tiền",
        "trong_so": 2,
        "mau": r"\b(chuyen (tien|khoan|ngay)|nop (phat|tien|phi)|thanh toan|dong (phi|tien)|phi (dich vu|ho so|bao hiem|xu ly)|"
               r"dat coc|nap (tien|them)|ung (tien|truoc)|tai khoan tam giu|khoan phat|bi tru)\b",
    },
    "thuc_ep_thoi_gian": {
        "ten": "Thúc ép thời gian / đe dọa hậu quả",
        "trong_so": 2,
        "mau": r"\b(trong (vong )?\d+ ?(gio|phut|h|ngay)|ngay lap tuc|khan cap|gap|ngay hom nay|het han|qua (thoi )?han|"
               r"se bi (khoa|tru|phat|dinh chi|thu hoi|cat)|tam khoa|bi khoa|tam giu|phat tang|tang them \d+%|"
               r"truy cuu trach nhiem|khoi to|lenh bat)\b",
    },
    "canh_bao_bat_thuong": {
        "ten": "Báo sự cố bất thường (giao dịch lạ, đăng nhập lạ, vi phạm, hồ sơ)",
        "trong_so": 2,
        "mau": r"\b(phat hien|bat thuong|noi khac|thiet bi (la|khac)|nuoc ngoai|vi pham|ho so .{0,20}(luu tru|duoi ten)|"
               r"lien quan (den )?(vu an|duong day)|rua tien|buu kien|chua co so nha|giao hang (that bai|khong thanh cong))\b",
    },
    "mao_danh_to_chuc": {
        "ten": "Tự xưng cơ quan / ngân hàng / doanh nghiệp lớn",
        "trong_so": 1,
        "mau": r"\b(bo cong an|cong an|csgt|canh sat|vien kiem sat|toa an|co quan dieu tra|cuc thue|chi cuc thue|bhxh|bao hiem xa hoi|"
               r"ngan hang|vietcombank|vcb|techcombank|bidv|vietinbank|agribank|acb|sacombank|shb|tpbank|vpbank|mb ?bank|"
               r"evn|dien luc|buu dien|vnpost|vneid|dich vu cong|viettel|vinaphone|mobifone|nha mang|shopee|lazada|tiki|momo|zalopay)\b",
    },
    "moi_chao_loi_ich": {
        "ten": "Mồi chài lợi ích: trúng thưởng, quà tặng, việc nhẹ lương cao, lãi cao",
        "trong_so": 3,  # lời mời "trên trời rơi xuống" tự nó đã đáng cảnh giác (đủ mức Trung bình)
        "mau": r"\b(trung thuong|chuc mung ban|qua tang|qua tri an|tri an khach hang|nhan qua|phan thuong|"
               r"hoa hong|viec nhe|luong cao|cong tac vien|ctv|tang doanh so|doi tac|kiem tien|thu nhap|"
               r"loi nhuan|chot lai|cam ket|hoan von|bao lo|lai suat thap|vay (nhanh|online|khong can)|giai ngan|"
               r"doi diem|diem thuong)\b",
    },
}

# câu dặn dò thường có trong tin OTP / tin ngân hàng thật ("KHONG cung cap ma nay cho bat ky ai")
_SAFE_CONTEXT = re.compile(r"\b(khong|dung|ko|k) (duoc )?(cung cap|chia se|tiet lo|gui|dua)\b")
# động từ "đòi": đọc / gửi / nhập / cung cấp / xác nhận mã...
_REQUEST_VERB = re.compile(r"\b(doc|gui|nhap|cung cap|xac nhan|xac thuc|chia se|bao lai|dien|nhan tin)\b")
_SENTENCE_END = re.compile(r"[.!?;\n]|\b(?:nhung|tuy nhien|tuy vay)\b")

LEVELS = [(6, "Cao"), (3, "Trung bình"), (0, "Thấp")]
LINK_WEIGHT, LINK_RISKY_WEIGHT = 2, 3


def _sentence_at(plain: str, pos: int) -> str:
    start = max((m.end() for m in _SENTENCE_END.finditer(plain, 0, pos)), default=0)
    nxt = _SENTENCE_END.search(plain, pos)
    return plain[start:nxt.start() if nxt else len(plain)]


def _is_safe_credential_mention(plain: str, pos: int) -> bool:
    """Bỏ qua nhắc đến OTP/mật khẩu chỉ khi:
    - chính câu đó là câu dặn "không cung cấp…", hoặc
    - câu đó chỉ thông báo mã (không có động từ đòi) VÀ tin có câu dặn "không cung cấp…".
    Một câu "không cung cấp" không che được câu khác có động từ đòi, vd
    "Doc ma OTP cho nhan vien. Khong chia se cho nguoi khac" vẫn bị tính."""
    sent = _sentence_at(plain, pos)
    safe = _SAFE_CONTEXT.search(sent)
    if safe:
        # Một lời phủ định không phủ định yêu cầu xuất hiện sau đó trong cùng vế.
        start = max((m.end() for m in _SENTENCE_END.finditer(plain, 0, pos)), default=0)
        offset = pos - start
        before = sent[:offset]
        last_request = list(_REQUEST_VERB.finditer(before))
        return not last_request or last_request[-1].start() <= safe.end()
    return not _REQUEST_VERB.search(sent) and bool(_SAFE_CONTEXT.search(plain))


def _find(sig_key: str, plain: str) -> list[str]:
    hits = []
    for m in re.finditer(SIGNALS[sig_key]["mau"], plain):
        if sig_key == "doi_thong_tin_bao_mat" and _is_safe_credential_mention(plain, m.start()):
            continue
        w = m.group(0).strip()
        if w not in hits:
            hits.append(w)
    return hits


def score_message(text: str, url_checker=None) -> dict:
    """
    Trả về:
      muc_do      : "Thấp" / "Trung bình" / "Cao"
      diem        : tổng điểm (int)
      dau_hieu    : list[{ma, ten, trong_so, bang_chung}]
      links       : link tìm thấy (giữ nguyên dạng trong tin)
      url_ket_qua : kết quả url_checker cho từng link (nếu có)
    url_checker: hàm nhận URL trả dict có 'muc_do' (vd ml_url.predict.check_url).
    """
    plain = strip_accents(text)
    found, total = [], 0

    links = extract_links(text)
    url_results = []
    if links:
        risky = False
        for u in links:
            if url_checker is None:
                continue
            try:
                r = url_checker(u if re.match(r"^(hxxps?|https?)://", u, re.I) else "http://" + u)
                url_results.append({"link": u, **r})
                risky = risky or r.get("muc_do") == "Cao"
            except Exception:  # mô hình URL lỗi không được làm hỏng phần chấm tin nhắn
                url_results.append({"link": u, "loi": True})
        w = LINK_RISKY_WEIGHT if risky else LINK_WEIGHT
        found.append({"ma": "co_link", "trong_so": w,
                      "ten": "Có đường link" + (" bị mô hình URL đánh giá nguy cơ cao" if risky else ""),
                      "bang_chung": links})
        total += w

    for key, sig in SIGNALS.items():
        hits = _find(key, plain)
        if hits:
            found.append({"ma": key, "ten": sig["ten"], "trong_so": sig["trong_so"], "bang_chung": hits})
            total += sig["trong_so"]

    level = next(name for thr, name in LEVELS if total >= thr)
    # chỉ "mạo danh" mà không có yêu cầu/đe dọa/link nào -> không đủ để báo Trung bình
    keys = {d["ma"] for d in found}
    if keys <= {"mao_danh_to_chuc"}:
        level = "Thấp"
    return {"muc_do": level, "diem": total, "dau_hieu": found, "links": links, "url_ket_qua": url_results}


if __name__ == "__main__":
    import json
    import sys
    for t in sys.argv[1:] or ["Tai khoan cua quy khach bi tam khoa. Vui long xac minh tai vcb-xacminh[.]top trong 24h"]:
        print(json.dumps(score_message(t), ensure_ascii=False, indent=2))
