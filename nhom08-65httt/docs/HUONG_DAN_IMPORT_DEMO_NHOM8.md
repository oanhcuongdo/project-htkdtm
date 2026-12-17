# HƯỚNG DẪN IMPORT DỮ LIỆU DEMO DÙNG CHUNG — NHÓM 8 (F8.15)

Áp dụng cho thành viên nhóm 8 sau khi `git pull origin nhom08-65httt` tại commit **`19f65a5`** (hoặc mới hơn).

## 1. Phân loại dữ liệu trong gói

| Loại dữ liệu | Nội dung trong `demo_data_nhom8.json` | Số lượng |
|---|---|---|
| **Dữ liệu thật** | Giá chỉ báo cà phê ICO (`01/09–15/12/2026`) | `380` quan sát |
| **Dữ liệu tham chiếu mở** | World Bank Pink Sheet (`CC BY 4.0`) · Frankfurter FX (`USD/VND`) · Tin NOAA & World Bank OKR | `166` giá · `108` FX · `60` tin · `2` phân tích AI lịch sử |
| **Dữ liệu mô phỏng nghiệp vụ** | Kế hoạch thu mua · Kịch bản chi phí · Quy tắc & cảnh báo vượt ngân sách · Bản tin backend | `3` kế hoạch · `4` snapshot · `1` rule · `2` cảnh báo · `2` audit log · `12` bản tin |
| **Không bao gồm (bảo mật & quyền nguồn)** | `vietcombank`, `giacaphe`, mật khẩu/hash, session, API key, token, credentials n8n | `0` |

## 2. Các bước thực hiện trên Windows PowerShell

> **Lưu ý an toàn:** Luôn tạo **database mới cô lập** (ví dụ `cafeflow_member_demo`), **không** ghi đè hoặc xóa database hiện có.

### Bước 1: Cập nhật mã nguồn mới nhất
```powershell
cd "<duong-dan-repo>\project-htkdtm"
git pull origin nhom08-65httt
```

### Bước 2: Giải nén gói `CafeFlow_DEMO_DATA_NHOM8.zip`
Giải nén vào thư mục tạm ngoài repo, ví dụ `C:\Temp\CafeFlow_Demo_Data\`.

### Bước 3: Tạo database PostgreSQL mới & thiết lập biến môi trường
Tạo database trống tên `cafeflow_member_demo` trên PostgreSQL local của bạn (cổng `5432` hoặc cổng Docker của bạn), sau đó thiết lập biến môi trường trong PowerShell hiện tại:
```powershell
$env:DJANGO_SECRET_KEY = [Guid]::NewGuid().ToString("N")
$env:POSTGRES_HOST = "127.0.0.1"
$env:POSTGRES_PORT = "5432"          # đổi thành cổng PostgreSQL của bạn nếu khác
$env:POSTGRES_DB = "cafeflow_member_demo"
$env:POSTGRES_USER = "postgres"      # hoặc user PostgreSQL của bạn
$env:POSTGRES_PASSWORD = Read-Host "Nhap mat khau PostgreSQL" -AsSecureString | ForEach-Object { [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($_)) }
$env:CAFEFLOW_ASSISTANT_ENABLED = "1"
$env:CAFEFLOW_ASSISTANT_ICO_MAX_AGE_DAYS = "7"
$env:CAFEFLOW_ASSISTANT_VCB_MAX_AGE_HOURS = "24"
```

### Bước 4: Migrate, import dữ liệu và đặt mật khẩu demo
```powershell
cd "<duong-dan-repo>\project-htkdtm\nhom08-65httt\src\backend"
python manage.py migrate
python C:\Temp\CafeFlow_Demo_Data\import_demo_nhom8.py C:\Temp\CafeFlow_Demo_Data\demo_data_nhom8.json
python manage.py changepassword review-admin
python manage.py changepassword review-analyst
```

### Bước 5: Chạy Django và kiểm tra
```powershell
python manage.py runserver 127.0.0.1:18100 --noreload
```
Mở trình duyệt tại `http://127.0.0.1:18100/`:
- **Thị trường & Tỷ giá:** `/market/`, `/market/exchange-rates/`, `/sources/` (`380` ICO + `166` WB Pink Sheet + `108` Frankfurter).
- **Thu mua & Cảnh báo:** Đăng nhập `review-admin` → `/procurement/` (lưu kịch bản vượt ngân sách sẽ tự sinh cảnh báo tại `/alerts/`).
- **Tin & Bản tin:** `/news/` (`60` tin), `/news/35/`, `/briefs/12/`.
- **Assistant:** `/assistant/` (chế độ chỉ đọc, không gọi Gemini).
