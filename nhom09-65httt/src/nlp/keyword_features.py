"""Đặc trưng từ khóa theo nhóm thủ đoạn, ghép thêm vào TF-IDF.

Chỉ lấy từ khóa xuất hiện trong phần định nghĩa nhãn (mục 1-2) của ANNOTATION_GUIDELINE.md, để không
chọn từ dựa trên việc nhìn đáp án của từng bài. Để riêng module vì mô hình .pkl cần import lại hàm này.
"""
import numpy as np

GUIDE_KEYWORDS = {
    "A": ["giả danh công an", "bắt cóc online", "rửa tiền"],
    "B": ["đầu tư", "sàn", "huy động", "tiền số", "đa cấp", "forex"],
    "C": ["nhà ở xã hội", "đất", "suất ngoại giao"],
    "D": ["đáo hạn", "vay", "hụi", "nhân viên ngân hàng", "cho vay"],
    "E": ["facebook", "tiktok", "telegram", "livestream", "việc nhẹ lương cao", "tình cảm"],
    "F": ["bác sĩ", "thẩm mỹ", "thực phẩm chức năng"],
    "G": ["chạy án", "chạy việc", "chạy dự án", "chạy thủ tục", "quen biết lãnh đạo"],
    "H": ["tài khoản ngân hàng", "dữ liệu cá nhân", "mã độc", "mua bán tài khoản"],
    "K": ["chiếm đoạt", "lừa đảo"],
}


def keyword_counts(texts):
    """Ma trận (số văn bản x số nhóm): log(1 + số lần xuất hiện từ khóa của nhóm)."""
    rows = []
    for t in texts:
        low = t.replace("_", " ").lower()
        rows.append([np.log1p(sum(low.count(w) for w in ws)) for ws in GUIDE_KEYWORDS.values()])
    return np.array(rows)
