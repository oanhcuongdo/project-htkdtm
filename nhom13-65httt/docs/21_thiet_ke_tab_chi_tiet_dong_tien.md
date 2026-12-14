# THIẾT KẾ CHỨC NĂNG TAB "CHI TIẾT DÒNG TIỀN" (CASHFLOW LEDGER & CSV AUDIT)

**Dự án:** Hệ thống Quản lý Tài chính Cá nhân Thông minh tích hợp Thu thập Dữ liệu Tự động, AI phân loại & dự báo, trực quan hóa Apache Superset & Trợ lý Gemini AI  
**Đơn vị thực hiện:** Nhóm 13 — Lớp 65HTTT (Học phần Hệ Thống Kinh Doanh Thông Minh - HTKDTM)  
**Phạm vi triển khai:** Backend FastAPI (`src/backend/api/routers/transactions_routes.py`, `api/main.py`) + Frontend React Portal (`src/frontend/portal/src/pages/CashflowDetailPage.jsx`, `Layout.jsx`, `DataSourcesPage.jsx`, `App.jsx`) + Kiểm thử cô lập dữ liệu (`tests/test_transactions_ledger.py`).

---

## 1. Bối Cảnh & Lý Do Cần Xây Dựng

Hiện tại trong React Portal (`http://localhost:3000`), người dùng có 3 tab chính:
- **Dashboard BI (`/dashboard`):** Xem biểu đồ tổng hợp Apache Superset (cô lập bằng Guest Token + RLS).
- **Trợ lý Gemini AI (`/chat`):** Hỏi đáp bằng ngôn ngữ tự nhiên trên dữ liệu thật.
- **Nguồn Dữ liệu (`/data-sources`):** Upload sao kê Excel/CSV/PDF, quét OCR biên lai, cấu hình Email IMAP và Telegram Bot.

**Điểm còn thiếu thực tế:**
Ngay sau khi người dùng tải lên một file sao kê ngân hàng (`.csv`, `.xlsx`, `.pdf`) ở `/data-sources`, giao diện chỉ hiển thị một hộp tóm tắt 3 con số (*Tổng đọc / Nạp mới / Khử trùng lặp*). Người dùng **chưa có một màn hình sổ chi tiết dòng tiền (Cashflow Ledger)** để:
1. Kiểm chứng ngay từng dòng tiền vào (`INCOME`) – tiền ra (`EXPENSE`) – chuyển nội bộ (`TRANSFER`) vừa được hệ thống bóc tách từ file CSV/Excel/PDF hoặc OCR Telegram.
2. Tra cứu, lọc nhanh theo ngày, tháng, chiều dòng tiền, nguồn nạp, danh mục, từ khóa đối tác/mã tham chiếu hoặc chỉ lọc các giao dịch bị AI đánh dấu bất thường.
3. Xem đầy đủ chi tiết gốc của từng giao dịch (nội dung gốc `raw_description`, mã giao dịch `reference_code`, STK/Ngân hàng gửi–nhận, điểm bất thường `anomaly_score`) và **điều chỉnh lại danh mục thủ công (Human-in-the-Loop)** nếu AI NLP phân loại chưa đúng ý.
4. Xuất file `.csv` sạch các giao dịch đang lọc để đối chiếu hoặc lưu trữ cá nhân.

---

## 2. Mục Tiêu & Nguyên Tắc Thiết Kế

