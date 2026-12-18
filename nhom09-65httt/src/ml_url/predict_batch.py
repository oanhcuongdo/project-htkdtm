"""
TV3 - Kiểm tra hàng loạt nhiều URL bằng mô hình phát hiện phishing.

Đầu vào: file .txt (mỗi dòng 1 URL) hoặc file .csv có cột chứa URL.
Đầu ra : file .csv gồm URL đã che, điểm nghi ngờ, mức độ, bằng chứng.

Cách dùng (đứng ở thư mục src/):
    python ml_url/predict_batch.py danh_sach_url.txt
    python ml_url/predict_batch.py du_lieu.csv --cot url --out ket_qua.csv

AN TOÀN: giống predict.py, chỉ phân tích chuỗi ký tự, không truy cập URL.
"""
import argparse
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from predict import check_url  # noqa: E402

THU_TU_MUC_DO = {"Cao": 0, "Cần kiểm tra": 1, "Thấp": 2, "Không hợp lệ": 3}


def doc_danh_sach_url(duong_dan: str, cot: str = "url") -> list[str]:
    """Đọc danh sách URL từ file .txt hoặc .csv."""
    if duong_dan.lower().endswith(".csv"):
        df = pd.read_csv(duong_dan)
        if cot not in df.columns:
            raise ValueError(f"Không có cột '{cot}' trong file. Các cột hiện có: {list(df.columns)}")
        return df[cot].astype(str).tolist()
    with open(duong_dan, encoding="utf-8") as f:
        return [dong.strip() for dong in f if dong.strip() and not dong.startswith("#")]


def kiem_tra_hang_loat(ds_url: list[str]) -> pd.DataFrame:
    """Chấm điểm từng URL; URL lỗi được ghi 'Không hợp lệ' thay vì dừng cả lô."""
    ket_qua = []
    for u in ds_url:
        try:
            r = check_url(u)
            ket_qua.append({
                "url_hien_thi": r["url_hien_thi"],
                "diem_nghi_ngo": r["diem_nghi_ngo"],
                "muc_do": r["muc_do"],
                "so_dau_hieu": len(r["bang_chung"]),
                "bang_chung": " | ".join(r["bang_chung"]),
                "ghi_chu": "",
            })
        except ValueError as e:
            ket_qua.append({
                "url_hien_thi": str(u),
                "diem_nghi_ngo": None,
                "muc_do": "Không hợp lệ",
                "so_dau_hieu": 0,
                "bang_chung": "",
                "ghi_chu": str(e),
            })
    df = pd.DataFrame(ket_qua)
    if not df.empty:
        df["_thu_tu"] = df["muc_do"].map(THU_TU_MUC_DO)
        df = (df.sort_values(["_thu_tu", "diem_nghi_ngo"], ascending=[True, False])
                .drop(columns="_thu_tu").reset_index(drop=True))
    return df


def main():
    ap = argparse.ArgumentParser(description="Kiểm tra hàng loạt URL phishing (offline).")
    ap.add_argument("dau_vao", help="File .txt (mỗi dòng 1 URL) hoặc .csv")
    ap.add_argument("--cot", default="url", help="Tên cột URL nếu đầu vào là CSV (mặc định: url)")
    ap.add_argument("--out", default="ket_qua_kiem_tra_url.csv", help="File CSV kết quả")
    args = ap.parse_args()

    ds = doc_danh_sach_url(args.dau_vao, args.cot)
    df = kiem_tra_hang_loat(ds)
    df.to_csv(args.out, index=False, encoding="utf-8-sig")

    print(f"Đã kiểm tra {len(df)} URL -> {args.out}")
    print(df["muc_do"].value_counts().to_string())


if __name__ == "__main__":
    main()
