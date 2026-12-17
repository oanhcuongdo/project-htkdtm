# TV3 – Mô hình phát hiện URL phishing (lexical, offline)

Người thực hiện: Trần Quang Thịnh – Nhóm 09, 65HTTT

## Cài đặt
```bash
pip install -r ml_url/requirements.txt
```

## Chạy lại từ đầu (đứng ở thư mục `src/`)
```bash
# 1. Tải Tranco top-1M tại https://tranco-list.eu (file top-1m.csv), rồi:
python ml_url/build_dataset.py --tranco duong_dan/top-1m.csv
# 2. Huấn luyện + đánh giá + xuất mô hình
python ml_url/train.py
# 3. Thử hàm suy luận
python ml_url/predict.py "hxxp://vietcombank-xacminh[.]top/login"
```

## Phát hiện tên miền giả mạo ký tự gần giống (`lookalike.py`)
Bắt các kiểu giả mạo mà mô hình lexical hay bỏ sót vì URL trông "sạch":
`vietc0mbank` (số thay chữ), `vletcombank` (lệch 1 ký tự), `vietcombank.top`
(đúng tên, sai đuôi), tên miền punycode `xn--`. Khi phát hiện, `check_url` thêm
bằng chứng và nâng điểm tối thiểu (50% nếu lệch ký tự, 75% nếu thay số/punycode/sai đuôi).
```bash
python ml_url/lookalike.py "hxxps://vletcombank[.]com/" "m0m0[.]vn"
```
Đo trên 799 URL lành tính tiếng Việt: chỉ 1 URL bị gắn cờ (vietel.com.vn).

## Giải thích vì sao điểm cao/thấp (`giai_thich.py`)
Dùng `pred_contrib` có sẵn của LightGBM (TreeSHAP) để chỉ ra 5 đặc trưng ảnh hưởng
mạnh nhất tới điểm của từng URL, kèm hướng (tăng/giảm nghi ngờ) và tỷ trọng ảnh hưởng.
Kết quả nằm trong `check_url(url)["giai_thich"]`.
```bash
python ml_url/giai_thich.py "hxxp://vietcombank-xacminh-taikhoan[.]top/login[.]php"
#  ▲ Đuôi tên miền giá rẻ (.top, .xyz...) = 1 → tăng nghi ngờ (15.2% ảnh hưởng)
#  ▲ Số dấu gạch ngang trong tên miền = 2 → tăng nghi ngờ (14.8% ảnh hưởng) ...
```

## Danh sách trắng tên miền chính thức (`whitelist.py`)
URL thuộc tên miền chính thức (ngân hàng, ví điện tử, nhà mạng, sàn TMĐT lớn, đuôi
`.gov.vn`) được hạ điểm xuống tối đa 20% để giảm báo nhầm. Không áp dụng khi URL có `@`,
địa chỉ IP, cổng riêng hoặc nằm trên hosting miễn phí.

| Đo trên 799 URL lành tính tiếng Việt | Trước | Sau |
|---|---|---|
| Bị xếp "Cần kiểm tra" hoặc "Cao" | 21 (2,6%) | 14 (1,8%) |
| Điểm ≥ 0,5 | 8 | 4 |

Kiểm tra an toàn: 0/6.000 URL phishing trong `url_labeled.csv` bị danh sách trắng bỏ qua.
Lưu ý: một vài tên miền trong danh sách (viettelpost, zalopay.com.vn...) được bổ sung sau
khi xem các URL bị báo nhầm trong chính tập 799 URL này, nên con số "Sau" là lạc quan.

## Kiểm tra hàng loạt nhiều URL
```bash
# File .txt mỗi dòng 1 URL (xem mẫu ml_url/vi_du/danh_sach_url_mau.txt)
python ml_url/predict_batch.py ml_url/vi_du/danh_sach_url_mau.txt --out ket_qua.csv
# Hoặc file .csv có cột chứa URL
python ml_url/predict_batch.py du_lieu.csv --cot url --out ket_qua.csv
```
Kết quả được sắp xếp từ mức Cao → Cần kiểm tra → Thấp; URL rỗng/sai định dạng
được ghi "Không hợp lệ" kèm lý do, không làm dừng cả lô.

## Kiểm thử tự động
```bash
pip install pytest
python -m pytest -q ml_url/test_ml_url.py
```

## Bàn giao cho TV5 (web app)
```python
import sys; sys.path.append("src/ml_url")
from predict import check_url
kq = check_url(url_nguoi_dung_nhap)
# kq["diem_nghi_ngo"]  -> 0..1
# kq["muc_do"]         -> "Thấp" / "Cần kiểm tra" / "Cao"
# kq["bang_chung"]     -> list các dấu hiệu ký tự
# kq["khuyen_cao"]     -> lời khuyên hiển thị
# kq["url_hien_thi"]   -> URL đã che (hxxp, [.]), không bấm được
```
`check_url` ném `ValueError` nếu URL rỗng hoặc không tách được tên miền,
web app nên bắt lỗi này để hiển thị thông báo cho người dùng.
Mô hình: `src/models/url_phishing_model.pkl` (LightGBM, 33 đặc trưng, ngưỡng 0,5).

## An toàn
Các file trong `ml_url/` không import `requests`, `socket`, `urllib.request`;
không phân giải DNS, không truy cập URL đích. Dữ liệu URL lưu ở dạng đã che.

## Kết quả chính (tập test tách theo tên miền)
| Mô hình | PR-AUC | Recall | Precision | FPR |
|---|---|---|---|---|
| Luật đơn giản | 0,658 | 0,251 | 0,964 | 0,006 |
| Logistic Regression (baseline) | 0,956 | 0,845 | 0,896 | 0,059 |
| LightGBM (bàn giao) | 0,979 | 0,907 | 0,942 | 0,033 |

Chi tiết xem `reports/ml_url/` và báo cáo Word trong `docs/`.
