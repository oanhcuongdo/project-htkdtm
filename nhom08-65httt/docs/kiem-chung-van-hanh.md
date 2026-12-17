# Checklist vận hành và diễn tập CafeFlow

## Minh chứng ngày 10/12/2026

Mã backend đã chạy là `dc5abf3`. PostgreSQL demo dùng container và volume hiện có. Django của bản hiện tại chạy qua HTTP loopback với một CSDL PostgreSQL cô lập. Dữ liệu nghiệp vụ và tài khoản của ca HTTP là fixture.

| Loại minh chứng | Kết quả |
| --- | --- |
| PostgreSQL demo thật, chỉ đọc | Container báo healthy. Kiểm đếm 205 quan sát giá và 52 quan sát tỷ giá. DB mới có hai migration market; chưa có các bảng Tin, bản tin và snapshot thu mua. Không chạy migrate trên demo. |
| Django và PostgreSQL cô lập | Áp dụng đủ migration, `migrate --check` và `manage.py check` đạt. Tổng quan, thị trường, tỷ giá và CSS trả HTTP 200. |
| Thiếu dữ liệu và quyền qua HTTP | Giá và FX trả tập rỗng trước khi nạp fixture. Khách bị chặn ở API riêng; Tin chuyển sang trang đăng nhập. Analyst đăng nhập thật qua HTTP, đọc danh sách Tin rỗng và nhận 404 cho bài không tồn tại. Tài khoản ngoài nhóm nhận 403. POST tạo kế hoạch thiếu CSRF nhận 403. |
| Thu mua, xử lý và lịch sử qua HTTP | Kịch bản mẫu tính **80.495.801 VND**, cao hơn ngân sách **495.801 VND**. Snapshot đọc lại nguyên vẹn. Chạy rule nội bộ hai lần dùng cùng cảnh báo. Admin phân công, Analyst chuyển trạng thái, phiên bản cũ nhận 409. Bỏ giao thu hồi quyền đọc cả chi tiết lẫn lịch sử tổng hợp. Admin xử lý và gửi lại cùng yêu cầu mà không tăng số mục lịch sử. |
| Fallback và tích hợp chưa cấu hình | CRM tắt trả 503 cho tìm tổ chức. Endpoint ICO thiếu token trả 503 và không gọi nguồn. Transport AI mock trả JSON lỗi; bản tin lưu bản do backend sinh, đọc qua HTTP và loại cảnh báo ngân sách riêng. |
| Phục hồi cô lập | Khởi động lại PostgreSQL cô lập. Sau khi `pg_isready` báo sẵn sàng, API giá trở lại HTTP 200 mà không khởi động lại Django. Chưa ghi nhận mã HTTP trong khoảng PostgreSQL dừng. PostgreSQL demo vẫn healthy. |
| Kiểm thử tự động kế thừa | **367/367 backend** tại cùng SHA kỹ thuật, chạy ở phiên hồi quy trước. Không cộng số liệu này vào ca HTTP. |

### Lỗi phát hiện trong CF-011D

- **FX thiếu raw.** Lượt diễn tập tại `15316ee` tái hiện HTTP 500 khi một quan sát FX có giá và kỳ hợp lệ nhưng `run.raw_document = NULL`. Serializer đọc trực tiếp `run.raw_document.content_hash`, trong khi quan hệ raw cho phép rỗng. Bản sửa giữ nguyên hash có sẵn và trả JSON `null` khi thiếu raw hoặc hash rỗng. Schema và collector giữ nguyên.

### Hồi quy API FX sau bản sửa

Dùng cùng ba quan sát fixture trên một PostgreSQL cô lập để gọi HTTP vào Django trước và sau bản sửa. Trước sửa chạy mã tại `cb8de35`. Giữ nguyên nguồn, kỳ, loại tỷ giá và giá trị, rồi so sánh từng kết quả và danh sách chung.

| Fixture tại `GET /api/v1/exchange-rates/?rate_type=sell` | Trước sửa | Sau sửa |
| --- | --- | --- |
| USD có raw và hash | `200`, hash đã lưu | `200`, cùng hash |
| EUR thiếu tài liệu raw | `500` | `200`, `content_hash: null` |
| JPY có raw nhưng hash rỗng | `200`, `content_hash: ""` | `200`, `content_hash: null` |
| Danh sách chứa cả ba quan sát | `500` | `200`, trả đủ ba dòng |

