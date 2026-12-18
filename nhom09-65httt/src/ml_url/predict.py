"""
TV3 - Hàm suy luận bàn giao cho TV5 (web app tra cứu URL).

Cách dùng:
    from predict import check_url
    kq = check_url("hxxp://vietcombank-xacminh[.]top/login")
    print(kq)

Hoặc chạy dòng lệnh:
    python ml_url/predict.py "http://vi-du[.]xyz/login"

AN TOÀN: hàm chỉ phân tích chuỗi ký tự của URL. Không gửi HTTP request,
không phân giải DNS, không mở trang đích. Kết quả là MỨC NGHI NGỜ để
tham khảo, không phải kết luận chắc chắn URL an toàn hay lừa đảo.
"""
import os
import sys

import lightgbm as lgb  # Import trước joblib/pandas để tránh xung đột khởi tạo DLL trên Windows
import joblib
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from giai_thich import giai_thich_diem  # noqa: E402
from lookalike import check_lookalike  # noqa: E402
from url_features import defang, explain, extract_features, parse, refang  # noqa: E402
from whitelist import DIEM_TOI_DA, la_ten_mien_chinh_thuc  # noqa: E402

MODEL_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          "models", "url_phishing_model.pkl")
_bundle = None


def _load():
    global _bundle
    if _bundle is None:
        _bundle = joblib.load(MODEL_PATH)
        model = _bundle.get("model")
        if hasattr(model, "_Booster") and hasattr(model, "booster_"):
            # Tái tạo Booster từ model_str để tránh access violation khi unpickle khác phiên bản
            _bundle["_lgb_booster"] = lgb.Booster(model_str=model.booster_.model_to_string())
    return _bundle


def validate_url(url) -> str:
    """
    Kiểm tra và chuẩn hóa chuỗi URL đầu vào trước khi đưa vào mô hình.

    - Bỏ khoảng trắng thừa ở hai đầu.
    - Báo lỗi ValueError nếu chuỗi rỗng, không phải chuỗi, hoặc không tách
      được tên miền (host), tránh việc mô hình chấm "Thấp" cho đầu vào rác.
    """
    if url is None or not isinstance(url, str):
        raise ValueError("URL phải là một chuỗi ký tự.")
    url = url.strip()
    if not url:
        raise ValueError("URL rỗng, vui lòng nhập URL cần kiểm tra.")
    _, _, host, _ = parse(url)
    if not host:
        raise ValueError("Không tách được tên miền từ URL đã nhập.")
    return url


def muc_do_va_khuyen_cao(p: float) -> tuple[str, str]:
    """Đổi điểm nghi ngờ thành mức độ và lời khuyên hiển thị."""
    if p >= 0.7:
        return "Cao", ("URL có nhiều dấu hiệu giống trang lừa đảo. Không nhập mật khẩu, OTP, thông tin thẻ. "
                       "Hãy tự gõ địa chỉ chính thức của tổ chức hoặc tra cứu tại canhbao.khonggianmang.vn.")
    if p >= 0.3:
        return "Cần kiểm tra", ("Chưa đủ cơ sở kết luận. Nên kiểm tra kỹ tên miền, nguồn gửi link "
                                "và đối chiếu với kênh chính thức trước khi truy cập.")
    return "Thấp", ("Ít dấu hiệu nghi ngờ trong chuỗi URL, nhưng mô hình vẫn có thể bỏ sót. "
                    "Vẫn cần cảnh giác nếu trang yêu cầu đăng nhập hoặc chuyển tiền.")


