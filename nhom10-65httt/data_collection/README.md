# Thu thập và tiền xử lý dữ liệu – Trịnh Thị Vân

Phần việc theo phân công: **thu thập dữ liệu khách sạn, tìm kiếm nguồn dữ liệu và tiền xử lý dữ liệu** (Đề cương mục 4, 5.1; `danhsachnhom.md`).

Thư mục này bổ trợ cho hệ thống đã tích hợp của nhóm (Supabase + `src/backend`), không thay đổi mã nguồn chung.

## Nội dung

| Tệp | Mô tả |
| :--- | :--- |
| `data_sources.md` | Khảo sát và danh mục nguồn dữ liệu, giấy phép, giới hạn |
| `data_dictionary.md` | Từ điển dữ liệu các bảng Supabase và tệp đã xử lý |
| `data_processing.md` | Quy trình thu thập → làm sạch → nạp dữ liệu, quy tắc chất lượng |
| `scripts/clean_hcmc_register.py` | Làm sạch danh mục cơ sở lưu trú TP.HCM (dữ liệu mở, CC0) |
| `scripts/xlsx_to_ingest_json.py` | Chuyển giá thu thập thủ công sang JSON cho `src/backend/ingest-prices.js` |
| `raw/price_collection.xlsx` | Mẫu ghi nhận giá phòng quan sát (điền thủ công) |
| `processed/hcmc_hotels_clean.csv` | 293 cơ sở lưu trú sau làm sạch |
| `processed/hcmc_duplicates.csv` | 15 dòng trùng đã gộp |
| `processed/hcmc_cleaning_log.md` | Nhật ký xử lý và thống kê chất lượng |
| `ai_price_capture.md` | Thu thập giá bằng AI từ ảnh chụp màn hình: giải pháp, so sánh phương pháp, giới hạn |
| `evaluation/` | Script đánh giá và so sánh 3 phương pháp trích xuất giá (Precision, Recall, F1) |

## Chạy

```bash
cd nhom10-65httt/data_collection
python scripts/clean_hcmc_register.py        # chỉ cần Python 3, không cài thêm
pip install openpyxl
python scripts/xlsx_to_ingest_json.py        # khi đã điền giá vào raw/price_collection.xlsx
```

## Kết quả chính

- Danh mục TP.HCM: 308 dòng nguồn → **293 cơ sở**; 15 dòng trùng; 12 tên có khoảng trắng thừa; 1 dòng thiếu đơn vị chủ quản.
- Phát hiện **6 nhóm tên gần trùng** (chỉ khác tiền tố "Khách sạn" hoặc viết hoa), cần nhóm kiểm tra trước khi nạp.
- Giá phòng, doanh thu, công suất trong hệ thống hiện là **dữ liệu ước tính** (`src/database/supabase/estimated_*.sql`), chưa phải dữ liệu thu thập thực tế.