| Tiêu chí | Yêu cầu bắt buộc |
| :--- | :--- |
| **Cô lập đa người dùng (Zero-Trust)** | Mọi API truy vấn, sửa danh mục và xuất CSV đều **bắt buộc JWT (`Depends(get_current_user)`)** và khóa cứng điều kiện `WHERE f.user_id = :uid`. Tuyệt đối không trả về hoặc cho phép sửa giao dịch của `user_id` khác. |
| **Liên kết liền mạch sau khi upload CSV** | Ngay trong hộp kết quả upload ở `/data-sources`, bổ sung nút **"Xem chi tiết dòng tiền vừa nạp →"** dẫn thẳng sang `/cashflow?source=CSV` (hoặc `/cashflow?source=PDF`, `/cashflow?source=TELEGRAM`). |
| **Không cần thay đổi cấu trúc bảng DB** | Khai thác trực tiếp dữ liệu đã có sẵn trong `fact_transactions`, `dim_date`, `dim_category`, `dim_account`, `dim_merchant` (bao gồm các cột đối tác `counterparty_*` và các cột chi tiết biên lai vừa thêm ở migration `20261130_add_receipt_details.sql`). |
| **Đồng bộ ngôn ngữ thiết kế Brand Estonia** | Sử dụng đúng bảng màu `Estonian Blue (#0030DE)` + `Boulders (#FFFFFF / #F1F5F9 / #CBD5E1 / #0F172A)`, thẻ *Limestone*, font `Be Vietnam Pro` / `Plus Jakarta Sans` / `JetBrains Mono`, bật `tabular-nums-vnd` để toàn bộ cột tiền tệ thẳng hàng tuyệt đối. |
| **Hiệu năng phân trang** | Phân trang phía server (`LIMIT / OFFSET`, mặc định `20` dòng/trang, tối đa `100` dòng/trang) kèm truy vấn tổng hợp (Tổng thu, Tổng chi, Dòng tiền ròng) theo đúng bộ lọc đang áp dụng. |

---

## 3. Luồng Trải Nghiệm Người Dùng (User Flow)

```mermaid
flowchart LR
    A["/data-sources<br/>Upload file CSV / Excel / PDF<br/>hoặc ảnh OCR"] --> B["ETL Pipeline nạp vào<br/>fact_transactions (user_id)"]
    B --> C["Hộp kết quả hiển thị nút<br/>'Xem chi tiết dòng tiền vừa nạp →'"]
    C --> D["/cashflow (Tab mới trên Sidebar)<br/>Tự lọc theo nguồn vừa nạp"]
    D --> E["4 Thẻ KPI động theo bộ lọc<br/>(Tiền vào / Tiền ra / Ròng / Số GD)"]
    D --> F["Bộ lọc đa chiều + Tìm kiếm<br/>+ Xuất CSV sạch"]
    D --> G["Bấm 1 dòng giao dịch →<br/>Ngăn chi tiết (Drawer) & Sửa danh mục"]
```

---

## 4. Thiết Kế API Backend (FastAPI)

Tạo router mới tại `src/backend/api/routers/transactions_routes.py` và đăng ký vào `src/backend/api/main.py` dưới tiền tố `/api/v1/transactions`.

### 4.1. `GET /api/v1/transactions` — Danh sách & Tổng hợp Dòng tiền Chi tiết
- **Xác thực:** Bắt buộc `Authorization: Bearer <JWT>` (`Depends(get_current_user)`).
- **Tham số truy vấn (Query Parameters):**

| Tham số | Kiểu | Mặc định | Mô tả |
| :--- | :--- | :---: | :--- |
| `page` | `int` ($\ge 1$) | `1` | Trang hiện tại |
| `page_size` | `int` (`1..100`) | `20` | Số dòng mỗi trang |
| `direction` | `str` (tùy chọn) | `""` | `INCOME`, `EXPENSE`, hoặc `TRANSFER` |
| `source_type` | `str` (tùy chọn) | `""` | `CSV`, `PDF`, `EMAIL`, `TELEGRAM`, `MANUAL` |
| `category_id` | `int` (tùy chọn) | `None` | Lọc theo mã danh mục trong `dim_category` |
| `date_from` | `str` (`YYYY-MM-DD`) | `None` | Ngày bắt đầu |
| `date_to` | `str` (`YYYY-MM-DD`) | `None` | Ngày kết thúc |
| `search` | `str` (tùy chọn) | `""` | Tìm không phân biệt hoa thường trên `clean_description`, `raw_description`, `counterparty_name`, `counterparty_bank`, `reference_code`, `account_name` |
| `only_anomalies` | `bool` | `false` | Chỉ hiển thị các giao dịch AI đánh dấu `is_anomaly = TRUE` |
| `include_internal` | `bool` | `true` | Có hiển thị dòng chuyển khoản nội bộ (`is_internal_transfer = TRUE`) để đối soát sao kê hay không |
| `sort_by` | `str` | `"date_desc"` | `date_desc`, `date_asc`, `amount_desc`, `amount_asc` |

