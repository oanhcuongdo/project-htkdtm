"""
Lõi xử lý offline dùng chung cho FastAPI Web App (TV5).

Nguyên tắc an toàn: ứng dụng CHỈ phân tích chuỗi ký tự offline và gọi mô hình ML/NLP.
Không gọi requests/socket/DNS, không mở URL đích và không định tuyến người dùng
tới trang nghi ngờ.
"""

from __future__ import annotations

import csv
import re
import sys
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

import pandas as pd

SRC_DIR = Path(__file__).resolve().parents[1]
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from nlp.manual_labels import GROUPS  # noqa: E402
from nlp.message_signals import extract_links  # noqa: E402


OFFICIAL_DOMAINS = {
    "gov.vn", "mps.gov.vn", "canhbao.khonggianmang.vn", "congan.gov.vn",
    "vietcombank.com.vn", "techcombank.com.vn", "bidv.com.vn",
    "vietinbank.vn", "agribank.com.vn", "mbbank.com.vn",
    "tpb.vn", "vpbank.com.vn", "vietnampost.vn", "vnpt.com.vn",
}

BLACKLIST_DOMAINS = {
    "verify-account.top", "vietcombank-xacminh.top",
    "xacnhantaikhoan.xyz", "otp-banking.click",
}

SUSPICIOUS_EXTENSIONS = {".tk", ".ml", ".ga", ".cf", ".gq", ".top", ".xyz", ".cfd", ".work"}

GROUP_LABEL_MAP = {name: desc for name, desc, _ in GROUPS.values()}
GROUP_CODES = {name: codes for name, _, codes in GROUPS.values()}

SAMPLE_MESSAGES = {
    "Giả danh Công an yêu cầu chuyển tiền xác minh": (
        "Alo tôi là cán bộ Cục Cảnh sát điều tra Bộ Công an. Số CCCD của anh/chị đang liên quan "
        "đến đường dây rửa tiền. Yêu cầu chuyển ngay 200 triệu đồng vào tài khoản tạm giữ để "
        "kiểm tra hoặc tải app Dịch vụ công tại hxxp://dichvucong-c06[.]top/app[.]apk."
    ),
    "Tin nhắn SMS giả mạo ngân hàng kèm link phishing": (
        "[Vietcombank] Tai khoan cua quy khach bi tam khoa do dang nhap bat thuong. "
        "Vui long xac minh ngay tai hxxps://vietcombank-xacminh[.]top/login de tranh mat tien."
    ),
    "Tuyển cộng tác viên việc nhẹ lương cao qua Telegram": (
        "Tuyển cộng tác viên xử lý đơn hàng Shopee tại nhà, hoa hồng 15-20% mỗi đơn, "
        "nhận tiền ngay sau 5 phút. Liên hệ Telegram @ctv_shopee_2026 để nhận nhiệm vụ."
    ),
    "Kêu gọi đầu tư sàn tiền ảo lợi nhuận cao": (
        "Tham gia nhóm VIP đầu tư Forex và tiền ảo cam kết lợi nhuận 35%/tháng, bao lỗ, "
        "rút vốn trong 30 giây qua sàn quốc tế."
    ),
}

RISK_TEXT = {
    "Cao": "Tin rất giống tin rác hoặc lừa đảo. Không bấm link, không cung cấp OTP/mật khẩu, không chuyển tiền.",
    "Trung bình": "Tin có dấu hiệu đáng ngờ. Hãy tự liên hệ tổ chức qua số/website chính thức để xác minh.",
    "Thấp": "Ít dấu hiệu rác hoặc lừa đảo được nhận diện, nhưng hệ thống vẫn có thể bỏ sót. Luôn cảnh giác với yêu cầu chuyển tiền.",
}

