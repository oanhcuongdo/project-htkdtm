# 24. Đặc tả Thiết kế: AI Học từ Chỉnh sửa của Người dùng (Human-in-the-Loop / Personal Rule Engine)

## 1. Bối cảnh & Bài toán thực tế
Trong hệ thống quản lý tài chính cá nhân, mô hình AI phân loại giao dịch tổng quát (`Hybrid Rule-based + TF-IDF + Calibrated LinearSVC`) hoạt động tốt với các chuỗi thương hiệu phổ biến (*Shopee, Grab, Highlands Coffee, EVN...*), nhưng gặp giới hạn cố hữu với **giao dịch chuyển khoản cá nhân P2P**:
- Ví dụ: Cùng một nội dung `"THIEU QUANG GIA BAO chuyen tien"` hoặc chuyển khoản định kỳ cho `"HA KIEU LIEN"`, `"DAO THI THIET"`, mô hình tổng quát không thể biết ngữ cảnh riêng của từng người dùng (tiền trọ, tiền gửi gia đình, tiền ăn nhóm, hay thu nhập hỗ trợ).
- Trước đây, khi người dùng sửa danh mục cho 1 giao dịch trong tab **Chi tiết Dòng tiền (`/cashflow`)**, hệ thống chỉ cập nhật **duy nhất dòng đó** (`fact_transactions.category_id`). Lần sau khi SePay Open Banking / sao kê CSV / OCR nạp giao dịch mới của cùng đối tác, AI lại lặp lại dự đoán sai cũ.

---

## 2. Mục tiêu của cơ chế Human-in-the-Loop (HITL)
Xây dựng tầng **Personal Rule Engine (Động cơ Quy tắc Học từ Người dùng)** cô lập tuyệt đối theo `user_id`, đáp ứng 4 yêu cầu cốt lõi:
1. **Học tức thì từ 1 lần chỉnh sửa (One-Shot Personal Learning):** Khi người dùng sửa danh mục cho một giao dịch, chỉ cần tích chọn **"Ghi nhớ quy tắc cho AI các lần sau"** — hệ thống tự động đề xuất từ khóa đối tác (`COUNTERPARTY`) hoặc nội dung (`DESCRIPTION`) và lưu quy tắc cá nhân.
2. **Áp dụng hồi tố cho dữ liệu lịch sử (Retroactive Re-classification):** Tùy chọn **"Áp dụng ngay cho tất cả giao dịch cũ khớp quy tắc"** giúp sửa hàng loạt hàng chục giao dịch cũ của cùng đối tác chỉ bằng 1 cú nhấp chuột.
3. **Ưu tiên cao nhất trong luồng ETL (Tier-0 Override):** Mọi giao dịch mới về từ **SePay Open Banking (tự động mỗi 1 phút / Webhook)**, **Sao kê CSV/Excel/PDF**, **Email IMAP** hay **Telegram OCR** đều đi qua tầng **Personal Rule Engine** trước khi chạy quy tắc tổng quát và mô hình NLP.
4. **Minh bạch, kiểm soát được & hỗ trợ danh mục tự tạo:** Người dùng xem được danh sách quy tắc AI đã học (kèm số lần áp dụng `hit_count`), tự thêm quy tắc thủ công, chạy áp dụng lại hoặc xóa quy tắc bất kỳ lúc nào — tương thích hoàn toàn với cả danh mục mặc định lẫn danh mục cá nhân người dùng tự tạo trong `/categories`.

---

## 3. Kiến trúc Phân tầng Phân loại 4 Cấp (4-Tier Hybrid Classification)

