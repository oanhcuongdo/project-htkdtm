"""
Kiểm tra file dữ liệu tin nhắn data/message/vietnamese_scam_messages_candidates.csv
theo quy tắc trong data/message/README.md.

Chạy (đứng ở src/): python nlp/validate_messages.py [--csv đường_dẫn]
Trả mã thoát 1 nếu có lỗi; cảnh báo không làm dừng.
"""
import argparse
import os
import re
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from manual_labels import GROUPS  # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT = os.path.join(BASE, "data", "message", "vietnamese_scam_messages_candidates.csv")

COLUMNS = ["message_id", "text", "is_scam", "scam_group", "channel", "is_full_text", "has_diacritics",
           "source_type", "source_url", "source_date", "verification_status", "annotator", "reviewer", "note"]
# CHUA_PHAN_NHOM: tin lừa đảo đã biết nhãn 0/1 nhưng chưa xếp nhóm thủ đoạn (vd lấy từ bộ dữ liệu công khai)
GROUP_NAMES = {v[0] for v in GROUPS.values()} | {"CHUA_PHAN_NHOM"}
CHANNELS = {"sms", "zalo", "messenger", "instagram", "telegram", "email", "cuoc_goi", "khong_ro"}
# synthetic: AI sinh, chỉ để kiểm thử; synthetic_train: AI sinh, dùng để học (tạm thời)
SOURCES = {"news", "official_warning", "user_report", "self_collected", "synthetic", "synthetic_train", "public_dataset"}
# source_labeled: nhãn do tác giả bộ dữ liệu công khai gán, nhóm CHƯA đọc lại (khác verified)
STATUSES = {"pending_review", "verified", "rejected", "source_labeled"}
SOURCE_ANNOTATOR = "tac_gia_vietnamese_sms_dataset"
VI_DIACRITIC = re.compile(r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]", re.I)
PHONE = re.compile(r"(?<!\d)(0|\+84)\d{9,10}(?!\d)")
LIVE_URL = re.compile(r"https?://", re.I)


def norm(t):
    return re.sub(r"\s+", " ", str(t).lower()).strip()


def validate(path):
    df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    errs, warns = [], []
    missing = [c for c in COLUMNS if c not in df.columns]
    if missing:
        return [f"Thiếu cột: {missing}"], [], df

    def e(i, msg): errs.append(f"dòng {i + 2} ({df.at[i, 'message_id']}): {msg}")
    def w(i, msg): warns.append(f"dòng {i + 2} ({df.at[i, 'message_id']}): {msg}")

    for i, r in df.iterrows():
        if not re.fullmatch(r"VN_(SCAM|HAM)_\d{5}", r.message_id):
            e(i, "message_id sai định dạng VN_SCAM_00001 / VN_HAM_00001")
        if not r.text.strip():
            e(i, "text rỗng")
        if r.text.rstrip().endswith(("...", "…")):
            e(i, "text kết thúc bằng '...' — bỏ dấu và đặt is_full_text=0")
        if r.is_scam not in {"0", "1"}:
            e(i, "is_scam phải là 0 hoặc 1")
        if r.scam_group not in GROUP_NAMES:
            e(i, f"scam_group '{r.scam_group}' không có trong nlp/manual_labels.py")
        if r.is_scam == "0" and r.scam_group != "KHONG_PHAI_LUA_DAO":
            e(i, "tin bình thường phải có scam_group = KHONG_PHAI_LUA_DAO")
        if r.is_scam == "1" and r.scam_group == "KHONG_PHAI_LUA_DAO":
            e(i, "tin lừa đảo không được có scam_group = KHONG_PHAI_LUA_DAO")
        if r.is_scam == "1" and not r.message_id.startswith("VN_SCAM"):
            w(i, "tin lừa đảo nên có mã VN_SCAM_")
        if r.is_scam == "0" and not r.message_id.startswith("VN_HAM"):
            w(i, "tin bình thường nên có mã VN_HAM_")
        if r.channel not in CHANNELS:
            e(i, f"channel phải thuộc {sorted(CHANNELS)}")
        for c in ("is_full_text", "has_diacritics"):
            if r[c] not in {"0", "1"}:
                e(i, f"{c} phải là 0 hoặc 1")
        if r.has_diacritics in {"0", "1"} and (r.has_diacritics == "1") != bool(VI_DIACRITIC.search(r.text)):
            w(i, "has_diacritics không khớp với nội dung")
        if r.source_type not in SOURCES:
            e(i, f"source_type phải thuộc {sorted(SOURCES)}")
        if r.source_type in {"news", "official_warning"} and not r.source_url.startswith("http"):
            e(i, "nguồn news/official_warning cần source_url")
        if r.source_date and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", r.source_date):
            e(i, "source_date phải dạng YYYY-MM-DD")
        if r.verification_status not in STATUSES:
            e(i, f"verification_status phải thuộc {sorted(STATUSES)}")
        if r.verification_status == "verified":
            if not r.annotator or not r.reviewer:
                e(i, "dòng verified cần annotator và reviewer")
            elif r.annotator == r.reviewer:
                e(i, "annotator và reviewer phải là hai người khác nhau")
        if r.verification_status == "source_labeled":
            if r.source_type != "public_dataset":
                e(i, "source_labeled chỉ dùng cho dòng source_type=public_dataset")
            if r.reviewer:
                e(i, "dòng source_labeled chưa có người của nhóm duyệt: để trống reviewer (đã duyệt thì đổi sang verified)")
        if PHONE.search(r.text):
            w(i, "có thể chứa số điện thoại thật — thay bằng <SDT>")
        if LIVE_URL.search(r.text):
            w(i, "có link chưa che — đổi sang dạng hxxps://abc[.]xyz")

    dup_id = df[df.message_id.duplicated(keep=False)]
    for mid in dup_id.message_id.unique():
        errs.append(f"message_id trùng: {mid}")
    dup_txt = df[df.text.map(norm).duplicated(keep=False) & (df.text.str.strip() != "")]
    if len(dup_txt):
        warns.append(f"Nội dung trùng lặp: {', '.join(dup_txt.message_id)}")
    return errs, warns, df


def summary(df):
    v = df[df.verification_status == "verified"]
    print(f"\nTổng {len(df)} dòng | verified: {len(v)} | pending: {(df.verification_status == 'pending_review').sum()}"
          f" | source_labeled (nhãn của tác giả bộ dữ liệu): {(df.verification_status == 'source_labeled').sum()}"
          f" | rejected: {(df.verification_status == 'rejected').sum()}")
    print(f"Verified: lừa đảo = {(v.is_scam == '1').sum()}, bình thường = {(v.is_scam == '0').sum()}"
          f"  (mục tiêu: ≥300 dòng, ≥100 bình thường)")
    if len(v):
        print("Số tin verified theo nhóm (mục tiêu ≥20/nhóm):")
        print(v.scam_group.value_counts().to_string())


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # console Windows mặc định cp1252
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=DEFAULT)
    a = ap.parse_args()
    errs, warns, df = validate(a.csv)
    for m in errs:
        print("LỖI    ", m)
    for m in warns:
        print("CẢNH BÁO", m)
    if all(c in df.columns for c in COLUMNS):
        summary(df)
    print(f"\n{len(errs)} lỗi, {len(warns)} cảnh báo")
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
