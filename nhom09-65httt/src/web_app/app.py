"""
Web App tra cứu URL phishing, phân tích tin nhắn/bài viết NLP và kho bản tin cảnh báo.

Nguyên tắc an toàn: ứng dụng CHỈ phân tích chuỗi ký tự offline và gọi mô hình ML/NLP.
Không gọi requests/socket/DNS, không mở URL đích và không định tuyến người dùng
tới trang nghi ngờ.
"""

from __future__ import annotations

import csv
import re
import sys
from functools import lru_cache
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

import pandas as pd
import streamlit as st

SRC_DIR = Path(__file__).resolve().parents[1]
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ml_url.link_an import check_url_day_du as check_url  # noqa: E402
from ml_url.mo_xe import mo_xe_url  # noqa: E402
from web_app.message_samples import load_collected_samples  # noqa: E402
# pyrefly: ignore[missing-import]
from nlp.manual_labels import GROUPS  # noqa: E402
# pyrefly: ignore[missing-import]
from nlp.predict import classify_article  # noqa: E402
from nlp.explain import explain_article  # noqa: E402
# pyrefly: ignore[missing-import]
from nlp.message_signals import extract_links, score_message  # noqa: E402
# pyrefly: ignore[missing-import]
from nlp.message_model import combine_risk, predict_message  # noqa: E402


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
    "-- Chọn mẫu thử nhanh --": "",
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