```
           [Giao dịch mới vào ETLPipelineRunner]
                            │
                            ▼
┌──────────────────────────────────────────────────────────┐
│ Tầng 0 (Ưu tiên cao nhất): Personal Rule Engine (HITL)   │
│ - Khớp theo user_id trong bảng user_category_rules       │
│ - Hỗ trợ không dấu tiếng Việt, phân biệt Thu/Chi         │
│ - Tăng hit_count khi khớp -> trả ngay category_id riêng  │
└───────────────────────────┬──────────────────────────────┘
                            │ (Chưa có quy tắc cá nhân)
                            ▼
┌──────────────────────────────────────────────────────────┐
│ Tầng 1: Rule-based & Merchant Dictionary (DataCleaner)   │
│ - Nhận diện thương hiệu chuẩn (Shopee, Grab, EVN...)     │
└───────────────────────────┬──────────────────────────────┘
                            │ (Không khớp merchant rõ ràng)
                            ▼
┌──────────────────────────────────────────────────────────┐
│ Tầng 2: AI NLP Tiếng Việt (TF-IDF + Calibrated LinearSVC)│
│ - Áp dụng khi độ tin cậy (confidence) >= 0.55            │
└───────────────────────────┬──────────────────────────────┘
                            │ (Độ tin cậy thấp)
                            ▼
┌──────────────────────────────────────────────────────────┐
│ Tầng 3: Danh mục mặc định theo chiều Thu / Chi           │
└──────────────────────────────────────────────────────────┘
```

---

## 4. Thiết kế Cơ sở dữ liệu (`user_category_rules`)
Migration: `src/database/migrations/20261217_hitl_personal_rules.sql`

| Cột | Kiểu dữ liệu | Ý nghĩa |
| :--- | :--- | :--- |
| `rule_id` | `BIGSERIAL PRIMARY KEY` | Mã định danh quy tắc |
| `user_id` | `INT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE` | Cô lập hoàn toàn theo từng người dùng |
| `match_field` | `VARCHAR(30) CHECK IN ('COUNTERPARTY','DESCRIPTION','ANY')` | Trường đối khớp (Tên đối tác / Nội dung / Cả hai) |
| `match_pattern` | `VARCHAR(200) NOT NULL` | Từ khóa hiển thị gốc do người dùng/hệ thống chọn |
| `normalized_pattern` | `VARCHAR(200) NOT NULL` | Chuỗi chuẩn hóa: bỏ dấu tiếng Việt, chữ thường, gọn khoảng trắng |
| `direction` | `VARCHAR(10) NULL CHECK IN ('INCOME','EXPENSE','TRANSFER')` | Khóa theo chiều giao dịch (VD: tiền nhận từ A khác tiền trả cho A) hoặc `NULL` (mọi chiều) |
| `category_id` | `INT NOT NULL REFERENCES dim_category(category_id) ON DELETE CASCADE` | Danh mục đích (mặc định hoặc tự tạo) |
| `priority` | `INT NOT NULL DEFAULT 100` | Độ ưu tiên sắp xếp |
| `hit_count` | `INT NOT NULL DEFAULT 0` | Số giao dịch đã được quy tắc này tự động phân loại |
| `is_active` | `BOOLEAN NOT NULL DEFAULT TRUE` | Bật/tắt quy tắc |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | Thời điểm tạo và cập nhật gần nhất |

**Chỉ mục duy nhất chống trùng quy tắc:**
```sql
CREATE UNIQUE INDEX IF NOT EXISTS uq_user_category_rules_key
    ON user_category_rules (user_id, match_field, normalized_pattern, COALESCE(direction, 'ALL'));
```

---

## 5. Quy tắc Giải quyết Xung đột & Chuẩn hóa Chuỗi
1. **Chuẩn hóa tiếng Việt không dấu (`normalize_pattern`):**
   - `NFKD` + bỏ dấu thanh + chuyển `đ/Đ → d` + chữ thường + thu gọn khoảng trắng.
   - Nhờ vậy quy tắc `"Tiền trọ"` tự khớp cả `"tien tro thang 12"`, `"TIỀN TRỌ"`, `"Chuyen khoan TIEN TRO"`.
2. **Thứ tự ưu tiên khi nhiều quy tắc cùng khớp:**
   - Quy tắc khớp **đúng chiều (`direction IS NOT NULL`)** ưu tiên hơn quy tắc mọi chiều (`direction IS NULL`).
   - Quy tắc theo **`COUNTERPARTY`** ưu tiên hơn **`DESCRIPTION`**, ưu tiên hơn **`ANY`**.
   - Từ khóa **dài hơn (cụ thể hơn)** ưu tiên hơn từ khóa ngắn hơn.
   - Quy tắc có **`priority` cao hơn** / **cập nhật gần nhất** ưu tiên trước.