FEATURE_LABELS_VI = {
    "entropy_host": "Độ hỗn loạn tên miền (Entropy host)",
    "entropy_url": "Độ hỗn loạn toàn URL (Entropy URL)",
    "url_length": "Tổng độ dài URL",
    "host_length": "Độ dài tên miền (Host)",
    "path_length": "Độ dài đường dẫn (Path)",
    "special_char_ratio": "Tỷ lệ ký tự đặc biệt",
    "digit_ratio": "Tỷ lệ chữ số",
    "num_dots": "Số dấu chấm (.)",
    "num_hyphens": "Số dấu gạch ngang (-)",
    "host_hyphen_count": "Số dấu gạch ngang trong host",
    "subdomain_count": "Số cấp tên miền phụ (Subdomain)",
    "suspicious_keyword_count": "Số từ khóa nhạy cảm",
    "risky_tld": "Tên miền cấp cao rủi ro (TLD)",
    "has_ip_address": "Dùng địa chỉ IP trực tiếp",
    "is_shortened": "Dùng dịch vụ rút gọn link",
    "free_hosting": "Tên miền hosting miễn phí",
    "is_https": "Giao thức HTTPS",
    "num_slashes": "Số dấu gạch chéo (/)",
    "num_params": "Số tham số truy vấn",
    "query_length": "Độ dài chuỗi truy vấn (Query)",
    "num_underscores": "Số dấu gạch dưới (_)",
    "brand_not_in_domain": "Thương hiệu xuất hiện ngoài tên miền chính",
}


def normalize_text_url(value: str) -> str:
    """Chuyển URL defanged sang chuỗi text thuần để phân tích (không truy cập mạng)."""
    result = (value or "").strip()
    result = result.replace("[.]", ".").replace("(.)", ".").replace("[:]", ":")
    if result.lower().startswith("hxxp"):
        result = "http" + result[4:]
    if "://" not in result:
        result = "http://" + result
    return result


def defang_text_url(value: str) -> str:
    """Luôn che URL (hxxp, [.]) để hiển thị an toàn, tuyệt đối không tạo liên kết bấm được."""
    raw = normalize_text_url(value)
    if raw.lower().startswith("https://"):
        defanged = "hxxps://" + raw[8:]
    elif raw.lower().startswith("http://"):
        defanged = "hxxp://" + raw[7:]
    else:
        defanged = raw
    defanged = re.sub(
        r"https?://",
        lambda m: "hxxps://" if m.group(0).lower() == "https://" else "hxxp://",
        defanged,
        flags=re.IGNORECASE,
    )
    return defanged.replace(".", "[.]")


def defang_display_text(value: str) -> str:
    """Che các địa chỉ có thể xuất hiện trong bằng chứng hoặc lý do điều chỉnh."""
    value = re.sub(
        r"https?://",
        lambda m: "hxxps://" if m.group(0).lower() == "https://" else "hxxp://",
        str(value),
        flags=re.IGNORECASE,
    )
    return re.sub(r"(?<=[a-zA-Z0-9])\.(?=[a-zA-Z0-9])", "[.]", value)


def get_hostname(value: str) -> str:
    try:
        host = urlsplit(normalize_text_url(value)).hostname or ""
        return host.lower().strip(".")
    except (TypeError, ValueError):
        return ""


def get_root_domain(host: str) -> str:
    parts = [part for part in host.split(".") if part]
    if len(parts) >= 2:
        return ".".join(parts[-2:])
    return host


def extract_urls_from_text(text: str) -> list[str]:
    """Tách URL từ văn bản thuần offline: có hoặc không có tiền tố http/hxxp, kể cả dạng [.]."""
    return extract_links(text or "")


def build_lexical_evidence(value: str, ml_result: dict | None) -> list[str]:
    """Tổng hợp bằng chứng kỹ thuật (Lexical Evidence) dễ hiểu từ mô hình và phân tích chuỗi."""
    evidence = list(ml_result.get("bang_chung", [])) if ml_result else []
    features = ml_result.get("dac_trung", {}) if ml_result else {}
    normalized = normalize_text_url(value)
    host = get_hostname(value)
    lowered = normalized.lower()

    extra_keywords = [
        "xac-minh", "xacminh", "xac-thuc", "xacthuc", "dang-nhap", "dangnhap",
        "tai-khoan", "taikhoan", "login", "verify", "otp", "banking", "secure",
    ]
    matched_kw = [kw for kw in extra_keywords if kw in lowered]
    if matched_kw and not any("từ khóa" in item.lower() for item in evidence):
        evidence.append(f"Chứa từ khóa nhạy cảm thường gặp trong trang giả mạo: {', '.join(matched_kw)}")

    url_len = features.get("url_length", len(normalized))
    if url_len >= 60 and not any("dài" in item.lower() for item in evidence):
        evidence.append(f"Độ dài URL khá lớn ({url_len} ký tự)")

    entropy_host = features.get("entropy_host")
    if entropy_host is not None and entropy_host >= 3.5 and not any("entropy" in item.lower() for item in evidence):
        evidence.append(f"Độ hỗn loạn chuỗi tên miền (Entropy host) ở mức cần chú ý: {entropy_host:.2f}")

    subdomain_count = features.get("subdomain_count", 0)
    if subdomain_count >= 2 and not any("tên miền phụ" in item.lower() for item in evidence):
        evidence.append(f"Cấu trúc có nhiều cấp tên miền phụ ({subdomain_count} subdomain) trên host `{host}`")

    return evidence