Bản sửa `81b127d` đạt **8/8 test FX** và **369/369 test backend** trên PostgreSQL cô lập. So với 367/367 tại `dc5abf3`, bộ test tăng một ca scorer AI và một ca hồi quy FX. Django system check, `makemigrations --check --dry-run` và `migrate --check` đạt. PostgreSQL demo và volume giữ nguyên.

## Checklist trước buổi diễn tập

- [ ] Ghi SHA backend, cổng loopback, tên DB, trạng thái container, health check và các migration đã áp dụng. Kiểm tra mount và dung lượng đĩa. Dùng `pg_isready` cùng một truy vấn chỉ đọc để xác nhận DB đích.
- [ ] Với môi trường diễn tập được duyệt, kiểm tra `docker compose config --quiet db web`, `python manage.py check` và `python manage.py migrate --check`. Lệnh start web mặc định có migrate; chỉ dùng trên DB được phép cập nhật schema.
- [ ] Hồi quy FX trên DB riêng với đủ ba tình huống raw/hash. Đọc cả kết quả đã lọc và danh sách trộn, kiểm tra `null` chỗ thiếu, nguyên vẹn hash đã lưu và không mất quan sát.
- [ ] Chuẩn bị tài khoản Admin, Analyst, Analyst được giao và tài khoản ngoài nhóm. Tách tài khoản, DB và dữ liệu diễn tập khỏi demo được bảo toàn; ghi nhãn fixture trên minh chứng.
- [ ] Chốt nguồn Tin và quyền hiển thị/xử lý, transport và model AI, dashboard Superset và quyền Analyst. Thiếu điều kiện nào thì đánh dấu luồng đó còn mở.

## Kịch bản và minh chứng cần giữ

| Mốc | Thao tác diễn tập và bằng chứng cần giữ |
| --- | --- |
| CF-011A / CF-011D | Mở giá thật, đối chiếu ngày/đơn vị và nguồn, kiểm tra lịch sử thu và KPI SQL. Trên DB riêng, lặp một đầu vào và kiểm tra raw, số đếm, trạng thái cùng dashboard. Cần dashboard Superset và quyền thực tế trước khi chốt. |
| CF-011B / CF-011D | Khi là Analyst, tạo kế hoạch và snapshot; Admin phân công; Analyst xử lý; Admin thử bỏ giao và kiểm tra quyền. Ghi mã HTTP, ID snapshot/cảnh báo và số dòng lịch sử đã được phép xem. |
| CF-011C / CF-011D | Dùng tin có quyền sử dụng hoặc fixture có nhãn. Kiểm chứng dẫn chứng qua Tin, bản tin và thao tác thủ công. Với fixture, mô phỏng lỗi AI, giữ đầu ra fallback và đánh dấu rõ transport mock. |
| CF-011E | Lỗi FX thiếu raw đã được tái hiện và bản sửa đã qua kiểm chứng HTTP cô lập. Đính kèm kết quả hồi quy và đối chiếu lại trên môi trường nghiệm thu. Diễn tập phục hồi DB, ghi trạng thái trước và sau. |
| CF-DOC-004 | Gom biên bản của ba luồng, checksum hoặc SHA, ngày giờ, ảnh/log đã lọc, dữ liệu và vai trò, cùng các lỗi còn mở. Chỉ cập nhật trạng thái nghiệm thu sau khi đủ minh chứng và được xác nhận. |

## Ma trận minh chứng CF-011E và CF-DOC-004 (R17) — Cập nhật 14/12/2026