- **Cấu trúc JSON trả về:**
  ```json
  {
    "user_id": 1,
    "pagination": {
      "page": 1,
      "page_size": 20,
      "total_items": 83,
      "total_pages": 5
    },
    "summary": {
      "total_income": 15200000.0,
      "total_expense": 9453200.0,
      "net_cashflow": 5746800.0,
      "internal_transfer_total": 1000000.0,
      "anomaly_count": 2,
      "transaction_count": 83
    },
    "items": [
      {
        "transaction_id": 701,
        "full_date": "2026-10-21",
        "hour": 14,
        "day_name": "Thứ Tư",
        "amount": -6053200.0,
        "abs_amount": 6053200.0,
        "direction": "EXPENSE",
        "category_id": 10,
        "category_name": "Chuyển khoản cá nhân",
        "parent_category": "Khác",
        "counterparty_name": "HA KIEU LIEN",
        "counterparty_account_mask": "****6868",
        "counterparty_bank": "MB",
        "account_name": "MB Bank Chính",
        "bank_name": "MB",
        "clean_description": "Chuyen khoan toi HA KIEU LIEN",
        "raw_description": "...",
        "reference_code": "FT26294...",
        "source_type": "CSV",
        "is_internal_transfer": false,
        "is_anomaly": true,
        "anomaly_score": 0.9125,
        "sender_bank_name": null,
        "receiver_bank_name": "MB",
        "sender_account_number": null,
        "receiver_account_number": null,
        "transaction_type": null,
        "transaction_message": null,
        "transaction_status": null,
        "created_at": "2026-11-25T04:12:00+00:00"
      }
    ]
  }
  ```

> **Lưu ý tính toán chính xác cho `summary`:**
> - `total_income` chỉ cộng các dòng `direction = 'INCOME' AND is_internal_transfer = FALSE`.
> - `total_expense` chỉ cộng `ABS(amount)` của các dòng `direction = 'EXPENSE' AND is_internal_transfer = FALSE`.
> - `net_cashflow = total_income - total_expense` — nhất quán 100% với Dashboard BI và Trợ lý Gemini AI.

### 4.2. `GET /api/v1/transactions/categories` — Danh sách Danh mục & Nguồn có sẵn
- **Xác thực:** Bắt buộc JWT (`Depends(get_current_user)`).
- Trả về danh sách danh mục từ `dim_category` (`category_id`, `category_name`, `parent_category`, `category_type`) và thống kê số lượng giao dịch theo từng `source_type` của riêng `current_user["user_id"]` để điền vào dropdown bộ lọc.

### 4.3. `PATCH /api/v1/transactions/{transaction_id}/category` — Sửa nhanh Danh mục Giao dịch (Human-in-the-Loop)
- **Xác thực:** Bắt buộc JWT (`Depends(get_current_user)`).
- **Body:** `{ "category_id": 3 }`
- **Kiểm tra bảo mật & hợp lệ:**
  - Xác nhận `category_id` tồn tại trong `dim_category` (nếu không $\rightarrow$ `400 Bad Request`).
  - Thực thi `UPDATE fact_transactions SET category_id = :cid WHERE transaction_id = :tid AND user_id = :uid RETURNING transaction_id`.
  - Nếu không có dòng nào khớp `user_id` hiện tại $\rightarrow$ `404 Not Found` (tuyệt đối không thể sửa giao dịch của tài khoản khác).

