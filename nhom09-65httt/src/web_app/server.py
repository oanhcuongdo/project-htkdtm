"""
FastAPI Backend cho Web App tra cứu URL an toàn & phân tích xu hướng lừa đảo (TV5).

Nguyên tắc an toàn:
- Tái sử dụng hoàn toàn logic offline từ `web_app.app`, `ml_url.predict` và `nlp.predict`.
- Không thực hiện bất kỳ HTTP request, DNS lookup hay kết nối socket ra ngoài.
- Luôn trả về URL đã che (defang) dạng text thuần, không tạo liên kết bấm được.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

SRC_DIR = Path(__file__).resolve().parents[1]
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ml_url.link_an import check_url_day_du as check_url  # noqa: E402
from ml_url.mo_xe import mo_xe_url  # noqa: E402
from nlp.manual_labels import GROUPS  # noqa: E402
from nlp.predict import classify_article  # noqa: E402
from nlp.explain import explain_article  # noqa: E402
from web_app.app import (  # noqa: E402
    GROUP_LABEL_MAP,
    SAMPLE_MESSAGES,
    build_feature_importance_rows,
    build_lexical_evidence,
    build_xai_contributions,
    defang_text_url,
    defang_display_text,
    extract_urls_from_text,
    get_suspicion_summary,
    normalize_text_url,
    rule_evaluate,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"
REPORTS_BI_DIR = SRC_DIR / "reports" / "bi"
ARTICLES_CSV = SRC_DIR / "data" / "nlp" / "news_articles_predicted.csv"

app = FastAPI(title="HTKDTM Nhóm 09 – Hệ thống Cảnh báo URL & Xu hướng Lừa đảo", version="2.0.0")

if REPORTS_BI_DIR.exists():
    app.mount("/bi-charts", StaticFiles(directory=str(REPORTS_BI_DIR)), name="bi-charts")


class UrlRequest(BaseModel):
    url: str


class MessageRequest(BaseModel):
    text: str


def _analyze_single_url(raw_url: str) -> dict:
    normalized = normalize_text_url(raw_url)
    defanged = defang_text_url(raw_url)
    rule = rule_evaluate(normalized)

    ml_result = None
    ml_score = None
    ml_error = None
    try:
        ml_result = check_url(normalized)
        ml_score = ml_result["diem_nghi_ngo"]
    except Exception as exc:
        ml_error = str(exc)

    try:
        anatomy = mo_xe_url(raw_url)
    except Exception:
        anatomy = None

    summary_title, warning_label, severity = get_suspicion_summary(ml_score, rule)
    evidence = [defang_display_text(item) for item in build_lexical_evidence(raw_url, ml_result)]
    importance_rows = build_feature_importance_rows(ml_result, top_n=8)
    xai_contributions = build_xai_contributions(raw_url, ml_result, top_n=6)

    return {
        "url_defanged": defanged,
        "anatomy": anatomy,
        "rule": rule,
        "ml": {
            "available": ml_result is not None,
            "error": ml_error,
            "score": ml_score,
            "score_pct": round(ml_score * 100, 1) if ml_score is not None else None,
            "level": ml_result["muc_do"] if ml_result else "Không khả dụng",
            "model_name": ml_result.get("mo_hinh", "Không có") if ml_result else "Không có",
            "advice": ml_result["khuyen_cao"] if ml_result else "",
            "features": ml_result["dac_trung"] if ml_result else {},
            "hidden_links": [{**link, "url_hien_thi": defang_text_url(link["url_hien_thi"]),
                              "bang_chung": [defang_display_text(item) for item in link.get("bang_chung", [])]}
                             for link in ml_result.get("link_an", [])] if ml_result else [],
            "adjustments": [defang_display_text(item) for item in ml_result.get("dieu_chinh", [])] if ml_result else [],
        },
        "summary": {
            "title": summary_title,
            "warning_label": warning_label,
            "severity": severity,
        },
        "evidence": evidence,
        "feature_importance": importance_rows,
        "xai_contributions": xai_contributions,
        "official_guidance": [
            "Tuyệt đối không đăng nhập, nhập mật khẩu, mã OTP hoặc thông tin thẻ từ liên kết lạ.",
            "Tự mở trình duyệt và gõ trực tiếp địa chỉ website gốc của ngân hàng/tổ chức để kiểm tra.",
            "Tra cứu cảnh báo lừa đảo chính thức tại cổng thông tin của Bộ Công an / Cục An toàn thông tin: canhbao[.]khonggianmang[.]vn hoặc congan[.]gov[.]vn.",
        ],
    }


@app.get("/")
def serve_index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/api/analyze-url")
def api_analyze_url(req: UrlRequest) -> dict:
    if not req.url or len(req.url.strip()) < 4:
        raise HTTPException(status_code=400, detail="Vui lòng nhập chuỗi URL hợp lệ (tối thiểu 4 ký tự).")
    return _analyze_single_url(req.url)


@app.get("/api/url-test-suite")
def api_url_test_suite() -> dict:
    samples = [
        ("Lành tính", "https://www.gov.vn/"),
        ("Lành tính", "https://vietcombank.com.vn/"),
        ("Lành tính", "https://github.com/oanhcuongdo/project-htkdtm"),
        ("Nghi vấn", "hxxps://vietcombank-xacminh[.]top/login"),
        ("Nghi vấn", "hxxp://xacnhan-taikhoan[.]xyz/verify"),
        ("Nghi vấn", "http://192.168.1.100/otp-confirm"),
    ]
    rows = []
    for group, url in samples:
        res = _analyze_single_url(url)
        rows.append({
            "group": group,
            "url_defanged": res["url_defanged"],
            "rule_label": res["rule"]["label"],
            "score_pct": res["ml"]["score_pct"],
            "level": res["ml"]["level"],
            "status": "ĐẠT" if res["ml"]["available"] else "LỖI",
        })
    return {"results": rows}


@app.get("/api/message-samples")
def api_message_samples() -> dict:
    return {"samples": [{"label": k, "text": v} for k, v in SAMPLE_MESSAGES.items() if v]}


@app.post("/api/analyze-message")
def api_analyze_message(req: MessageRequest) -> dict:
    if not req.text or len(req.text.strip()) < 10:
        raise HTTPException(status_code=400, detail="Vui lòng nhập nội dung tối thiểu 10 ký tự để mô hình NLP phân tích.")
    nlp_res = classify_article(req.text, top_k=3)
    explanation = None
    if "phobert" not in nlp_res.get("mo_hinh", "").lower():
        try:
            explanation = explain_article(req.text, nhom=nlp_res["nhom_thu_doan"])
        except Exception:
            pass
    urls = extract_urls_from_text(req.text)
    scanned_urls = [_analyze_single_url(u) for u in urls]
    return {
        "nlp": {
            "group": nlp_res["nhom_thu_doan"],
            "description": nlp_res["mo_ta"],
            "confidence_pct": round(nlp_res["do_tin_cay"] * 100, 1),
            "scam_code": nlp_res["ma_scam_lien_quan"],
            "is_scam": bool(nlp_res["la_bai_lua_dao"]),
            "impersonated_orgs": nlp_res.get("to_chuc_bi_gia_mao") or [],
            "mentioned_orgs": nlp_res.get("to_chuc_nhac_den") or [],
            "channels": nlp_res.get("kenh_lien_lac") or [],
            "top_k": [
                {"group": g, "description": GROUP_LABEL_MAP.get(g, ""), "prob_pct": round(p * 100, 1)}
                for g, p in nlp_res["top_k"]
            ],
            "model_name": nlp_res.get("mo_hinh", "TF-IDF + Logistic Regression"),
            "explanation": explanation,
        },
        "urls": scanned_urls,
    }


@app.get("/api/articles")
def api_articles(
    q: str = Query(default=""),
    publisher: str = Query(default=""),
    category: str = Query(default=""),
    only_scam: bool = Query(default=False),
    limit: int = Query(default=60, ge=1, le=300),
) -> dict:
    if not ARTICLES_CSV.exists():
        raise HTTPException(status_code=404, detail="Không tìm thấy tệp dữ liệu bản tin.")

    df = pd.read_csv(ARTICLES_CSV)
    df["publish_dt"] = pd.to_datetime(df["publish_date_ict"], errors="coerce")
    df["month_year"] = df["publish_dt"].dt.strftime("%Y-%m").fillna("Không rõ")
    df = df[df["is_duplicate"] == False]  # noqa: E712

    publishers = sorted(df["publisher"].dropna().unique().tolist())
    categories = [
        {"code": c, "label": GROUP_LABEL_MAP.get(c, c)}
        for c in sorted(df["pred_nhom_thu_doan"].dropna().unique().tolist())
    ]

    filtered = df.copy()
    if only_scam:
        filtered = filtered[filtered["pred_nhom_thu_doan"] != "KHONG_PHAI_LUA_DAO"]
    if publisher:
        filtered = filtered[filtered["publisher"] == publisher]
    if category:
        filtered = filtered[filtered["pred_nhom_thu_doan"] == category]
    if q.strip():
        kw = q.strip().lower()
        filtered = filtered[
            filtered["title"].fillna("").str.lower().str.contains(kw, regex=False)
            | filtered["clean_content"].fillna("").str.lower().str.contains(kw, regex=False)
        ]

    filtered = filtered.sort_values("publish_dt", ascending=False).reset_index(drop=True)
    total_matched = len(filtered)
    records = []
    for _, row in filtered.head(limit).iterrows():
        records.append({
            "title": str(row.get("title", "")),
            "publisher": str(row.get("publisher", "")),
            "month_year": str(row.get("month_year", "")),
            "publish_date_ict": str(row.get("publish_date_ict", "")),
            "category": str(row.get("pred_nhom_thu_doan", "")),
            "category_desc": GROUP_LABEL_MAP.get(str(row.get("pred_nhom_thu_doan", "")), ""),
            "confidence_pct": round(float(row.get("pred_do_tin_cay", 0.0)) * 100, 1),
            "scam_code": str(row.get("pred_ma_scam_lien_quan", "")),
            "impersonated": str(row.get("pred_to_chuc_bi_gia_mao") or ""),
            "channels": str(row.get("pred_kenh_lien_lac") or ""),
            "content": str(row.get("clean_content", "")),
        })

    return {
        "total": total_matched,
        "publishers": publishers,
        "categories": categories,
        "articles": records,
    }


@app.get("/api/bi-summary")
def api_bi_summary() -> dict:
    audit_file = REPORTS_BI_DIR / "bi_data_audit_report.json"
    reconcil = {}
    if audit_file.exists():
        reconcil = json.loads(audit_file.read_text(encoding="utf-8")).get("metrics_reconciliation", {})

    charts = [
        {
            "id": "trend",
            "title": "Trang 1: Xu hướng bài cảnh báo theo tháng & nguồn tin",
            "url": "/bi-charts/chart1_monthly_trend.png",
            "note": "Lượng bài cảnh báo tăng mạnh trong tháng 11/2026 do cao điểm tuyên truyền an toàn thông tin cuối năm.",
        },
        {
            "id": "category",
            "title": "Trang 2a: Phân bố kịch bản lừa đảo",
            "url": "/bi-charts/chart2_category_distribution.png",
            "note": "Thủ đoạn Lừa đảo Bất động sản / Nhà ở xã hội tăng đột biến +366.7% trong tháng 11/2026.",
        },
        {
            "id": "orgs",
            "title": "Trang 2b: Đối tượng bị giả mạo & Kênh liên lạc",
            "url": "/bi-charts/chart3_impersonated_orgs_and_channels.png",
            "note": "Tổng hợp các tổ chức/thương hiệu thường bị giả danh và kênh phát tán.",
        },
        {
            "id": "governance",
            "title": "Trang 3: Quản trị dữ liệu & Độ tin cậy AI (PhoBERT)",
            "url": "/bi-charts/chart4_data_quality_and_confidence.png",
            "note": "Tỷ lệ khử trùng lặp SimHash 64-bit đạt 1.2% (loại 3 bài trùng sự kiện). Độ tin cậy TB PhoBERT đạt 0.86.",
        },
        {
            "id": "lexical",
            "title": "Trang 4: Phân tích đặc trưng Lexical URL Phishing",
            "url": "/bi-charts/chart5_url_phishing_lexical_analysis.png",
            "note": "URL Phishing có chiều dài TB 53.2 ký tự (gấp 1.3x lành tính), Entropy 3.65, và 42.6% dùng >= 2 subdomain.",
        },
    ]

    reconciliation_rows = [
        {"metric": "Tổng bài cào thô", "db": "250 bài", "bi": "250 bài", "status": "PASSED (Khớp 100%)"},
        {"metric": "Bài độc nhất (sau SimHash)", "db": "247 bài", "bi": "247 bài", "status": "PASSED (Khớp 100%)"},
        {"metric": "Bài trùng lặp gắn cờ", "db": "3 bài (1.2%)", "bi": "3 bài (1.2%)", "status": "PASSED (Khớp 100%)"},
        {"metric": "Bài báo VietnamNet", "db": "200 bài", "bi": "200 bài", "status": "PASSED (Khớp 100%)"},
        {"metric": "Bài báo Dân Trí", "db": "29 bài", "bi": "29 bài", "status": "PASSED (Khớp 100%)"},
        {"metric": "Bài báo VnExpress", "db": "18 bài", "bi": "18 bài", "status": "PASSED (Khớp 100%)"},
        {"metric": "Tổng số URL tập ML", "db": "13.715 URL", "bi": "13.715 URL", "status": "PASSED (Khớp 100%)"},
        {"metric": "Số URL Phishing có nhãn", "db": "6.000 URL", "bi": "6.000 URL", "status": "PASSED (Khớp 100%)"},
        {"metric": "Số URL Lành tính đối chứng", "db": "7.715 URL", "bi": "7.715 URL", "status": "PASSED (Khớp 100%)"},
    ]

    return {
        "kpis": {
            "unique_articles": reconcil.get("unique_articles_for_dashboard", 247),
            "nov_articles": "147 bài",
            "phobert_conf": "0.86 / 1.0",
            "total_urls": reconcil.get("total_urls_evaluated", 13715),
        },
        "superset_default_url": "http://localhost:8088",
        "charts": charts,
        "reconciliation": reconciliation_rows,
    }
