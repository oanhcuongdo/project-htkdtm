# 22. Tích hợp Open Banking API Ngân hàng (SePay) — REST API Pull & Webhook Thời gian thực

## 1. Mục tiêu
Nâng cấp kênh thu thập dữ liệu của hệ thống từ nhập thủ công (CSV/Excel/PDF) sang **kết nối trực tiếp Open Banking API** thông qua nền tảng trung gian **SePay** (hỗ trợ MB Bank, Techcombank, Vietcombank, ACB, VPBank, BIDV, VietinBank, TPBank, Sacombank, OCB, VIB, MSB...), đảm bảo:
- **Không xâm phạm (Read-only)**: Hệ thống không lưu mật khẩu Internet Banking, chỉ dùng API Token chỉ đọc biến động số dư do người dùng tạo trên SePay và mã hóa **Fernet** trong PostgreSQL (`user_data_sources`).
- **Chạy mượt ngay trên `localhost`**: Hỗ trợ kéo giao dịch trực tiếp (**REST API Pull**) từ trang **Nguồn Dữ liệu** mà không cần mở port hay tên miền công khai.
- **Sẵn sàng thời gian thực (Production-ready)**: Hỗ trợ đồng thời **Webhook Push** (`POST /api/v1/webhooks/open-banking/sepay/{user_id}`) có xác thực `Authorization: Apikey <secret>` bằng so sánh hằng thời gian (`hmac.compare_digest`).
- **Chống trùng lặp & Đa tài khoản**: Tự động chuẩn hóa tên ngân hàng (`MB` → `MBBank`, `Vietcombank` → `VCB`, `Techcombank` → `Techcombank`), ẩn danh số tài khoản (`028205890000` → `****0000`), khớp mã tham chiếu (`reference_code` như `FT26350989905206`) để không bị trùng nếu người dùng tải thêm file sao kê CSV/Excel của cùng kỳ.

---

## 2. Kiến trúc Luồng Dữ liệu

```
[Ngân hàng: MB Bank / Techcombank / VCB / ACB]
        │  Biến động số dư (Read-only)
        ▼
   [SePay Platform]
        ├──► (1) REST API Pull: GET my.sepay.vn/userapi/transactions/list (v1)
        │        hoặc GET userapi.sepay.vn/v2/transactions (v2)
        │        └─► POST /api/v1/sources/sepay/sync (JWT + Fernet API Token)
        │
        └──► (2) Real-time Webhook Push (tùy chọn khi có public URL/ngrok)
                 └─► POST /api/v1/webhooks/open-banking/sepay/{user_id} (Apikey)
                              │
                              ▼
             [SePayOpenBankingClient -> RawTransactionDTO]
                              │
                              ▼
        [ETLPipelineRunner: Clean -> Normalize -> AI NLP -> Dedup -> 5 Luật DQ]
                              │
                              ▼
      [PostgreSQL Data Warehouse (fact_transactions, source_type = 'OPEN_BANKING')]
                              │
          ┌───────────────────┼───────────────────┐
          ▼                   ▼                   ▼
   [Chi tiết Dòng tiền]  [Superset BI RLS]   [Trợ lý AI Gemini]
```

---

## 3. Các thành phần đã triển khai
1. **Cơ sở dữ liệu**:
   - Migration `src/database/migrations/20261216_add_open_banking_source.sql` mở rộng `CHECK` constraint cho `fact_transactions.source_type` thêm `'OPEN_BANKING'` và `user_data_sources.source_type` thêm `'OPEN_BANKING_SEPAY'`.
   - Đồng bộ lược đồ chuẩn tại `02_warehouse_star_schema.sql`, `05_multi_user_and_chat.sql` và `init_database.sql`.
2. **Backend Ingestion & API**:
   - `src/backend/ingestion/open_banking/sepay_client.py`: Client tự động tương thích SePay API v1 và v2, chuẩn hóa 24 ngân hàng/ví Việt Nam, ẩn danh hóa STK, và bảo vệ cột `balance_after` (không ghi đè số `0` khi ngân hàng không gửi số dư lũy kế).
   - `src/backend/api/routers/sources_routes.py`: Lưu cấu hình `OPEN_BANKING_SEPAY` mã hóa Fernet, giữ nguyên token cũ nếu người dùng chỉ bật/tắt trạng thái, và che token khi trả ra giao diện.
   - `src/backend/api/routers/open_banking_routes.py`: Cung cấp `POST /api/v1/sources/sepay/sync` và `POST /api/v1/webhooks/open-banking/sepay/{user_id}`.
   - `src/backend/api/routers/transactions_routes.py`: Mở rộng bộ lọc `source_type=OPEN_BANKING`.
3. **Frontend React Portal**:
   - `src/frontend/portal/src/pages/DataSourcesPage.jsx`: Thẻ **1. Kết nối API Ngân hàng trực tiếp (SePay Open Banking)** cho phép dán API Token, bấm **Đồng bộ giao dịch ngay từ SePay**, xem thống kê ETL/5 luật Data Quality và nhảy thẳng sang `/cashflow?source=OPEN_BANKING`.
   - `src/frontend/portal/src/pages/CashflowDetailPage.jsx`: Bổ sung bộ lọc nguồn `API Ngân hàng (SePay)`.

---

## 4. Hướng dẫn kết nối nhanh cho người dùng (3 bước)
1. Trên **SePay** (`my.sepay.vn`) → **Cấu hình Công ty** → **API Access** → nhấn biểu tượng **Sao chép (Copy)** cạnh API Token đang ở trạng thái **Hoạt động** (ví dụ `APItest`).
2. Mở React Portal tại `http://localhost:3000/data-sources` → dán token vào ô **SePay API Token** trong mục **1. Kết nối API Ngân hàng trực tiếp (SePay Open Banking)** → bấm **Đồng bộ giao dịch ngay từ SePay** (hệ thống tự lưu mã hóa Fernet và kéo giao dịch ngay).
3. Nhấn **Xem chi tiết dòng tiền vừa đồng bộ từ SePay** để kiểm tra các giao dịch thật vừa về trong Sổ Chi Tiết Dòng Tiền, sau đó có thể hỏi trực tiếp **Trợ lý AI Gemini** hoặc xem trên **Apache Superset BI**.