def format_display_probability(ml_score: float) -> float:
    """Giới hạn xác suất hiển thị trong khoảng [0.1, 99.9]% để không khẳng định tuyệt đối 0% hay 100%."""
    pct = round(float(ml_score) * 100, 1)
    return min(max(pct, 0.1), 99.9)


def get_suspicion_summary(ml_score: float | None, rule: dict) -> tuple[str, str, str]:
    """Trả về (tiêu đề mức độ nghi ngờ, nhãn cảnh báo, mức độ màu: error/warning/info)."""
    if ml_score is None:
        return (
            f"Chưa có điểm ML (Luật danh sách: {rule['label']})",
            "Nghi ngờ / Cần kiểm tra thêm",
            "warning",
        )

    pct = format_display_probability(ml_score)
    pct_text = f"{pct:.1f}".rstrip("0").rstrip(".")
    if ml_score >= 0.7:
        return (
            f"Mức độ nghi ngờ cao – {pct_text}%",
            "Nghi ngờ / Cần kiểm tra thêm (Tuyệt đối không tự ý đăng nhập hay nhập OTP)",
            "error",
        )
    if ml_score >= 0.3:
        return (
            f"Mức độ nghi ngờ trung bình – {pct_text}%",
            "Nghi ngờ / Cần kiểm tra thêm",
            "warning",
        )
    return (
        f"Mức độ nghi ngờ thấp – {pct_text}%",
        "Nghi ngờ / Cần kiểm tra thêm (Vẫn cần đối chiếu kênh chính thức, không khẳng định an toàn 100%)",
        "info",
    )


@lru_cache(maxsize=1)
def load_whitelist_domains() -> frozenset[str]:
    """Nạp tập tên miền lành tính (Whitelist) từ TV3 (url_vn_benign_eval.csv) + danh sách chính thống."""
    domains = set(OFFICIAL_DOMAINS)
    csv_path = SRC_DIR / "data" / "ml_url" / "url_vn_benign_eval.csv"
    if csv_path.exists():
        with csv_path.open("r", encoding="utf-8", errors="ignore") as f:
            for row in csv.DictReader(f):
                reg = (row.get("reg_domain") or "").strip().lower().strip(".")
                if reg:
                    domains.add(reg)
    return frozenset(domains)


@lru_cache(maxsize=1)
def load_blacklist_data() -> tuple[frozenset[str], frozenset[str]]:
    """Nạp tập danh sách đen (Blacklist) từ dữ liệu PhishTank của TV1 (url_dataset.csv)."""
    hosts = set(BLACKLIST_DOMAINS)
    urls = set()
    csv_path = SRC_DIR / "data" / "processed" / "url_dataset.csv"
    if csv_path.exists():
        with csv_path.open("r", encoding="utf-8", errors="ignore") as f:
            for row in csv.DictReader(f):
                if str(row.get("ground_truth_label", "")).strip() != "1":
                    continue
                domain = (row.get("domain") or "").strip().lower().strip(".")
                if domain:
                    hosts.add(domain)
                raw_defanged = (row.get("raw_url_defanged") or "").strip()
                if raw_defanged:
                    urls.add(normalize_text_url(raw_defanged).lower())
    return frozenset(hosts), frozenset(urls)