---

## 6. Thiết kế API Backend
1. **Nâng cấp `PATCH /api/v1/transactions/{transaction_id}/category`** (`transactions_routes.py`):
   - Body mở rộng:
     ```json
     {
       "category_id": 16,
       "remember_rule": true,
       "match_field": "COUNTERPARTY",
       "match_pattern": "HA KIEU LIEN",
       "match_direction": "EXPENSE",
       "apply_to_existing": true
     }
     ```
   - Tự động lưu/cập nhật quy tắc vào `user_category_rules` và (nếu `apply_to_existing = true`) cập nhật đồng loạt các giao dịch lịch sử cùng `user_id` khớp quy tắc.
2. **Nhóm endpoint quản lý quy tắc trong `categories_routes.py`:**
   - `GET /api/v1/categories/rules` — liệt kê toàn bộ quy tắc AI đã học của user đang đăng nhập.
   - `POST /api/v1/categories/rules` — tạo/cập nhật thủ công 1 quy tắc cá nhân (kèm tùy chọn áp dụng ngay cho giao dịch cũ).
   - `POST /api/v1/categories/rules/{rule_id}/apply` — chạy lại quy tắc lên toàn bộ giao dịch lịch sử của user.
   - `DELETE /api/v1/categories/rules/{rule_id}` — xóa quy tắc của user.
3. **Đồng bộ khi xóa danh mục (`DELETE /api/v1/categories/{category_id}`):**
   - Nếu có `replacement_category_id`, tự động chuyển các quy tắc đang trỏ tới danh mục bị xóa sang `replacement_category_id` (hoặc dọn bỏ nếu không còn cần thiết).

---

## 7. Thiết kế Giao diện React Portal
1. **Ngăn đối soát chi tiết trên `/cashflow` (`CashflowDetailPage.jsx`):**
   - Trong khung **Điều chỉnh Danh mục & Dạy AI học (Human-in-the-Loop)**:
     - Checkbox **"Ghi nhớ quy tắc này cho AI các lần sau"** → mở chọn tiêu chí (`Đối tác` / `Nội dung GD` / `Cả hai`) + ô từ khóa gợi ý sẵn + chọn chiều (`Chỉ áp dụng chiều Thu/Chi này` hoặc `Mọi chiều`).
     - Checkbox **"Áp dụng ngay cho tất cả giao dịch cũ khớp quy tắc"**.
     - Phản hồi rõ số giao dịch cũ vừa được AI cập nhật theo quy tắc mới.
2. **Trang Quản lý Danh mục & Ngân sách `/categories` (`CategoriesPage.jsx`):**
   - Bổ sung khu vực **Quy tắc AI đã học từ bạn (Human-in-the-Loop)** hiển thị bảng từ khóa, phạm vi khớp, danh mục đích, số lần đã áp dụng (`hit_count`), nút **+ Thêm quy tắc**, **Áp dụng lại GD cũ** và **Xóa**.

---

## 8. Kế hoạch Kiểm thử (`tests/test_hitl_personal_rules.py`)
1. Kiểm thử chuẩn hóa không dấu tiếng Việt (`Tiền trọ` khớp `CHUYEN TIEN TRO THANG 12`).
2. Kiểm thử thứ tự ưu tiên quy tắc (`COUNTERPARTY` > `DESCRIPTION`, khóa theo chiều `INCOME`/`EXPENSE`, từ khóa dài hơn thắng từ khóa ngắn).
3. Kiểm thử cô lập đa người dùng (`user_id = 1` không ảnh hưởng `user_id = 4`).
4. Kiểm thử API `PATCH /transactions/{id}/category` với `remember_rule=True` + `apply_to_existing=True` và các endpoint CRUD `/api/v1/categories/rules`.
5. Kiểm thử tích hợp trực tiếp trong `ETLPipelineRunner` (giao dịch SePay mới về tự nhận đúng danh mục đã dạy mà không cần sửa tay lại).