FEATURE_LABELS_VI = {
    "entropy_host": "Độ hỗn loạn tên miền (Entropy host)",
    "entropy_url": "Độ hỗn loạn toàn URL (Entropy URL)",
    "special_char_ratio": "Tỷ lệ ký tự đặc biệt",
    "url_length": "Độ dài URL",
    "path_length": "Độ dài đường dẫn (Path)",
    "host_length": "Độ dài tên miền (Host)",
    "longest_token": "Độ dài từ khóa dài nhất",
    "digit_ratio": "Tỷ lệ chữ số",
    "subdomain_count": "Số cấp tên miền phụ (Subdomain)",
    "num_hyphens": "Số dấu gạch ngang (-)",
    "num_dots": "Số dấu chấm (.)",
    "host_digit_count": "Số chữ số trong tên miền",
    "has_www": "Có tiền tố www",
    "num_slashes": "Số dấu gạch chéo (/)",
    "free_hosting": "Dùng hosting miễn phí",
    "host_hyphen_count": "Số dấu gạch ngang trong tên miền",
    "path_depth": "Độ sâu đường dẫn",
    "num_digits": "Tổng số chữ số",
    "suspicious_keyword_count": "Số từ khóa nhạy cảm",
    "risky_tld": "Đuôi tên miền (TLD) rủi ro cao",
    "has_file_ext": "Có đuôi tệp thực thi/web (.php, .html...)",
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
    defanged = re.sub(r"https?://", lambda m: "hxxps://" if m.group(0).lower() == "https://" else "hxxp://", defanged, flags=re.IGNORECASE)
    return defanged.replace(".", "[.]")


def defang_display_text(value: str) -> str:
    """Che các địa chỉ có thể xuất hiện trong bằng chứng hoặc lý do điều chỉnh."""
    value = re.sub(r"https?://", lambda m: "hxxps://" if m.group(0).lower() == "https://" else "hxxp://", str(value), flags=re.IGNORECASE)
    return re.sub(r"(?<=[a-zA-Z0-9])\.(?=[a-zA-Z0-9])", "[.]", value)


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


def get_suspicion_summary(ml_score: float | None, rule: dict) -> tuple[str, str, str]:
    """Trả về (tiêu đề mức độ nghi ngờ, nhãn cảnh báo, mức độ màu: error/warning/info)."""
    if ml_score is None:
        return (
            f"Chưa có điểm ML (Luật danh sách: {rule['label']})",
            "Nghi ngờ / Cần kiểm tra thêm",
            "warning",
        )

    pct = round(ml_score * 100)
    if ml_score >= 0.7:
        return (
            f"Mức độ nghi ngờ cao – {pct}%",
            "Nghi ngờ / Cần kiểm tra thêm (Tuyệt đối không tự ý đăng nhập hay nhập OTP)",
            "error",
        )
    if ml_score >= 0.3:
        return (
            f"Mức độ nghi ngờ trung bình – {pct}%",
            "Nghi ngờ / Cần kiểm tra thêm",
            "warning",
        )
    return (
        f"Mức độ nghi ngờ thấp – {pct}%",
        "Nghi ngờ / Cần kiểm tra thêm (Vẫn cần đối chiếu kênh chính thức, không khẳng định an toàn 100%)",
        "info",
    )


def get_hostname(value: str) -> str:
    try:
        host = urlsplit(normalize_text_url(value)).hostname or ""
        return host.lower().strip(".")
    except (TypeError, ValueError):  # pragma: no cover
        return ""


def get_root_domain(host: str) -> str:
    parts = [part for part in host.split(".") if part]
    if len(parts) >= 2:
        return ".".join(parts[-2:])
    return host


def extract_urls_from_text(text: str) -> list[str]:
    """Tách URL từ văn bản thuần offline: có hoặc không có tiền tố http/hxxp, kể cả dạng [.]."""
    return extract_links(text or "")


def render_message_urls(st_module, text: str) -> None:
    """Phân tích URL độc lập với kết quả mô hình phân loại nội dung."""
    urls = extract_urls_from_text(text)
    st_module.markdown("#### Liên kết phát hiện trong nội dung (Quét ML offline)")
    if not urls:
        st_module.write("Không phát hiện đường link trong nội dung.")
        return
    for url in urls:
        rule = rule_evaluate(url)
        try:
            result = check_url(url)
            st_module.info(
                f"URL (đã che): `{defang_text_url(result['url_hien_thi'])}` | "
                f"Luật: **{rule['label']}** | Mức ML: **{result['muc_do']}** ({result['diem_nghi_ngo']:.2%})"
            )
            if result["bang_chung"]:
                st_module.caption("Bằng chứng: " + "; ".join(defang_display_text(x) for x in result["bang_chung"]))
            if result.get("link_an"):
                st_module.warning("URL chứa link ẩn tới tên miền khác; hãy kiểm tra trước khi truy cập.")
            for adjustment in result.get("dieu_chinh", []):
                st_module.caption(defang_display_text(adjustment))
        except Exception:
            st_module.warning("Không thể phân tích một URL; hãy kiểm tra định dạng và mô hình URL.")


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
            next(reader, None)  # bỏ header (,0)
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
        # Ưu tiên hiển thị các đặc trưng có giá trị khác 0 hoặc thuộc nhóm độ quan trọng cao nhất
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

    # Đếm cả từ khóa nhạy cảm có dấu gạch ngang như xac-minh, xac-thuc...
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

    # Chuẩn hóa tổng đóng góp về 100% (làm tròn 1 chữ số thập phân)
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


def inject_custom_css(st_module) -> None:
    """Áp dụng giao diện hiện đại, rõ ràng và thân thiện cho toàn bộ Web App."""
    st_module.markdown(
        """
        <style>
        /* Tổng thể nền và khoảng cách */
        .stApp {
            background-color: #f8fafc;
        }
        .block-container {
            padding-top: 1.6rem;
            padding-bottom: 2.5rem;
            max-width: 1200px;
        }

        /* Sidebar tối hiện đại */
        section[data-testid="stSidebar"] {
            background: linear-gradient(180deg, #0f172a 0%, #1e293b 100%);
            color: #f8fafc;
        }
        section[data-testid="stSidebar"] * {
            color: #e2e8f0;
        }
        section[data-testid="stSidebar"] .stRadio > label {
            font-weight: 700;
            font-size: 0.85rem;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: #94a3b8 !important;
            margin-bottom: 0.35rem;
        }
        section[data-testid="stSidebar"] div[role="radiogroup"] > label {
            background: rgba(255, 255, 255, 0.04);
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 10px;
            padding: 0.55rem 0.75rem;
            margin-bottom: 0.4rem;
            transition: all 0.15s ease;
        }
        section[data-testid="stSidebar"] div[role="radiogroup"] > label:hover {
            background: rgba(59, 130, 246, 0.18);
            border-color: rgba(96, 165, 250, 0.45);
        }

        /* Hero Header Banner */
        .hero-banner {
            background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 60%, #1d4ed8 100%);
            color: #ffffff;
            padding: 1.35rem 1.6rem;
            border-radius: 14px;
            margin-bottom: 1.1rem;
            box-shadow: 0 8px 24px rgba(15, 23, 42, 0.12);
            border: 1px solid rgba(255, 255, 255, 0.12);
        }
        .hero-banner h1 {
            margin: 0;
            font-size: 1.65rem;
            font-weight: 700;
            color: #ffffff;
            letter-spacing: -0.01em;
        }
        .hero-banner p {
            margin: 0.35rem 0 0 0;
            font-size: 0.95rem;
            color: #dbeafe;
        }

        /* KPI Metric Cards */
        div[data-testid="stMetric"] {
            background-color: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 12px;
            padding: 0.85rem 1rem;
            box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
        }
        div[data-testid="stMetric"] label {
            color: #64748b;
            font-size: 0.82rem;
            font-weight: 600;
        }
        div[data-testid="stMetric"] div[data-testid="stMetricValue"] {
            color: #0f172a;
            font-size: 1.35rem;
            font-weight: 700;
        }

        /* Khung viền container */
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background-color: #ffffff;
            border-radius: 12px;
            border-color: #e2e8f0 !important;
            box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
        }

        /* Nút bấm chính */
        .stButton > button[kind="primary"] {
            background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%);
            border: none;
            border-radius: 10px;
            padding: 0.5rem 1.25rem;
            font-weight: 600;
            box-shadow: 0 4px 10px rgba(37, 99, 235, 0.25);
        }
        .stButton > button[kind="primary"]:hover {
            background: linear-gradient(135deg, #1d4ed8 0%, #1e40af 100%);
        }

        /* Sidebar badge */
        .sidebar-brand {
            padding: 0.75rem 0.85rem;
            background: rgba(37, 99, 235, 0.18);
            border: 1px solid rgba(96, 165, 250, 0.35);
            border-radius: 12px;
            margin-bottom: 1rem;
        }
        .sidebar-brand-title {
            font-size: 1.02rem;
            font-weight: 700;
            color: #ffffff !important;
            margin: 0;
        }
        .sidebar-brand-sub {
            font-size: 0.78rem;
            color: #93c5fd !important;
            margin: 0.2rem 0 0 0;
        }
        .safety-pill {
            margin-top: 1.2rem;
            padding: 0.65rem 0.8rem;
            background: rgba(16, 185, 129, 0.14);
            border: 1px solid rgba(52, 211, 153, 0.35);
            border-radius: 10px;
            font-size: 0.78rem;
            color: #a7f3d0 !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_hero(st_module, title: str, subtitle: str) -> None:
    st_module.markdown(
        f"""
        <div class="hero-banner">
            <h1>{title}</h1>
            <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_url_check(st_module) -> None:
    render_hero(
        st_module,
        "🛡️ Tra cứu mức độ nghi ngờ URL",
        "Phân tích chuỗi ký tự hoàn toàn offline • Kết hợp Rule-based (Whitelist/Blacklist) & Mô hình ML (TV3)",
    )

    with st_module.container(border=True):
        st_module.warning(
            "Không nhập thông tin mật khẩu/OTP. Kết quả dưới đây chỉ là **mức nghi ngờ ước tính**, "
            "không phải khẳng định chắc chắn URL an toàn 100% hay lừa đảo."
        )

        value = st_module.text_input(
            "Nhập URL nghi ngờ (hỗ trợ cả URL thường hoặc dạng đã che hxxps://...[.]...)",
            placeholder="Ví dụ: hxxps://vietcombank[.]xac-minh[.]top/login",
        )

        col1, col2 = st_module.columns([1.3, 3.7])
        with col1:
            analyze = st_module.button("🔎 Phân tích offline", type="primary", width="stretch")
        with col2:
            st_module.caption("🔒 URL đầu vào luôn được che (defang) khi hiển thị, tuyệt đối không tạo liên kết bấm được.")

    if analyze:
        if not value or len(value.strip()) < 4:
            st_module.error("Vui lòng nhập chuỗi URL hợp lệ để phân tích.")
            return

        normalized_input = normalize_text_url(value)
        defanged_display = defang_text_url(value)
        rule = rule_evaluate(normalized_input)
        try:
            ml_result = check_url(normalized_input)
            ml_score = ml_result["diem_nghi_ngo"]
        except Exception as exc:
            ml_result = None
            ml_score = None
            st_module.error(f"Không thể tải mô hình ML: {exc}")

        st_module.markdown("### 📋 Kết quả phân tích offline")
        st_module.caption("URL đã được che (defang) để hiển thị an toàn, không thể bấm trực tiếp:")
        st_module.code(defanged_display, language="text")

        # Nhóm 1: Mức độ nghi ngờ (Probability Score)
        with st_module.container(border=True):
            st_module.markdown("#### 1. Mức độ nghi ngờ (Probability Score)")
            summary_title, warning_label, severity = get_suspicion_summary(ml_score, rule)
            if severity == "error":
                st_module.error(f"**{summary_title}** — Nhãn: **{warning_label}**")
            elif severity == "warning":
                st_module.warning(f"**{summary_title}** — Nhãn: **{warning_label}**")
            else:
                st_module.info(f"**{summary_title}** — Nhãn: **{warning_label}**")

            kpi1, kpi2, kpi3 = st_module.columns(3)
            kpi1.metric("Lớp 1 – Luật danh sách", rule["label"])
            kpi2.metric("Lớp 2 – Mức ML", ml_result["muc_do"] if ml_result else "Không khả dụng")
            kpi3.metric("Điểm nghi ngờ", f"{ml_score:.1%}" if ml_score is not None else "N/A")

            if ml_score is not None:
                st_module.progress(min(max(ml_score, 0.0), 1.0))

            st_module.caption(
                f"Lớp 1 (Rule-based – đối chiếu {rule.get('whitelist_size', 0):,} miền Whitelist TV3 & "
                f"{rule.get('blacklist_size', 0):,} miền Blacklist PhishTank TV1): {rule['reason']}"
            )

            for adjustment in (ml_result or {}).get("dieu_chinh", []):
                st_module.caption(defang_display_text(adjustment))

        try:
            anatomy = mo_xe_url(value)
        except Exception:
            anatomy = None
        if anatomy:
            with st_module.container(border=True):
                st_module.markdown("#### Đọc link này thế nào?")
                colors = {
                    "giao_thuc": "#475569", "tai_khoan": "#be123c",
                    "ten_mien_phu": "#7c3aed", "ten_mien_that": "#075985",
                    "cong": "#9a3412", "duong_dan": "#166534",
                    "tham_so": "#a16207", "neo": "#9d174d",
                }
                spans = []
                for part in anatomy["phan"]:
                    color = "#be123c" if part["dang_chu_y"] else colors.get(part["loai"], "#334155")
                    emphasis = "font-weight:800;background:#e0f2fe;" if part["loai"] == "ten_mien_that" else ""
                    warning = "⚠️" if part["dang_chu_y"] else ""
                    spans.append(f'<span style="color:{color};{emphasis}">{warning}{escape(str(part["chu"]))}</span>')
                st_module.markdown(
                    '<div style="overflow-wrap:anywhere;word-break:break-all;font-family:monospace;font-size:1.05rem">'
                    + "".join(spans) + "</div>", unsafe_allow_html=True,
                )
                st_module.caption("Tên miền thật")
                st_module.code(anatomy["ten_mien_that"], language="text")
                st_module.text(anatomy["ket_luan"])
                st_module.dataframe(pd.DataFrame([
                    {"Thành phần": part["ten"], "Nội dung": part["chu"], "Giải thích": part["giai_thich"]}
                    for part in anatomy["phan"]
                ]), hide_index=True, use_container_width=True)

        hidden_links = (ml_result or {}).get("link_an", [])
        if hidden_links:
            with st_module.container(border=True):
                st_module.markdown("#### Link ẩn bên trong URL")
                if rule.get("status") == "ALLOW" and any(link.get("muc_do") in {"Cao", "Cần kiểm tra"} for link in hidden_links):
                    st_module.warning("Tên miền bên ngoài quen thuộc, nhưng URL chứa link tới tên miền khác đáng ngờ.")
                for link in hidden_links:
                    st_module.code(defang_text_url(link["url_hien_thi"]), language="text")
                    st_module.write(f"Mức: {link['muc_do']} — Điểm nghi ngờ: {link['diem_nghi_ngo']:.1%}")
                    for evidence in link.get("bang_chung", []):
                        st_module.write("• " + defang_display_text(evidence))

        # Nhóm 2: Bằng chứng kỹ thuật (Lexical Evidence)
        with st_module.container(border=True):
            st_module.markdown("#### 2. Bằng chứng kỹ thuật (Lexical Evidence)")
            if hidden_links:
                st_module.caption("Biểu đồ giải thích áp dụng cho link bên ngoài; điểm cuối có thể được nâng theo link ẩn.")
            evidence = build_lexical_evidence(value, ml_result)
            if evidence:
                for item in evidence:
                    st_module.write("• " + defang_display_text(item))
            else:
                st_module.write("• Không phát hiện dấu hiệu lexical bất thường nổi bật trong chuỗi ký tự.")

            importance_rows = build_feature_importance_rows(ml_result, top_n=8)
            if importance_rows:
                st_module.caption("Độ quan trọng đặc trưng từ mô hình ML (Thành viên 3) đối chiếu trên URL này:")
                st_module.dataframe(importance_rows, width="stretch", hide_index=True)

        # Nhóm 3: Khuyến cáo hành động
        with st_module.container(border=True):
            st_module.markdown("#### 3. Khuyến cáo hành động")
            if ml_result:
                st_module.write(ml_result["khuyen_cao"])
            st_module.info(
                "🔎 **Hướng dẫn đối chiếu qua kênh chính thức:**\n"
                "- Tuyệt đối không đăng nhập, nhập mật khẩu, mã OTP hoặc thông tin thẻ từ liên kết lạ.\n"
                "- Tự mở trình duyệt và gõ trực tiếp địa chỉ website gốc của ngân hàng/tổ chức để kiểm tra.\n"
                "- Tra cứu cảnh báo lừa đảo chính thức tại cổng thông tin của Bộ Công an / Cục An toàn thông tin: "
                "`canhbao[.]khonggianmang[.]vn` hoặc `congan[.]gov[.]vn`."
            )
            st_module.caption("Nguồn mô hình: " + (ml_result.get("mo_hinh", "Không có") if ml_result else "Không có"))

        with st_module.expander("Chi tiết 33 đặc trưng lexical (chỉ để đối chiếu kỹ thuật)"):
            st_module.json(ml_result["dac_trung"] if ml_result else {})

    with st_module.expander("🧪 Bộ kiểm thử nghiệm thu Thành viên 5"):
        st_module.caption("Chỉ phân tích chuỗi; không mở hoặc gửi HTTP request tới URL.")
        benign_samples = [
            "https://www.gov.vn/",
            "https://vietcombank.com.vn/",
            "https://github.com/oanhcuongdo/project-htkdtm",
        ]
        suspicious_samples = [
            "hxxps://vietcombank-xacminh[.]top/login",
            "hxxp://xacnhan-taikhoan[.]xyz/verify",
            "http://192.168.1.100/otp-confirm",
        ]
        if st_module.button("Chạy bộ URL kiểm thử"):
            rows = []
            for group, urls in (("Lành tính", benign_samples), ("Nghi vấn", suspicious_samples)):
                for url in urls:
                    try:
                        result = check_url(url)
                        rows.append({
                            "Nhóm": group,
                            "URL hiển thị": result["url_hien_thi"],
                            "Điểm nghi ngờ": result["diem_nghi_ngo"],
                            "Mức ML": result["muc_do"],
                            "Kết quả": "ĐẠT",
                        })
                    except Exception as exc:
                        rows.append({"Nhóm": group, "URL hiển thị": url, "Điểm nghi ngờ": None,
                                     "Mức ML": "Lỗi", "Kết quả": f"CHƯA ĐẠT: {exc}"})
            st_module.dataframe(rows, width="stretch", hide_index=True)


RISK_STYLE = {"Cao": "error", "Trung bình": "warning", "Thấp": "success"}
RISK_TEXT = {
    "Cao": "Tin rất giống tin rác hoặc lừa đảo. Không bấm link, không cung cấp OTP/mật khẩu, không chuyển tiền.",
    "Trung bình": "Tin có dấu hiệu đáng ngờ. Hãy tự liên hệ tổ chức qua số/website chính thức để xác minh.",
    "Thấp": "Ít dấu hiệu rác hoặc lừa đảo được nhận diện, nhưng hệ thống vẫn có thể bỏ sót. Luôn cảnh giác với yêu cầu chuyển tiền.",
}


def render_signal_result(st_module, signals: dict, model_res=None) -> None:
    """Hiển thị mức nguy cơ, điểm mô hình tin nhắn và từng dấu hiệu tìm thấy."""
    st_module.subheader("Mức nguy cơ của tin nhắn")
    level = signals["muc_do"]
    getattr(st_module, RISK_STYLE[level])(f"**Nguy cơ: {level}**. {RISK_TEXT[level]}")
    if model_res is not None:
        c1, c2 = st_module.columns(2)
        c1.metric("Mô hình: khả năng là tin rác hoặc nghi ngờ lừa đảo", f"{model_res['diem']:.0%}")
        c2.metric("Điểm dấu hiệu", signals["diem"])
        st_module.caption("Mô hình phát hiện **tin rác hoặc nghi ngờ lừa đảo** (dữ liệu học gộp quảng cáo rác với lừa đảo, "
                          "nên mô hình không phân biệt được hai loại này). Học từ 250 tin của bộ vietnamese_sms_dataset "
                          "(CC BY 4.0, Trần Nguyễn Thái Tuấn và cộng sự; nhãn do tác giả bộ dữ liệu gán) và 90 tin do AI soạn "
                          "để bù tin nhắn cá nhân. Chưa được kiểm tra đầy đủ trên tin nhắn cá nhân thật; "
                          "các chỉ số cũ cần được tính lại sau khi thay đổi quy tắc cảnh báo.")
    if signals["dau_hieu"]:
        rows = [{"Dấu hiệu": d["ten"], "Trọng số": d["trong_so"],
                 "Tìm thấy": ", ".join(d["bang_chung"][:5])} for d in signals["dau_hieu"]]
        st_module.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
    else:
        st_module.write("Không tìm thấy dấu hiệu nào trong danh sách.")
    st_module.caption("Bộ chấm dựa trên dấu hiệu cảnh báo phổ biến (không phải mô hình học máy); "
                      "ngưỡng: ≥6 điểm = Cao, 3–5 = Trung bình.")


def render_message_analysis(st_module) -> None:
    render_hero(
        st_module,
        "💬 Phân tích tin nhắn & nội dung nghi ngờ (NLP)",
        "Phân loại nhóm thủ đoạn, trích xuất thực thể giả mạo / kênh liên lạc và quét offline URL trong tin nhắn",
    )

    st_module.warning(
        "Kết quả phân loại chỉ mang tính hỗ trợ nhận diện rủi ro từ mô hình NLP, không thay thế "
        "kết luận điều tra chính thức. Tuyệt đối không cung cấp mã OTP hoặc chuyển tiền."
    )
    st_module.caption("Quy trình: (1) chấm dấu hiệu lừa đảo của tin nhắn, (2) quét link bằng mô hình URL, "
                      "(3) nếu có dấu hiệu, gợi ý nhóm thủ đoạn bằng mô hình học từ 247 bài báo. "
                      "Chất lượng trên tin nhắn thực tế chưa được đánh giá đầy đủ.")

    sample_sources = {
        "Mẫu thử nhanh": [
            {"id": title, "title": title, "text": content, "source": "Mẫu minh họa viết sẵn"}
            for title, content in SAMPLE_MESSAGES.items() if content
        ],
        **load_collected_samples(SRC_DIR),
    }
    source_name = st_module.selectbox("Nguồn mẫu nội dung", list(sample_sources))
    samples = sample_sources[source_name]
    selected_index = st_module.selectbox(
        "Chọn mẫu để điền nội dung (tùy chọn)",
        [None, *range(len(samples))],
        format_func=lambda index: "-- Tự nhập nội dung --" if index is None else (
            f"{index + 1}. {samples[index]['title']}"
        ),
        key="message_sample_selection_" + source_name,
    )
    selected = samples[selected_index] if selected_index is not None else None
    selection = (source_name, selected_index)
    if st_module.session_state.get("message_sample_active") != selection:
        st_module.session_state["message_analysis_text"] = selected["text"] if selected else ""
        st_module.session_state["message_sample_active"] = selection
    text_input = st_module.text_area(
        "Dán nội dung tin nhắn SMS / Zalo / Email hoặc đoạn bài viết cần phân tích",
        key="message_analysis_text",
        height=150,
        placeholder="Ví dụ: Nhận cuộc gọi tự xưng công an thông báo liên quan vụ án rửa tiền...",
    )

    analyze_msg = st_module.button("🧠 Phân tích nội dung", type="primary")
    if analyze_msg:
        if not text_input or len(text_input.strip()) < 10:
            st_module.error("Vui lòng nhập nội dung tối thiểu 10 ký tự để mô hình NLP phân tích.")
            return

        # (1) Tin này có dấu hiệu lừa đảo không? -> bộ chấm dấu hiệu (giải thích được)
        signals = score_message(text_input, url_checker=check_url)
        try:
            model_res = predict_message(text_input)
        except Exception as exc:  # mô hình lỗi thì vẫn còn bộ chấm dấu hiệu
            st_module.warning(f"Không chạy được mô hình tin nhắn: {exc}")
            model_res = None
        signals["muc_do"] = combine_risk(signals["muc_do"], model_res)
        render_signal_result(st_module, signals, model_res)

        # (2) Link trong nội dung -> mô hình URL (độc lập)
        render_message_urls(st_module, text_input)

        # (3) Nếu có dấu hiệu thì thuộc nhóm thủ đoạn nào? -> mô hình học từ 247 bài báo
        try:
            nlp_res = classify_article(text_input, top_k=3)
        except Exception as exc:
            st_module.error(f"Không thể chạy mô hình NLP: {exc}")
            return

        if signals["muc_do"] == "Thấp":
            with st_module.expander("Nhóm thủ đoạn gần nhất theo mô hình bài báo (tham khảo, vì tin ít dấu hiệu)"):
                st_module.write(f"{nlp_res['nhom_thu_doan']} – {nlp_res['mo_ta']}")
                st_module.caption("Mô hình này luôn chọn một nhóm, kể cả với tin bình thường, nên không dùng để kết luận.")
            return

        st_module.subheader("Nhóm thủ đoạn gần nhất (mô hình học từ bài báo)")
        group, prob = nlp_res["nhom_thu_doan"], nlp_res["do_tin_cay"]
        if group == "KHONG_PHAI_LUA_DAO":
            # Bộ chấm đã thấy dấu hiệu nhưng mô hình bài báo (chưa từng học tin nhắn) chọn "không phải lừa đảo"
            # -> hiển thị nhóm lừa đảo có điểm cao nhất kế tiếp.
            alt = next(((g, p) for g, p in nlp_res["top_k"] if g != "KHONG_PHAI_LUA_DAO"), None)
            st_module.caption("Mô hình bài báo xếp tin này là 'không phải lừa đảo' vì chưa từng học từ tin nhắn; "
                              "bên dưới là nhóm lừa đảo gần nhất trong top 3.")
            if alt:
                group, prob = alt
        c1, c2, c3 = st_module.columns(3)
        c1.metric("Nhóm thủ đoạn", group)
        c2.metric("Điểm dự đoán NLP", f"{prob:.2%}")
        c3.metric("Mã kịch bản BCA", GROUP_CODES.get(group, "-"))

        st_module.caption("Điểm dự đoán là đầu ra của mô hình, không phải xác suất đã được kiểm chứng rằng nội dung là lừa đảo.")

        st_module.info(f"**Mô tả nhóm thủ đoạn:** {GROUP_LABEL_MAP.get(group, '')}")

        col_left, col_right = st_module.columns(2)
        with col_left:
            st_module.markdown("#### Thực thể trích xuất tự động (NER)")
            impersonated = nlp_res.get("to_chuc_bi_gia_mao") or []
            mentioned = nlp_res.get("to_chuc_nhac_den") or []
            channels = nlp_res.get("kenh_lien_lac") or []

            st_module.write("**Tổ chức có dấu hiệu bị giả mạo:**", ", ".join(impersonated) if impersonated else "Chưa ghi nhận rõ")
            st_module.write("**Tổ chức được nhắc tới:**", ", ".join(mentioned) if mentioned else "Không có")
            st_module.write("**Kênh liên lạc / công nghệ:**", ", ".join(channels) if channels else "Không có")

        with col_right:
            st_module.markdown("#### Top 3 nhóm thủ đoạn có xác suất cao nhất")
            top_df = pd.DataFrame([
                {
                    "Nhóm thủ đoạn": grp,
                    "Mô tả": GROUP_LABEL_MAP.get(grp, ""),
                    "Xác suất": f"{prob:.2%}",
                }
                for grp, prob in nlp_res["top_k"]
            ])
            st_module.dataframe(top_df, width="stretch", hide_index=True)

        if "phobert" not in nlp_res.get("mo_hinh", "").lower():
            try:
                explanation = explain_article(text_input, nhom=group)
                tables = []
                for label, key in (("Ủng hộ", "ung_ho"), ("Phản đối", "phan_doi")):
                    rows = [{"Từ / cụm từ": item["tu"], "Nguồn": item["loai"],
                             "Đóng góp": f"{item['dong_gop']:+.2f}"}
                            for item in explanation[key]]
                    if rows:
                        tables.append((label, pd.DataFrame(rows)))
            except Exception:
                explanation = None
            if explanation is not None:
                title = ("Vì sao mô hình chọn nhóm này?" if group == nlp_res["nhom_thu_doan"]
                         else "Những từ liên quan đến nhóm này")
                st_module.markdown(f"#### {title}")
                st_module.caption("Cho biết mô hình dựa vào từ nào, không phải bằng chứng nội dung là lừa đảo.")
                if not tables:
                    st_module.write("Mô hình không nhận ra từ nào trong nội dung này.")
                for label, table in tables:
                    st_module.write(label)
                    st_module.dataframe(table, width="stretch", hide_index=True)

        st_module.caption(f"Mô hình sử dụng: {nlp_res.get('mo_hinh', 'TF-IDF + Logistic Regression')}")


@st.cache_data(show_spinner=False)
def load_alert_articles(csv_path: Path) -> pd.DataFrame:
    df = pd.read_csv(csv_path)
    df["publish_dt"] = pd.to_datetime(df["publish_date_ict"], errors="coerce")
    df["month_year"] = df["publish_dt"].dt.strftime("%Y-%m").fillna("Không rõ")
    df["pred_to_chuc_bi_gia_mao"] = df["pred_to_chuc_bi_gia_mao"].fillna("")
    df["pred_kenh_lien_lac"] = df["pred_kenh_lien_lac"].fillna("")
    df["nhom_mo_ta"] = df["pred_nhom_thu_doan"].map(GROUP_LABEL_MAP).fillna(df["pred_nhom_thu_doan"])
    return df


def render_alert_repository(st_module) -> None:
    render_hero(
        st_module,
        "📰 Kho tra cứu bản tin cảnh báo có bộ lọc",
        "Tra cứu tập bản tin từ báo chí chính thống, đã khử trùng lặp SimHash 64-bit và phân loại tự động bằng NLP",
    )

    st_module.info(
        "⚠️ **Đơn vị thống kê:** Số liệu hiển thị là **'Số lượng bài cảnh báo ghi nhận'** trên các nguồn báo chí "
        "được theo dõi, không suy diễn thành tổng số vụ lừa đảo thực tế."
    )

    csv_path = SRC_DIR / "data" / "nlp" / "news_articles_predicted.csv"
    if not csv_path.exists():
        st_module.error(f"Không tìm thấy tệp dữ liệu bản tin: {csv_path}")
        return

    df = load_alert_articles(csv_path)

    with st_module.expander("🔎 Bộ lọc tìm kiếm bản tin cảnh báo", expanded=True):
        f1, f2, f3 = st_module.columns([2, 1, 1])
        with f1:
            keyword = st_module.text_input(
                "Từ khóa (tiêu đề hoặc nội dung)",
                placeholder="Ví dụ: deepfake, ngân hàng, bất động sản, công an...",
            )
        with f2:
            months = sorted(df["month_year"].dropna().unique().tolist(), reverse=True)
            selected_months = st_module.multiselect("Tháng ghi nhận", months, default=months)
        with f3:
            publishers = sorted(df["publisher"].dropna().unique().tolist())
            selected_pubs = st_module.multiselect("Nguồn tin", publishers, default=publishers)

        f4, f5, f6 = st_module.columns([2, 1.5, 1])
        with f4:
            categories = sorted(df["pred_nhom_thu_doan"].dropna().unique().tolist())
            selected_cats = st_module.multiselect(
                "Nhóm thủ đoạn (NLP)",
                categories,
                default=categories,
                format_func=lambda code: f"{code} – {GROUP_LABEL_MAP.get(code, '')[:48]}",
            )
        with f5:
            all_orgs = sorted({
                item.strip()
                for val in df["pred_to_chuc_bi_gia_mao"].tolist()
                for item in str(val).split(";")
                if item.strip()
            })
            selected_orgs = st_module.multiselect("Tổ chức bị giả mạo", all_orgs)
        with f6:
            min_conf = st_module.slider("Độ tin cậy tối thiểu", 0.0, 1.0, 0.0, 0.05)

        c_opt1, c_opt2 = st_module.columns(2)
        with c_opt1:
            only_scam = st_module.checkbox("Chỉ hiển thị bài về thủ đoạn lừa đảo (loại KHONG_PHAI_LUA_DAO)", value=False)
        with c_opt2:
            include_dup = st_module.checkbox("Hiển thị cả bài trùng lặp đã gắn cờ SimHash", value=False)

    filtered = df.copy()
    if not include_dup:
        filtered = filtered[filtered["is_duplicate"] == False]  # noqa: E712
    if only_scam:
        filtered = filtered[filtered["pred_nhom_thu_doan"] != "KHONG_PHAI_LUA_DAO"]
    if selected_months:
        filtered = filtered[filtered["month_year"].isin(selected_months)]
    if selected_pubs:
        filtered = filtered[filtered["publisher"].isin(selected_pubs)]
    if selected_cats:
        filtered = filtered[filtered["pred_nhom_thu_doan"].isin(selected_cats)]
    if selected_orgs:
        filtered = filtered[
            filtered["pred_to_chuc_bi_gia_mao"].apply(
                lambda x: any(org in str(x) for org in selected_orgs)
            )
        ]
    if min_conf > 0:
        filtered = filtered[filtered["pred_do_tin_cay"] >= min_conf]
    if keyword and keyword.strip():
        kw = keyword.strip().lower()
        filtered = filtered[
            filtered["title"].fillna("").str.lower().str.contains(kw, regex=False)
            | filtered["clean_content"].fillna("").str.lower().str.contains(kw, regex=False)
        ]

    filtered = filtered.sort_values("publish_dt", ascending=False).reset_index(drop=True)

    k1, k2, k3, k4 = st_module.columns(4)
    k1.metric("Số lượng bài cảnh báo ghi nhận", len(filtered))
    k2.metric("Số nguồn báo phù hợp", int(filtered["publisher"].nunique()) if not filtered.empty else 0)
    k3.metric("Điểm dự đoán NLP TB", f"{filtered['pred_do_tin_cay'].mean():.2%}" if not filtered.empty else "N/A")
    k4.metric("Bài trùng lặp trong KQ", int(filtered["is_duplicate"].sum()) if not filtered.empty else 0)

    if filtered.empty:
        st_module.warning("Không có bài cảnh báo nào khớp với điều kiện lọc hiện tại.")
        return

    display_df = filtered[[
        "title", "publisher", "month_year", "pred_nhom_thu_doan",
        "pred_do_tin_cay", "pred_ma_scam_lien_quan", "pred_to_chuc_bi_gia_mao",
        "pred_kenh_lien_lac", "is_duplicate",
    ]].rename(columns={
        "title": "Tiêu đề bài cảnh báo",
        "publisher": "Nguồn tin",
        "month_year": "Tháng",
        "pred_nhom_thu_doan": "Nhóm thủ đoạn",
        "pred_do_tin_cay": "Điểm dự đoán",
        "pred_ma_scam_lien_quan": "Mã SCAM",
        "pred_to_chuc_bi_gia_mao": "Tổ chức bị giả mạo",
        "pred_kenh_lien_lac": "Kênh liên lạc",
        "is_duplicate": "Trùng SimHash",
    })
    st_module.dataframe(display_df, width="stretch", hide_index=True)

    csv_bytes = display_df.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig")
    st_module.download_button(
        "⬇️ Tải kết quả lọc (CSV)",
        data=csv_bytes,
        file_name="ban_tin_canh_bao_da_loc.csv",
        mime="text/csv",
    )

    st_module.markdown("---")
    st_module.subheader("📄 Xem chi tiết bài cảnh báo")
    titles = filtered["title"].tolist()
    chosen_idx = st_module.selectbox(
        "Chọn bài viết để xem nội dung chi tiết",
        options=list(range(len(titles))),
        format_func=lambda idx: f"[{filtered.iloc[idx]['publisher']} - {filtered.iloc[idx]['month_year']}] {titles[idx]}",
    )
    row = filtered.iloc[chosen_idx]
    st_module.markdown(f"### {row['title']}")
    st_module.caption(
        f"Nguồn: **{row['publisher']}** | Thời gian ICT: **{row['publish_date_ict']}** | "
        f"SimHash: `{row['simhash_fingerprint']}` | Trùng lặp: **{'Có' if row['is_duplicate'] else 'Không'}**"
    )
    st_module.write(row["clean_content"])
    st_module.write(
        f"**Phân loại NLP:** `{row['pred_nhom_thu_doan']}` ({row['nhom_mo_ta']}) – "
        f"Điểm dự đoán: **{row['pred_do_tin_cay']:.2%}** | Mã SCAM: `{row['pred_ma_scam_lien_quan']}`"
    )
    if row["pred_to_chuc_bi_gia_mao"] or row["pred_kenh_lien_lac"]:
        st_module.write(
            f"**Tổ chức bị giả mạo:** {row['pred_to_chuc_bi_gia_mao'] or 'Không rõ'} | "
            f"**Kênh liên lạc:** {row['pred_kenh_lien_lac'] or 'Không rõ'}"
        )
    if pd.notna(row["original_url"]) and str(row["original_url"]).startswith("http"):
        st_module.markdown(f"🔗 Nguồn bài báo gốc (báo chí chính thống): {row['original_url']}")


def main() -> None:
    st.set_page_config(page_title="Cảnh báo URL & Xu hướng Lừa đảo", page_icon="🛡️", layout="wide")
    inject_custom_css(st)

    st.sidebar.markdown(
        """
        <div class="sidebar-brand">
            <p class="sidebar-brand-title">🛡️ HTKDTM • Nhóm 09</p>
            <p class="sidebar-brand-sub">Phân tích URL Phishing &amp; Xu hướng Lừa đảo</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    page = st.sidebar.radio(
        "Điều hướng chức năng",
        ["Tra cứu URL", "Phân tích tin nhắn / bài viết", "Kho bản tin cảnh báo", "Dashboard BI"],
    )

    if page == "Tra cứu URL":
        render_url_check(st)
    elif page == "Phân tích tin nhắn / bài viết":
        render_message_analysis(st)
    elif page == "Kho bản tin cảnh báo":
        render_alert_repository(st)
    else:
        try:
            import importlib.util

            dashboard_path = SRC_DIR / "bi" / "dashboard_streamlit.py"
            spec = importlib.util.spec_from_file_location("tv5_dashboard_streamlit", dashboard_path)
            if spec is None or spec.loader is None:
                raise RuntimeError("Không tìm thấy module Dashboard BI")
            dashboard_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(dashboard_module)
            dashboard_module.render_bi_dashboard(st)
        except Exception as exc:
            st.error(f"Không thể mở Dashboard BI: {exc}")


if __name__ == "__main__":
    main()