@lru_cache(maxsize=1)
def load_feature_importance() -> dict[str, float]:
    """Nạp bảng độ quan trọng đặc trưng (Feature Importance) từ báo cáo mô hình TV3."""
    importance: dict[str, float] = {}
    csv_path = SRC_DIR / "reports" / "ml_url" / "do_quan_trong_dac_trung.csv"
    if csv_path.exists():
        with csv_path.open("r", encoding="utf-8", errors="ignore") as f:
            reader = csv.reader(f)
            next(reader, None)
            for row in reader:
                if len(row) >= 2 and row[0].strip():
                    try:
                        importance[row[0].strip()] = float(row[1])
                    except ValueError:
                        continue
    return dict(sorted(importance.items(), key=lambda item: item[1], reverse=True))


def build_feature_importance_rows(ml_result: dict | None, top_n: int = 8) -> list[dict]:
    """Đối chiếu giá trị đặc trưng của URL với độ quan trọng của mô hình TV3."""
    if not ml_result:
        return []
    features = ml_result.get("dac_trung", {})
    importance = load_feature_importance()
    if not importance:
        return []

    rows = []
    for feat_name, imp_score in importance.items():
        if feat_name not in features:
            continue
        val = features[feat_name]
        if imp_score <= 0 and not val:
            continue
        rows.append({
            "Đặc trưng": FEATURE_LABELS_VI.get(feat_name, feat_name),
            "Mã đặc trưng": feat_name,
            "Giá trị trên URL": val,
            "Độ quan trọng (TV3)": int(imp_score) if imp_score.is_integer() else round(imp_score, 2),
        })
        if len(rows) >= top_n:
            break
    return rows


def build_xai_contributions(value: str, ml_result: dict | None, top_n: int = 6) -> list[dict]:
    """Tính tỷ lệ đóng góp trực quan (%) của từng đặc trưng bất thường trên URL (Explainable AI)."""
    if not ml_result:
        return []
    features = ml_result.get("dac_trung", {})
    importance = load_feature_importance()
    normalized = normalize_text_url(value).lower()

    extra_kw_hits = sum(
        1 for kw in ("xac-minh", "xac-thuc", "dang-nhap", "tai-khoan", "login", "verify", "otp", "banking")
        if kw in normalized
    )
    kw_count = max(int(features.get("suspicious_keyword_count", 0)), extra_kw_hits)

    candidates: list[tuple[str, str, str, float]] = []

    def add_if(cond: bool, feat: str, label: str, val_str: str, base_weight: float) -> None:
        if cond:
            imp = max(importance.get(feat, 100.0), 120.0)
            candidates.append((feat, label, val_str, base_weight * (imp ** 0.35)))

    url_len = int(features.get("url_length", len(normalized)))
    add_if(url_len >= 50, "url_length", "Độ dài URL vượt ngưỡng", f"{url_len} ký tự", min(url_len / 45.0, 2.5))
    add_if(kw_count >= 1, "suspicious_keyword_count", "Từ khóa nhạy cảm", f"{kw_count} từ khóa", 1.8 + 0.3 * kw_count)
    add_if(bool(features.get("risky_tld")), "risky_tld", "TLD rủi ro cao", "Có (TLD cảnh giác)", 1.9)
    add_if(bool(features.get("brand_not_in_domain")), "brand_not_in_domain", "Giả mạo thương hiệu ngoài domain", "Phát hiện", 2.0)

    ent_host = float(features.get("entropy_host", 0.0))
    add_if(ent_host >= 3.2, "entropy_host", "Độ hỗn loạn tên miền (Entropy)", f"{ent_host:.2f}", ent_host / 2.2)

    sub_cnt = int(features.get("subdomain_count", 0))
    add_if(sub_cnt >= 2, "subdomain_count", "Nhiều cấp tên miền phụ", f"{sub_cnt} subdomain", 1.2 + 0.25 * sub_cnt)

    add_if(bool(features.get("has_ip_address")), "has_ip_address", "Dùng địa chỉ IP trực tiếp", "Có", 2.2)
    add_if(bool(features.get("is_shortened")), "is_shortened", "Link rút gọn che địa chỉ", "Có", 1.9)
    add_if(bool(features.get("free_hosting")), "free_hosting", "Dịch vụ hosting miễn phí", "Có", 1.5)
    add_if(int(features.get("host_hyphen_count", 0)) >= 2, "host_hyphen_count", "Nhiều dấu gạch ngang ở host", f"{features.get('host_hyphen_count')} dấu -", 1.3)
    add_if(float(features.get("special_char_ratio", 0.0)) >= 0.16, "special_char_ratio", "Tỷ lệ ký tự đặc biệt cao", f"{float(features.get('special_char_ratio', 0.0)):.2f}", 1.4)

    if not candidates:
        return []

    candidates.sort(key=lambda item: item[3], reverse=True)
    top_items = candidates[:top_n]
    total_raw = sum(item[3] for item in top_items) or 1.0

    result = []
    running = 0.0
    for idx, (feat, label, val_str, raw_w) in enumerate(top_items):
        if idx == len(top_items) - 1:
            pct = round(max(0.0, 100.0 - running), 1)
        else:
            pct = round((raw_w / total_raw) * 100.0, 1)
            running += pct
        result.append({
            "feature": feat,
            "label": label,
            "value": val_str,
            "contribution_pct": pct,
        })
    return result


