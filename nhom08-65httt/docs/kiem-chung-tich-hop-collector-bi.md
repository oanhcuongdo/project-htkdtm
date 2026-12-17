# Kiểm chứng tích hợp collector và BI

## Phạm vi CF-011A và CF-011D

Luồng kiểm chứng đi từ PDF chỉ báo ICO qua collector, lưu raw và quan sát trong PostgreSQL, ghi CollectionRun và QualityIssue, rồi đối chiếu API, Tổng quan và reporting views của Superset. Giá Robustas trong luồng là chỉ báo ICO, đơn vị US cents/lb.

| Nguồn minh chứng | Phạm vi |
| --- | --- |
| PDF ICO công khai | Tải, phân tích và nạp lặp bằng collector thực trên PostgreSQL cô lập. |
| Fixture kiểm thử | Giả lập HTTP và văn bản trích từ PDF. Collector, kiểm tra chất lượng, logic lưu revision, các API, Tổng quan và service độ mới dùng mã thực. |
| Superset | Đối chiếu hợp đồng dataset, cấu hình kết nối và quyền PostgreSQL. Còn chờ URL, export và tài khoản Analyst Superset để kiểm chứng dashboard trên trình duyệt. |

## Kết quả đối chiếu

- Ngày 05/12/2026, collector gọi PDF lưu trữ ICO tháng 11 hai lần và đều nhận HTTP 200. Lần đầu nạp 105 quan sát từ 21 ngày, lần sau ghi 105 giá không đổi, dùng cùng bản raw và không tạo quan sát mới. Không có dòng bị loại trong hai lần chạy thật. Ngày 07/12/2026, đối chiếu lại trên cùng PostgreSQL cô lập, gồm checksum của raw đã lưu. [PDF nguồn ICO](https://ico.org/documents/prices/I-CIP_11.2026.pdf)
- SQL, bảng gốc, API giá và Tổng quan khớp hai mức Robustas **145,35** ngày 30/11 và **144,61** ngày 27/11, chênh **+0,74 US cents/lb (+0,5117%)**. Tuổi là **7 ngày lịch Việt Nam** tại ngày đối chiếu. Hai view lịch sử và lần chạy gần nhất khớp trạng thái, thời điểm và số đếm của CollectionRun.
- Role BI kiểm thử đọc được cả tám view. Năm view có dữ liệu ICO gồm giá hiện hành (105 dòng), tổng hợp giá (3 nhóm), KPI (1 dòng), lần chạy gần nhất (1 dòng) và lịch sử (2 dòng). Ba view FX/tin trả rỗng, khớp phạm vi CSDL bằng chứng. Role bị từ chối đọc bảng giá gốc, đọc bảng tài khoản và ghi vào bảng giá. Đây là kiểm tra quyền PostgreSQL trong cluster loopback, chưa kiểm tra xác thực Superset.
- Admin và Analyst đều đọc được danh sách và chi tiết hai lần chạy qua Django. Chỉ Admin nhận chẩn đoán trong hai vai trò đã thử.

## Tái hiện trên PostgreSQL cô lập

1. Dùng một cluster hoặc CSDL kiểm thử dành riêng. Từ `src/backend`, chạy `python manage.py migrate`, rồi chạy hai lần `python manage.py collect_ico --month 2026-11`. Tháng này dùng [PDF lưu trữ chính thức](https://ico.org/documents/prices/I-CIP_11.2026.pdf). Lần đầu trên CSDL rỗng tạo 105 quan sát cho 21 ngày. Lần sau không thêm quan sát, báo 105 giá không đổi và dùng cùng bản raw.
2. Áp dụng DDL reporting và script cấp quyền BI theo README nhóm. Chỉ truyền thông tin kết nối của môi trường kiểm thử. Nếu `psql` trên Windows không mở được đường dẫn có dấu, truyền nội dung UTF-8 của các tệp SQL qua stdin. [DDL reporting](../src/database/reporting-views-bi.sql) · [Script cấp quyền BI](../src/database/setup-bi-readonly.sql) · [README nhóm](../README.md#khởi-tạo-và-bàn-giao-apache-superset-bi)
3. Kết nối bằng role BI test, chạy [bộ truy vấn đối chiếu reporting](../src/database/kiem-tra-reporting-views.sql). So sánh `v_current_prices` với quan sát hiện hành, `v_collection_history` với CollectionRun và `v_ico_robustas_kpi` với hai quan sát Robustas gần nhất. Xác minh role BI đọc được tám view và bị từ chối khi đọc trực tiếp bảng nghiệp vụ hoặc yêu cầu ghi.
4. So sánh hai quan sát qua `/api/v1/prices/?source=ico&series=robustas` và phần ICO của Tổng quan tại `/`. Kiểm tra `/api/v1/collection-runs/?source=ico` và `/api/v1/collection-runs/{id}/` với Admin và Analyst. Tại API chi tiết, Admin nhận thêm `diagnostics`; Analyst nhận phần chung.
5. Chạy ca lỗi và revision của repository từ `src/backend`.

   ```powershell
   python manage.py test market.tests.test_ico_collection_workflow market.tests.test_collection_run_api cafeflow.test_bi_navigation --noinput
   ```

Ca fixture kiểm tra nạp lặp và bản sửa, phân biệt dòng trùng, giá không dương và ngày chưa công bố. Khi nguồn trả HTTP 503 và chưa từng có giá, service trả thiếu dữ liệu. Khi lần thu sau nhận HTTP 200 nhưng không có giá hợp lệ, Tổng quan giữ quan sát cũ và hiển thị lần chạy thất bại. Quan sát cũ lúc đó vẫn có sẵn nhưng quá hạn theo ngưỡng thử 30 ngày. Ngưỡng vận hành chưa được chốt.

CF-011A còn chờ kiểm chứng dashboard Superset, gồm các bộ lọc và KPI bằng tài khoản Analyst. CF-011D đã có minh chứng độc lập cho luồng ICO, còn chờ diễn tập trên các luồng tích hợp của môi trường nghiệm thu. Các kết quả trên bổ sung minh chứng cho R06, R11 và R17; chưa thay đổi trạng thái nghiệm thu.
