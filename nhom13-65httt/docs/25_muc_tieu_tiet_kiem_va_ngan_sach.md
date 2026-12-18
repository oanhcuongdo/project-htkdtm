# 25. Đặc tả Thiết kế: Tiến độ Ngân sách Tháng & Mục tiêu Tiết kiệm (Budget Progress & Savings Goals)

## 1. Mục tiêu Nghiệp vụ
Nâng cấp hệ thống từ **theo dõi quá khứ (Descriptive)** sang **hoạch định và kiểm soát mục tiêu tài chính cá nhân (Prescriptive Planning)**:
1. **Giám sát Tiến độ Ngân sách Tháng trực quan (Live Monthly Budget Tracker):**
   - Tự động đối chiếu chi tiêu thực tế trong tháng (`fact_transactions` của riêng `user_id`, loại trừ chuyển khoản nội bộ) với hạn mức `monthly_budget` của từng danh mục chi tiêu.
   - Phân ngưỡng cảnh báo trực quan 3 mức:
     - **An toàn (`SAFE`)**: `< 75%` hạn mức (thanh tiến độ màu Xanh).
     - **Sắp chạm trần (`WARNING`)**: `75% – 99.9%` hạn mức (thanh tiến độ màu Vàng cam).
     - **Vượt ngân sách (`OVER_BUDGET`)**: `>= 100%` hạn mức (thanh tiến độ màu Đỏ).
2. **Quản lý Mục tiêu Tiết kiệm & Dự báo Cán đích (Savings Goals & ETA Projection):**
   - Người dùng tự tạo các mục tiêu tiết kiệm riêng (VD: *Quỹ dự phòng 6 tháng*, *Mua laptop mới*, *Du lịch hè*), đặt số tiền mục tiêu, số tiền hiện có và hạn hoàn thành (`target_date`).
   - Hỗ trợ ghi nhận lịch sử **Nạp tiền (+)** hoặc **Rút tiền (-)** vào từng mục tiêu (`goal_contributions`) có ghi chú minh bạch.
   - **Dự báo AI theo tốc độ tiết kiệm thực tế:** Tính mức tiết kiệm ròng trung bình/tháng trong 3 tháng gần nhất của chính user từ `fact_transactions` để dự báo **số tháng dự kiến hoàn thành (`estimated_months_to_goal`)** và **mức cần trích mỗi tháng (`required_monthly_saving`)** để kịp `target_date`.