def check_url(url: str) -> dict:
    """
    Trả về:
      url_hien_thi : URL đã che (hxxp, [.]) để hiển thị, không bấm được
      diem_nghi_ngo: điểm nghi ngờ cuối cùng (0..1), đã gồm các điều chỉnh bên dưới
      muc_do       : "Thấp" (<0.3) / "Cần kiểm tra" (0.3–0.7) / "Cao" (>=0.7)
      bang_chung   : danh sách dấu hiệu ký tự tìm thấy trong URL
      khuyen_cao   : lời khuyên kiểm tra thêm
      dac_trung    : giá trị đặc trưng đã trích (để debug / hiển thị chi tiết)
      diem_mo_hinh : điểm gốc của mô hình LightGBM, trước khi điều chỉnh
      gia_mao_ten_mien: thông tin nếu nghi tên miền giả mạo ký tự gần giống, ngược lại None
      ten_mien_chinh_thuc: tên miền khớp danh sách trắng (whitelist.py), ngược lại None
      dieu_chinh   : danh sách lý do điểm bị điều chỉnh so với điểm gốc mô hình
      giai_thich   : 5 đặc trưng ảnh hưởng mạnh nhất tới điểm mô hình (xem giai_thich.py)

    Ném ValueError nếu URL rỗng hoặc không hợp lệ (xem validate_url).
    """
    url = validate_url(url)
    b = _load()
    f = extract_features(url)
    X = pd.DataFrame([f])[b["features"]].astype(float)
    if "_lgb_booster" in b:
        p = float(b["_lgb_booster"].predict(X)[0])
    else:
        p = float(b["model"].predict_proba(X)[:, 1][0])

    diem_mo_hinh = p
    bang_chung = explain(url, f)
    dieu_chinh = []

    # Tên miền giả mạo bằng ký tự gần giống: mô hình lexical hay bỏ sót (vletcombank.com,
    # m0m0.vn trông "sạch") -> nâng điểm tối thiểu và ghi rõ lý do.
    gia_mao = check_lookalike(url)
    if gia_mao:
        bang_chung.insert(0, f"Nghi giả mạo tên miền {gia_mao['thuong_hieu']}: {gia_mao['kieu']} "
                             f"(tên miền thật: {gia_mao['ten_mien_chinh_thuc']})")
        san = 0.5 if gia_mao["kieu"].startswith("Gần giống") else 0.75
        if p < san:
            p = san
            dieu_chinh.append(f"Nâng điểm lên {san:.0%} do nghi giả mạo tên miền {gia_mao['thuong_hieu']}")

    # Tên miền chính thức (danh sách trắng): hạ điểm để giảm báo nhầm trang thật.
    chinh_thuc = la_ten_mien_chinh_thuc(url)
    if chinh_thuc and p > DIEM_TOI_DA:
        p = DIEM_TOI_DA
        dieu_chinh.append(f"Hạ điểm xuống {DIEM_TOI_DA:.0%} vì {chinh_thuc} là tên miền chính thức")

    muc, kc = muc_do_va_khuyen_cao(p)
    return {
        "url_hien_thi": defang(refang(url)),
        "diem_nghi_ngo": round(p, 4),
        "muc_do": muc,
        "bang_chung": bang_chung,
        "khuyen_cao": kc,
        "diem_mo_hinh": round(diem_mo_hinh, 4),
        "gia_mao_ten_mien": gia_mao,
        "ten_mien_chinh_thuc": chinh_thuc,
        "dieu_chinh": dieu_chinh,
        "giai_thich": giai_thich_diem(url, b),
        "mo_hinh": f"{b['model_name']} v{b['version']}",
        "dac_trung": f,
    }


if __name__ == "__main__":
    import json
    urls = sys.argv[1:] or [
        "hxxps://www[.]vietcombank[.]com[.]vn/",
        "hxxp://vietcombank-xacminh-taikhoan[.]top/login[.]php",
        "hxxps://allegrolokalnie[.]pl-oferta6664[.]cfd",
        "hxxps://github[.]com/oanhcuongdo/project-htkdtm",
    ]
    for u in urls:
        r = check_url(u)
        r.pop("dac_trung")
        print(json.dumps(r, ensure_ascii=False, indent=2))