def rule_evaluate(value: str) -> dict:
    """Lớp 1 (Rule-based): Kiểm tra danh sách đen (PhishTank TV1) và danh sách trắng (TV3) hoàn toàn offline."""
    normalized = normalize_text_url(value).lower()
    host = get_hostname(normalized)
    root = get_root_domain(host)
    whitelist_domains = load_whitelist_domains()
    blacklist_hosts, blacklist_urls = load_blacklist_data()

    if normalized in blacklist_urls or host in blacklist_hosts or root in BLACKLIST_DOMAINS:
        return {
            "status": "DENY",
            "label": "Danh sách đen (PhishTank / Nội bộ)",
            "score": 1.0,
            "reason": "URL hoặc tên miền khớp dữ liệu PhishTank (TV1) / danh sách đen nội bộ.",
            "whitelist_size": len(whitelist_domains),
            "blacklist_size": len(blacklist_hosts),
        }

    if any(host == domain or host.endswith("." + domain) for domain in whitelist_domains):
        return {
            "status": "ALLOW",
            "label": "Danh sách trắng (Chính thống / TV3)",
            "score": 0.0,
            "reason": "Tên miền khớp danh sách tham khảo chính thống / TV3; điều này không đảm bảo đường dẫn hoặc nội dung an toàn.",
            "whitelist_size": len(whitelist_domains),
            "blacklist_size": len(blacklist_hosts),
        }

    if any(host.endswith(ext) for ext in SUSPICIOUS_EXTENSIONS):
        return {
            "status": "WARN",
            "label": "Cần kiểm tra (TLD rủi ro)",
            "score": 0.65,
            "reason": "Tên miền sử dụng phần mở rộng (TLD) có mức cảnh giác cao.",
            "whitelist_size": len(whitelist_domains),
            "blacklist_size": len(blacklist_hosts),
        }

    return {
        "status": "UNKNOWN",
        "label": "Chưa có trong danh sách",
        "score": 0.5,
        "reason": "Không khớp Blacklist (TV1) hay Whitelist (TV3); dựa vào mô hình ML Lớp 2 để đánh giá.",
        "whitelist_size": len(whitelist_domains),
        "blacklist_size": len(blacklist_hosts),
    }


@lru_cache(maxsize=2)
def load_alert_articles(csv_path_str: str) -> pd.DataFrame:
    """Nạp và chuẩn hóa dữ liệu kho bản tin cảnh báo."""
    df = pd.read_csv(csv_path_str)
    df["publish_dt"] = pd.to_datetime(df["publish_date_ict"], errors="coerce")
    df["month_year"] = df["publish_dt"].dt.strftime("%Y-%m").fillna("Không rõ")
    df["pred_to_chuc_bi_gia_mao"] = df["pred_to_chuc_bi_gia_mao"].fillna("")
    df["pred_kenh_lien_lac"] = df["pred_kenh_lien_lac"].fillna("")
    df["nhom_mo_ta"] = df["pred_nhom_thu_doan"].map(GROUP_LABEL_MAP).fillna(df["pred_nhom_thu_doan"])
    return df