### 4.4. `GET /api/v1/transactions/export` — Xuất file CSV sạch theo bộ lọc hiện tại
- **Xác thực:** Bắt buộc JWT (`Depends(get_current_user)`).
- Nhận cùng bộ tham số lọc như `GET /api/v1/transactions` (tối đa `5,000` dòng/lần xuất).
- Trả về luồng `text/csv; charset=utf-8-sig` (có UTF-8 BOM để mở trực tiếp trên Microsoft Excel không bị lỗi font tiếng Việt).

---

## 5. Thiết Kế Giao Diện Frontend (React Portal — Phong Cách Brand Estonia)

### 5.1. Cập nhật Điều hướng (Sidebar & Routing)
- Trong `src/frontend/portal/src/components/Layout.jsx`: thêm mục thứ 2 trên Sidebar:
  1. `Dashboard BI` (`/dashboard`)
  2. **`Chi tiết Dòng tiền`** (`/cashflow` — icon `ArrowLeftRight` hoặc `ReceiptText`)
  3. `Trợ lý Gemini AI` (`/chat`)
  4. `Nguồn Dữ liệu` (`/data-sources`)
- Trong `src/frontend/portal/src/App.jsx`: khai báo `<Route path="/cashflow" element={<CashflowDetailPage />} />` bên trong `ProtectedRoute`.
- Trong `src/frontend/portal/src/pages/DataSourcesPage.jsx`: sau khi upload sao kê hoặc OCR thành công, hiển thị nút CTA màu `Estonian Blue (#0030DE)`: **"Xem chi tiết dòng tiền vừa nạp →"** dẫn sang `/cashflow?source=CSV` (hoặc `PDF` / `TELEGRAM`).

### 5.2. Bố cục Trang `CashflowDetailPage.jsx`
```text
+---------------------------------------------------------------------------------+
| SỔ CHI TIẾT DÒNG TIỀN & ĐỐI SOÁT SAO KÊ                                         |
| Chi tiết Dòng tiền                                [ ↓ Xuất CSV ] [ ↻ Làm mới ]  |
| ────  ────────────  ────                                                        |
+---------------------------------------------------------------------------------+
| [ TIỀN VÀO (+) ]    [ TIỀN RA (-) ]     [ DÒNG TIỀN RÒNG ]   [ SỐ GIAO DỊCH ]   |
|  +15,200,000 đ       -9,453,200 đ        +5,746,800 đ         83 giao dịch      |
+---------------------------------------------------------------------------------+
| [ 🔍 Tìm đối tác, STK, mã FT, nội dung... ]                                     |
| [ Nguồn: Tất cả ▾ ] [ Chiều: Tất cả ▾ ] [ Danh mục: Tất cả ▾ ]                  |
| [ Từ ngày ] [ Đến ngày ] [ ☑ Chỉ bất thường AI ] [ Xóa bộ lọc ]                 |
+---------------------------------------------------------------------------------+
| Ngày giờ | Chiều | Số tiền (VND) | Đối tác & NH | Danh mục | Nội dung | Nguồn  |
|----------|-------|---------------|--------------|----------|----------|--------|
| 21/10 14h| CHI - |  -6,053,200 đ | HA KIEU LIEN | Chuyển.. | CK toi.. | CSV  ⚠ |
| 20/10 09h| THU + | +10,000,000 đ | CONG TY ABC  | Lương    | Luong T10| CSV    |
| ...      |       |               |              |          |          |        |
+---------------------------------------------------------------------------------+
| Hiển thị 1–20 trên 83 giao dịch                     [ ← Trước ]  1 / 5  [ Sau → ]|
+---------------------------------------------------------------------------------+
```