3. **Tích hợp Trợ lý Chat AI Gemini (Function Calling Tool #8):**
   - Bổ sung tool Read-Only `get_budget_progress_and_savings_goals` cho Gemini AI trả lời chính xác bằng số liệu thật các câu hỏi như: *"Tháng này danh mục nào sắp vượt ngân sách?"* hoặc *"Mục tiêu quỹ dự phòng của tôi còn thiếu bao nhiêu tiền?"*.

---

## 2. Thiết kế Cơ sở dữ liệu
Migration: `src/database/migrations/20261217_savings_goals.sql`

### Bảng 1: `savings_goals`
| Cột | Kiểu dữ liệu | Ý nghĩa |
| :--- | :--- | :--- |
| `goal_id` | `BIGSERIAL PRIMARY KEY` | Mã định danh mục tiêu |
| `user_id` | `INT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE` | Cô lập tuyệt đối theo từng người dùng |
| `goal_name` | `VARCHAR(150) NOT NULL` | Tên mục tiêu (VD: *Quỹ dự phòng 20 triệu*) |
| `target_amount` | `NUMERIC(15, 2) NOT NULL CHECK (target_amount > 0)` | Số tiền mục tiêu (VND) |
| `current_amount` | `NUMERIC(15, 2) NOT NULL DEFAULT 0 CHECK (current_amount >= 0)` | Số tiền đã tích lũy được (VND) |
| `target_date` | `DATE` | Ngày dự kiến hoàn thành (tùy chọn) |
| `linked_account_id` | `INT REFERENCES dim_account(account_id) ON DELETE SET NULL` | Tài khoản ngân hàng/ví gắn kèm (tùy chọn) |
| `status` | `VARCHAR(20) NOT NULL DEFAULT 'ACTIVE'` | `ACTIVE` / `COMPLETED` / `PAUSED` |
| `notes` | `TEXT` | Ghi chú mục tiêu |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | Thời điểm tạo và cập nhật |

### Bảng 2: `goal_contributions`
| Cột | Kiểu dữ liệu | Ý nghĩa |
| :--- | :--- | :--- |
| `contribution_id` | `BIGSERIAL PRIMARY KEY` | Mã giao dịch nạp/rút mục tiêu |
| `goal_id` | `BIGINT NOT NULL REFERENCES savings_goals(goal_id) ON DELETE CASCADE` | Mục tiêu tương ứng |
| `user_id` | `INT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE` | Cô lập theo user |
| `amount` | `NUMERIC(15, 2) NOT NULL` | Dương (`>0`) là nạp vào quỹ, âm (`<0`) là rút ra |
| `note` | `VARCHAR(255)` | Ghi chú đợt nạp/rút |
| `contributed_at` | `TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP` | Thời điểm thực hiện |

---

## 3. Thiết kế Module Backend & API
1. **Động cơ phân tích:** `src/backend/ai_service/planning/goals_engine.py`
   - `compute_monthly_budget_progress(db, user_id, year=None, month=None)`: tổng hợp tiến độ ngân sách từng danh mục chi tiêu trong tháng được chọn (mặc định là tháng mới nhất có dữ liệu hoặc tháng hiện tại).
   - `compute_user_avg_monthly_savings(db, user_id, lookback_months=3)`: tính tốc độ tiết kiệm ròng trung bình/tháng từ dữ liệu giao dịch thật.
   - `enrich_goal_projection(goal_row, avg_monthly_savings)`: tính `% hoàn thành`, `remaining_amount`, `required_monthly_saving` (nếu có `target_date`), `estimated_months_to_goal`, và đánh giá `on_track`.
2. **FastAPI Router:** `src/backend/api/routers/goals_routes.py` (toàn bộ bắt buộc JWT & khóa `user_id`):
   - `GET /api/v1/planning/budget-progress?year=&month=` — tiến độ ngân sách tháng theo từng danh mục.
   - `GET /api/v1/planning/goals` — danh sách mục tiêu tiết kiệm kèm dự báo tiến độ & lịch sử nạp gần nhất.
   - `POST /api/v1/planning/goals` — tạo mục tiêu tiết kiệm mới.
   - `PUT /api/v1/planning/goals/{goal_id}` — sửa tên, số tiền mục tiêu, ngày đích hoặc trạng thái.
   - `POST /api/v1/planning/goals/{goal_id}/contribute` — nạp (`+`) hoặc rút (`-`) tiền vào mục tiêu (tự động chuyển `COMPLETED` khi `current_amount >= target_amount`).
   - `DELETE /api/v1/planning/goals/{goal_id}` — xóa mục tiêu thuộc quyền sở hữu user.
3. **Gemini AI Tool:** `get_budget_progress_and_savings_goals` trong `src/backend/ai_service/chat_agent/gemini_agent.py`.

---

## 4. Thiết kế Giao diện React Portal
1. **`src/frontend/portal/src/components/planning/BudgetProgressPanel.jsx`:**
   - Thanh tiến độ ngân sách tháng trực quan theo 3 mức màu (Xanh / Vàng / Đỏ), bộ chọn tháng/năm và thẻ tổng hợp `Đã chi / Tổng ngân sách tháng`.
2. **`src/frontend/portal/src/pages/SavingsGoalsPage.jsx` (`/goals`):**
   - Khu vực trên: Nhúng `BudgetProgressPanel` cho phép theo dõi toàn cảnh ngân sách tháng.
   - Khu vực chính: Danh sách **Mục tiêu Tiết kiệm** dạng thẻ Brand Estonia với thanh tiến độ %, tốc độ dự kiến cán đích, lịch sử nạp gần nhất, nút **+ Nạp / Rút tiền**, **Sửa**, **Xóa** và **+ Tạo mục tiêu mới**.
3. **Điều hướng:** Gắn mục **Mục tiêu & Ngân sách (`/goals`)** trong `Layout.jsx` và `App.jsx`.