| Hạng mục | Minh chứng đã có (SHA / Môi trường) | Minh chứng còn thiếu | Người phụ trách | Điều kiện nghiệm thu |
| --- | --- | --- | --- | --- |
| **Backend tích hợp & lỗi FX** | `485/485 PASS` tại `88682d0` (`PR #40` `6d338f9`) trên PostgreSQL cô lập; lỗi FX thiếu raw `81b127d` đạt `8/8 FX` & `369/369`. | Chạy lại kiểm chứng cuối trên môi trường nghiệm thu sau khi chốt đủ nguồn/dashboard. | Huy, Hiếu | `0` lỗi hệ thống, không skip điều kiện, ghi nhận rõ phạm vi fixture so với dữ liệu thật. |
| **Luồng 1: Thu thập & BI (R01–R06, R11, R14–R15)** | ICO `105` quan sát, KPI `+0,5117%`; Superset `6.1.0` (`cafeflow-bi-upgrade-test`) + Tailscale Serve HTTPS (`TLSv1.3`, `8/8` dataset, `8/8` chart data, Builder/Analyst/PG read-only đạt `READY FOR TRANG`). | Trang xác nhận kết nối từ xa, dựng đủ 3 dashboard/10 biểu đồ, export và kiểm tra quyền Analyst trên dashboard thực; 7 ngày log n8n thật (`R14`). | Trang, Hiếu, Hiệp | Có ảnh/export 3 dashboard, đối chiếu 3 KPI với SQL, xác nhận quyền Analyst và log lịch n8n thật tối thiểu 7 ngày. |
| **Luồng 2: Thu mua & Cảnh báo (R07–R09)** | Snapshot bất biến `e0fc80d`/`84b1163`, diễn tập HTTP `dc5abf3` (`80.495.801 VND`, `409`, `403`, audit/replay), `6` loại cảnh báo và khóa chống trùng `AlertEvent`. | Chốt bộ ngưỡng vận hành chính thức trong `chinh-sach-canh-bao-van-hanh.md` và biên bản diễn tập đầu cuối trên môi trường nghiệm thu. | Huy, Hiếu, Hiệp | Chạy trọn vòng đời tạo plan -> snapshot -> đánh giá -> phân công -> xử lý -> lịch sử không trùng lặp. |
| **Luồng 3: Tin & AI (R10, R12, R13)** | Pipeline/validator/storage `c62324b`/`551c100`, bản tin `c93eea5`, công cụ chấm + runner ngân sách ngoại tuyến (`ai_evaluation.py`, `ai_eval_runner.py`), diễn tập lỗi CF-011D ngoại tuyến. | Quyền thu/lưu/gửi nguồn tin thật; duyệt provider/model/transport thật; chấm 40 tin holdout (`CF-009G`) và 20 ca bản tin độc lập (`CF-010E`) có chấm đôi; ảnh UI Tin thật. | Huy, Hiệp, Minh | Đạt ngưỡng đề cương (`>=80%` nhãn, `>=90%` có căn cứ), tách rõ ca AI và fallback, có biên bản chấm đôi. |

### Bổ sung kiểm chứng cuối ngày 14/12/2026 (`03bc018` -> `63cd621`)

- **Assistant CF-012 & Procurement (`03bc018`):** Đạt **102/102 test tích hợp** (`89` Assistant + `13` Procurement) trên PostgreSQL cô lập; xác nhận `manage.py init_groups` là bước bắt buộc trên DB mới/preview để cấp `market.view_*` cho `Admin`/`Analyst`, và bổ sung chuẩn hóa tiếng Việt không dấu tại `assistant_question_router.py`.
- **Đối chiếu SQL `CF-005B` (chỉ đọc trên DB BI 105 ICO):** `S01`–`S15` khớp 100% giá trị và ngày, còn lệch chuỗi đơn vị (`'US cents/lb'` vs `'usd_cent_per_lb'`); `S16`–`S20` trả `NOT_FOUND` do DB BI mới chứa dữ liệu ICO tháng 11/2026.
- **QA 3 dashboard Superset (`63cd621`):** `24/24` chart `HTTP 200` (`14` dữ liệu ICO thật, `7` dữ liệu DEMO/FIXTURE Thu mua, `3` rỗng FX/Tin), `Analyst` bị chặn truy cập `cafeflow-thu-mua` và 2 dataset Thu mua (`404/403`) khi chưa có RLS. Đạt **`TRANG DASHBOARD IMPLEMENTATION HANDOVER READY`**.

Không dùng demo đang bảo toàn để tạo dữ liệu, gây lỗi hoặc thử phục hồi. Khi buổi diễn tập cần LLM thật, dữ liệu tin mới hoặc holdout, áp dụng điều kiện quyền nguồn và quy trình đánh giá riêng.
