# Chính sách dữ liệu DEMO và Nền tảng RLS cho Dashboard Thu mua

## 1. Chính sách dữ liệu DEMO cho Thu mua (chưa nạp vào `cafeflow_unified`)

- **Nguyên tắc tách biệt:** `cafeflow_unified` hiện chỉ chứa 105 quan sát ICO thật (`2026-11-02..30`) và chưa có tỷ giá VCB thật có `raw_document`. Tuyệt đối không sao chép fixture `example.test` (`2026-12-01`, `140.27`) hoặc FX fixture vào `dw_price_observation` / `dw_fx_observation` của `cafeflow_unified`.
- **Luồng demo có kiểm soát:**
  1. Giai đoạn trước khi có VCB thật, dashboard `cafeflow-thu-mua` tiếp tục chạy trên DB cô lập `cafeflow_procurement_demo` (`dbs.id=2`).
  2. Khi kiểm thử end-to-end luồng Thu mua (tạo kế hoạch -> tính chi phí -> lưu snapshot -> so sánh ngân sách -> sinh/phân công cảnh báo), sử dụng môi trường sandbox riêng (`cafeflow_procurement_demo` hoặc DB kiểm thử riêng), gắn nhãn `[DEMO]` rõ ràng và không sửa các `ScenarioSnapshot` bất biến đã lưu.

## 2. Nền tảng RLS cho Dashboard Thu mua (`0005_procurement_alerts_rls_owner`)

Migration `procurement.0005_procurement_alerts_rls_owner` bổ sung:

1. **`reporting.v_procurement_alerts.plan_owner_id`:** Nối `scenario.plan_id -> procurement_purchaseplan.owner_id`, giữ nguyên thứ tự 12 cột cũ và bảo toàn grain **mỗi cảnh báo đúng 1 dòng** (không nhân bản).
2. **`reporting.superset_user_mapping` & `reporting.v_rls_identity`:** Ánh xạ tường minh `superset_username -> (django_user_id, role_scope, is_active)`, không suy diễn từ việc trùng username và không cấp quyền `SELECT` bảng `auth_user` cho Superset.

### Quy tắc RLS trên Superset (áp dụng khi chuyển sang DB thật)

- **Admin (`role_scope = 'admin'`):** Xem toàn bộ kế hoạch và cảnh báo Thu mua.
- **Analyst (`role_scope = 'analyst'`):**
  - Trên `v_procurement_plan_summary`: `plan_owner_id IN (SELECT django_user_id FROM reporting.v_rls_identity WHERE superset_username = '{{ current_username() }}' AND role_scope = 'analyst')`
  - Trên `v_procurement_alerts`: `(plan_owner_id IN (...) OR assignee_id IN (...))`
- **Tài khoản chưa ánh xạ / Builder (`trang_bi`) / bị vô hiệu hóa:** Trả **0 dòng** (từ chối mặc định). Không dùng filter dashboard thông thường thay thế RLS.

## 3. Kiểm chứng vận hành & hạng mục còn chờ Hiếu / Hiệp

- **Replay ICO:** Cả 2 lần replay `I-CIP_11.2026.pdf` (`110.373` bytes, SHA-256 `fc7022a4...`) đều là replay nội bộ (`raw_document.first_collected_at = 2026-12-13`), không phải 2 ngày thu thập theo lịch n8n.
- **Chỉ số chất lượng `42/42`:** Phản ánh 21 ngày dữ liệu x 2 lượt chạy (`rows_received=21 x 2`), **không phải 42 ngày dữ liệu độc lập**.
- **Hạng mục cần bàn giao tiếp:**
  - **Hiệp:** Dữ liệu VCB thật có `raw_document`, Giacaphe và corpus 60 tin thật kèm `permission_ref`.
  - **Hiếu:** Log chạy 7 ngày n8n (`R14`) và phối hợp cấu hình/kiểm thử chéo Superset RLS cho tối thiểu 2 tài khoản Analyst trên môi trường chính thức.
