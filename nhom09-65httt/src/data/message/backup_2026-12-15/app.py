"""
Web App tra cứu URL phishing, phân tích tin nhắn/bài viết NLP và kho bản tin cảnh báo.

Nguyên tắc an toàn: ứng dụng CHỈ phân tích chuỗi ký tự offline và gọi mô hình ML/NLP.
Không gọi requests/socket/DNS, không mở URL đích và không định tuyến người dùng
tới trang nghi ngờ.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

import pandas as pd
import streamlit as st

SRC_DIR = Path(__file__).resolve().parents[1]
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ml_url.predict import check_url  # noqa: E402
# pyrefly: ignore[missing-import]
from nlp.manual_labels import GROUPS  # noqa: E402
# pyrefly: ignore[missing-import]
from nlp.predict import classify_article  # noqa: E402
# pyrefly: ignore[missing-import]
from nlp.message_signals import extract_links, score_message  # noqa: E402
# pyrefly: ignore[missing-import]
from nlp.message_model import predict_message  # noqa: E402


OFFICIAL_DOMAINS = {
    "gov.vn", "canhbao.khonggianmang.vn", "congan.gov.vn",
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


def normalize_text_url(value: str) -> str:
    """Chuyển URL defanged sang chuỗi text thuần để phân tích (không truy cập mạng)."""
    result = (value or "").strip()
    result = result.replace("[.]", ".").replace("(.)", ".").replace("[:]", ":")
    if result.lower().startswith("hxxp"):
        result = "http" + result[4:]
    if "://" not in result:
        result = "http://" + result
    return result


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
                f"URL (đã che): `{result['url_hien_thi']}` | "
                f"Luật: **{rule['label']}** | Mức ML: **{result['muc_do']}** ({result['diem_nghi_ngo']:.2%})"
            )
            if result["bang_chung"]:
                st_module.caption("Bằng chứng: " + "; ".join(result["bang_chung"]))
        except Exception:
            st_module.warning("Không thể phân tích một URL; hãy kiểm tra định dạng và mô hình URL.")


def rule_evaluate(value: str) -> dict:
    """Kiểm tra danh sách đen/trắng hoàn toàn offline."""
    host = get_hostname(value)
    root = get_root_domain(host)

    if host in BLACKLIST_DOMAINS or root in BLACKLIST_DOMAINS:
        return {"status": "DENY", "label": "Danh sách đen", "score": 1.0,
                "reason": "Tên miền hoặc miền gốc xuất hiện trong danh sách đen nội bộ."}

    if any(host == domain or host.endswith("." + domain) for domain in OFFICIAL_DOMAINS):
        return {"status": "ALLOW", "label": "Danh sách tham khảo", "score": 0.0,
                "reason": "Tên miền khớp danh sách tham khảo nội bộ; điều này không đảm bảo đường dẫn hoặc nội dung an toàn."}

    if any(host.endswith(ext) for ext in SUSPICIOUS_EXTENSIONS):
        return {"status": "WARN", "label": "Cần kiểm tra", "score": 0.65,
                "reason": "Tên miền sử dụng phần mở rộng có mức cảnh giác cao."}

    return {"status": "UNKNOWN", "label": "Chưa có luật đặc biệt", "score": 0.5,
            "reason": "Không khớp danh sách đen hoặc danh sách trắng; cần xem kết quả mô hình."}


def render_url_check(st_module) -> None:
    st_module.title("🛡️ Tra cứu mức độ nghi ngờ URL")
    st_module.caption("Web App an toàn – chỉ phân tích chuỗi ký tự, không truy cập đường dẫn")

    st_module.warning(
        "Không nhập thông tin mật khẩu/OTP. Kết quả dưới đây chỉ là mức nghi ngờ ước tính, "
        "không phải khẳng định chắc chắn URL an toàn hay lừa đảo."
    )

    value = st_module.text_input(
        "Nhập URL nghi ngờ",
        placeholder="Ví dụ: hxxps://vietcombank[.]xac-minh[.]top/login",
    )

    col1, col2 = st_module.columns([1, 4])
    with col1:
        analyze = st_module.button("🔎 Phân tích offline", type="primary")
    with col2:
        st_module.caption("URL đầu vào sẽ được che khi hiển thị để tránh tạo liên kết bấm được.")

    if analyze:
        if not value or len(value.strip()) < 4:
            st_module.error("Vui lòng nhập chuỗi URL hợp lệ để phân tích.")
            return

        rule = rule_evaluate(value)
        try:
            ml_result = check_url(value)
            ml_score = ml_result["diem_nghi_ngo"]
        except Exception as exc:
            ml_result = None
            ml_score = None
            st_module.error(f"Không thể tải mô hình ML: {exc}")

        st_module.subheader("Kết quả tổng hợp")
        st_module.code(ml_result["url_hien_thi"] if ml_result else "Không thể che URL", language="text")

        kpi1, kpi2, kpi3 = st_module.columns(3)
        kpi1.metric("Luật danh sách", rule["label"])
        kpi2.metric("Mức ML", ml_result["muc_do"] if ml_result else "Không khả dụng")
        kpi3.metric("Điểm nghi ngờ", f"{ml_score:.2%}" if ml_score is not None else "N/A")

        if ml_score is not None:
            st_module.progress(min(max(ml_score, 0.0), 1.0))

        st_module.markdown("#### Luật rule-based")
        st_module.info(rule["reason"])

        st_module.markdown("#### Bằng chứng lexical")
        evidence = ml_result["bang_chung"] if ml_result else []
        if evidence:
            for item in evidence:
                st_module.write("• " + item)
        else:
            st_module.write("Không phát hiện dấu hiệu lexical nổi bật trong chuỗi.")

        st_module.markdown("#### Khuyến cáo")
        if ml_result:
            st_module.success(ml_result["khuyen_cao"])
        st_module.caption("Nguồn mô hình: " + (ml_result.get("mo_hinh", "Không có") if ml_result else "Không có"))

        with st_module.expander("Chi tiết đặc trưng (chỉ để đối chiếu kỹ thuật)"):
            st_module.json(ml_result["dac_trung"] if ml_result else {})


RISK_STYLE = {"Cao": "error", "Trung bình": "warning", "Thấp": "success"}
RISK_TEXT = {
    "Cao": "Tin có nhiều dấu hiệu lừa đảo. Không bấm link, không cung cấp OTP/mật khẩu, không chuyển tiền.",
    "Trung bình": "Tin có dấu hiệu đáng ngờ. Hãy tự liên hệ tổ chức qua số/website chính thức để xác minh.",
    "Thấp": "Ít dấu hiệu lừa đảo được nhận diện, nhưng bộ chấm vẫn có thể bỏ sót. Luôn cảnh giác với yêu cầu chuyển tiền.",
}


def combine_risk(signal_level: str, model_res) -> str:
    """Kết hợp mô hình tin nhắn (mức 3) với bộ chấm dấu hiệu (mức 1).
    Cả hai cùng báo -> Cao; chỉ một bên báo -> Trung bình; không bên nào -> Thấp."""
    if model_res is None:
        return signal_level
    votes = int(model_res["la_rac_lua_dao"]) + int(signal_level != "Thấp")
    return {2: "Cao", 1: "Trung bình", 0: "Thấp"}[votes]


def render_signal_result(st_module, signals: dict, model_res=None) -> None:
    """Hiển thị mức nguy cơ, điểm mô hình tin nhắn và từng dấu hiệu tìm thấy."""
    st_module.subheader("Mức nguy cơ của tin nhắn")
    level = signals["muc_do"]
    getattr(st_module, RISK_STYLE[level])(f"**Nguy cơ: {level}**. {RISK_TEXT[level]}")
    if model_res is not None:
        c1, c2 = st_module.columns(2)
        c1.metric("Mô hình tin nhắn: khả năng rác/lừa đảo", f"{model_res['diem']:.0%}")
        c2.metric("Điểm dấu hiệu", signals["diem"])
        st_module.caption("Mô hình học từ 260 tin nhắn đã duyệt của nhóm (250 tin lấy từ bộ vietnamese_sms_dataset, CC BY 4.0, "
                          "Trần Nguyễn Thái Tuấn và cộng sự). Kiểm tra trên 533 tin ngoài: F1 0,69, báo nhầm ~21% tin hợp lệ. "
                          "Dữ liệu còn ít và chủ yếu là tin từ tổ chức/nhà mạng nên tin nhắn cá nhân dễ bị chấm cao nhầm.")
    if signals["dau_hieu"]:
        rows = [{"Dấu hiệu": d["ten"], "Trọng số": d["trong_so"],
                 "Tìm thấy": ", ".join(d["bang_chung"][:5])} for d in signals["dau_hieu"]]
        st_module.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
    else:
        st_module.write("Không tìm thấy dấu hiệu nào trong danh sách.")
    st_module.caption("Bộ chấm dựa trên dấu hiệu cảnh báo phổ biến (không phải mô hình học máy); "
                      "ngưỡng: ≥6 điểm = Cao, 3–5 = Trung bình.")


def render_message_analysis(st_module) -> None:
    st_module.title("💬 Phân tích tin nhắn & nội dung nghi ngờ (NLP)")
    st_module.caption(
        "Phân loại nhóm thủ đoạn, trích xuất tổ chức bị giả mạo / kênh liên lạc "
        "và tự động quét offline các đường link xuất hiện trong tin nhắn."
    )

    st_module.warning(
        "Kết quả phân loại chỉ mang tính hỗ trợ nhận diện rủi ro từ mô hình NLP, không thay thế "
        "kết luận điều tra chính thức. Tuyệt đối không cung cấp mã OTP hoặc chuyển tiền."
    )
    st_module.caption("Quy trình: (1) chấm dấu hiệu lừa đảo của tin nhắn, (2) quét link bằng mô hình URL, "
                      "(3) nếu có dấu hiệu, gợi ý nhóm thủ đoạn bằng mô hình học từ 247 bài báo. "
                      "Chất lượng trên tin nhắn thực tế chưa được đánh giá đầy đủ.")

    selected_sample = st_module.selectbox("Chọn mẫu tin nhắn thử nghiệm nhanh (tùy chọn)", list(SAMPLE_MESSAGES.keys()))
    default_text = SAMPLE_MESSAGES[selected_sample]
    text_input = st_module.text_area(
        "Dán nội dung tin nhắn SMS / Zalo / Email hoặc đoạn bài viết cần phân tích",
        value=default_text,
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
    st_module.title("📰 Kho tra cứu bản tin cảnh báo có bộ lọc")
    st_module.caption(
        "Tra cứu tập bản tin cảnh báo lừa đảo thu thập từ báo chí chính thống, đã khử trùng lặp SimHash 64-bit "
        "và phân loại tự động bằng mô hình NLP."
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

    page = st.sidebar.radio(
        "Chức năng",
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
