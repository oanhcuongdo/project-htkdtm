"""
TV3 - Giải thích "vì sao điểm cao/thấp" cho từng URL.

Dùng chức năng pred_contrib có sẵn của LightGBM (giá trị SHAP dạng TreeSHAP):
mỗi đặc trưng nhận một mức đóng góp vào điểm của mô hình (thang log-odds).
Đóng góp dương -> đẩy điểm nghi ngờ lên, âm -> kéo điểm xuống.
Không cần cài thêm thư viện shap.

Cách dùng (đứng ở thư mục src/):
    python ml_url/giai_thich.py "hxxp://vietcombank-xacminh[.]top/login"
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from url_features import extract_features  # noqa: E402

TEN_DE_HIEU = {
    "url_length": "Độ dài URL",
    "host_length": "Độ dài tên miền",
    "path_length": "Độ dài đường dẫn",
    "query_length": "Độ dài tham số truy vấn",
    "num_dots": "Số dấu chấm",
    "num_hyphens": "Số dấu gạch ngang trong URL",
    "num_underscores": "Số dấu gạch dưới",
    "num_slashes": "Số dấu gạch chéo",
    "num_at": "Ký tự @",
    "num_qmark": "Số dấu ?",
    "num_equal": "Số dấu =",
    "num_percent": "Số ký tự mã hóa %",
    "num_digits": "Số chữ số trong URL",
    "digit_ratio": "Tỷ lệ chữ số",
    "special_char_ratio": "Tỷ lệ ký tự đặc biệt",
    "subdomain_count": "Số tên miền phụ",
    "host_digit_count": "Số chữ số trong tên miền",
    "host_hyphen_count": "Số dấu gạch ngang trong tên miền",
    "has_ip_address": "Dùng địa chỉ IP",
    "is_shortened": "Link rút gọn",
    "has_port": "Chỉ định cổng riêng",
    "has_punycode": "Tên miền punycode (xn--)",
    "double_slash_in_path": "Có // trong đường dẫn",
    "path_depth": "Số cấp thư mục",
    "longest_token": "Cụm ký tự dài nhất",
    "entropy_url": "Độ lộn xộn ký tự của URL",
    "entropy_host": "Độ lộn xộn ký tự của tên miền",
    "suspicious_keyword_count": "Từ khóa nghi ngờ (login, verify...)",
    "brand_not_in_domain": "Tên thương hiệu nằm sai chỗ",
    "risky_tld": "Đuôi tên miền giá rẻ (.top, .xyz...)",
    "free_hosting": "Hosting/tạo web miễn phí",
    "has_file_ext": "Đuôi file (.php, .html...)",
    "has_www": "Có tiền tố www",
}


def _booster(bundle):
    if "_lgb_booster" in bundle:  # bản Booster dựng lại trong predict._load (tránh lỗi DLL Windows)
        return bundle["_lgb_booster"]
    return bundle["model"].booster_


def giai_thich_diem(url: str, bundle: dict, top: int = 5) -> list[dict]:
    """
    Trả về danh sách `top` đặc trưng ảnh hưởng mạnh nhất tới điểm của URL:
      dac_trung : tên kỹ thuật          ten       : tên dễ hiểu
      gia_tri   : giá trị trong URL     huong     : "Tăng nghi ngờ" / "Giảm nghi ngờ"
      dong_gop  : mức đóng góp (log-odds)
      ty_trong  : tỷ trọng ảnh hưởng (%) so với tổng ảnh hưởng của mọi đặc trưng
    """
    f = extract_features(url)
    X = pd.DataFrame([f])[bundle["features"]].astype(float)
    contrib = np.asarray(_booster(bundle).predict(X, pred_contrib=True))[0][:-1]  # bỏ cột hệ số gốc
    tong = float(np.abs(contrib).sum()) or 1.0
    ket_qua = []
    for i in np.argsort(-np.abs(contrib))[:top]:
        ten = bundle["features"][i]
        c = float(contrib[i])
        ket_qua.append({
            "dac_trung": ten,
            "ten": TEN_DE_HIEU.get(ten, ten),
            "gia_tri": f[ten],
            "huong": "Tăng nghi ngờ" if c > 0 else "Giảm nghi ngờ",
            "dong_gop": round(c, 4),
            "ty_trong": round(abs(c) / tong * 100, 1),
        })
    return ket_qua


def dinh_dang(giai_thich: list[dict]) -> list[str]:
    """Đổi kết quả giải thích thành các dòng chữ để in / hiển thị."""
    return [f"{'▲' if g['dong_gop'] > 0 else '▼'} {g['ten']} = {g['gia_tri']} "
            f"→ {g['huong'].lower()} ({g['ty_trong']}% ảnh hưởng)" for g in giai_thich]


if __name__ == "__main__":
    from predict import _load
    b = _load()
    for u in sys.argv[1:] or ["hxxp://vietcombank-xacminh-taikhoan[.]top/login[.]php",
                              "hxxps://www[.]vietcombank[.]com[.]vn/"]:
        print(u)
        for dong in dinh_dang(giai_thich_diem(u, b)):
            print("   ", dong)