### 5.3. Ngăn Xem Chi Tiết Giao Dịch (Detail Drawer / Modal)
Khi bấm vào bất kỳ hàng nào trong bảng, mở panel chi tiết trượt bên phải (nền trắng `Ehakivi #FFFFFF`, viền `Hellamaa #CBD5E1`):
- Hiển thị rõ: Số tiền lớn (`tabular-nums-vnd`, xanh lục cho `INCOME`, đỏ thẫm cho `EXPENSE`), Ngày giờ, Chiều giao dịch, Nguồn nạp (`CSV` / `PDF` / `TELEGRAM` / `EMAIL`).
- **Thông tin đối tác & ngân hàng:** Tên đối tác, STK đã che (`****6868`), Ngân hàng; hiển thị thêm thông tin gửi/nhận, mã tham chiếu (`reference_code`), trạng thái nếu có từ sao kê hoặc biên lai OCR.
- **Nội dung chuẩn hóa & Nội dung gốc (`raw_description`)** để dễ đối soát 1-1 với sổ phụ ngân hàng.
- **Cảnh báo AI:** Nếu `is_anomaly = true`, hiển thị thẻ cảnh báo màu `Haapsalu` / `Rose` kèm điểm `anomaly_score`.
- **Chỉnh sửa nhanh Danh mục:** Dropdown chọn danh mục mới + nút **"Lưu danh mục"** gọi `PATCH /api/v1/transactions/{id}/category`, cập nhật ngay tại chỗ mà không cần reload cả trang.

---

## 6. Kế Hoạch Kiểm Thử & Nghiệm Thu

1. **Unit & Security Tests (`src/backend/tests/test_transactions_ledger.py`):**
   - Bắt buộc JWT trên cả 4 endpoint (`GET /transactions`, `/categories`, `/export`, `PATCH /{id}/category`) — thiếu JWT trả về `401 Unauthorized`.
   - Kiểm chứng cô lập dữ liệu đa người dùng: `user_id = 1` không thấy giao dịch của `user_id = 4` và gọi `PATCH` sang `transaction_id` thuộc user khác phải trả `404 Not Found`.
   - Kiểm chứng bộ lọc (`source_type=CSV`, `direction=EXPENSE`, `only_anomalies=true`, `search`), phân trang (`page`, `page_size`) và tính toán `summary` loại trừ đúng `is_internal_transfer`.
   - Kiểm chứng xuất CSV có UTF-8 BOM (`\ufeff`) và đủ tiêu đề cột tiếng Việt.
2. **Kiểm thử E2E trên Docker (`htkdtm_backend` + `htkdtm_portal`):**
   - Đăng nhập bằng `demo@finance.local` (`user_id = 1`) và `s1@gmail.com` (`user_id = 4`) $\rightarrow$ xác nhận danh sách chi tiết dòng tiền của 2 tài khoản hoàn toàn khác nhau và khớp đúng tổng thu/chi trên Dashboard BI.
   - Upload 1 file sao kê CSV/Excel mẫu $\rightarrow$ bấm nút **"Xem chi tiết dòng tiền vừa nạp →"** $\rightarrow$ hiển thị ngay các dòng vừa nạp, thử lọc, mở Drawer xem chi tiết, đổi danh mục và tải file CSV sạch thành công.

---

## 7. Trình Tự Thực Hiện Sau Khi Duyệt Thiết Kế

1. Tạo `src/backend/api/routers/transactions_routes.py` và gắn router vào `src/backend/api/main.py`.
2. Viết và chạy kiểm thử `src/backend/tests/test_transactions_ledger.py` trong `htkdtm_backend`.
3. Tạo `src/frontend/portal/src/pages/CashflowDetailPage.jsx`, cập nhật `Layout.jsx`, `App.jsx` và bổ sung nút điều hướng nhanh trên `DataSourcesPage.jsx`.
4. Kiểm thử biên dịch Vite (`npm run build`), cập nhật container `htkdtm_portal` và xác minh thực tế qua trình duyệt/API trên cổng `:3000`.
