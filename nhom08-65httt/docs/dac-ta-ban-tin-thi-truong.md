# Bản tin thị trường theo ngày và tuần

Phạm vi theo mục 9.2 và R12 của đề cương. Bản tin dùng cùng quyền đọc Admin, Analyst và superuser đang hoạt động như phân hệ Tin.

## CF-010A — Kỳ và chứng cứ

- Kỳ ngày hoặc tuần từ thứ Hai đến Chủ nhật tính theo giờ Việt Nam. Mốc dữ liệu là thời điểm yêu cầu hoặc cuối kỳ nếu yêu cầu sau kỳ. Chứng cứ và chỉ số được đọc cùng một snapshot PostgreSQL.
- Giá là chỉ báo ICO Robustas, đơn vị US cents/lb. Biến động dùng hai bản hiện hành hợp lệ ở hai ngày hiệu lực khác nhau và công thức KPI của Tổng quan. Tỷ giá là giá bán USD/VND của Vietcombank. Không trộn giá khác loại hoặc đơn vị.
- Chứng cứ giữ giá trị, thời điểm hiệu lực, revision, ID quan sát, ID lượt thu, raw ID nếu có và đường dẫn an toàn. Dữ liệu kỳ trước, lỗi nguồn và ngưỡng độ mới chưa cấu hình có trạng thái riêng. Khi chỉ có bản sửa thu sau mốc dữ liệu, bản tin không giả định đã khôi phục được bản cũ.
- Tin chỉ được đưa vào theo ID lần phân tích được cấp quyền dùng cho bản tin, với phiên bản nguồn khớp và kết quả thành công đã có tại mốc dữ liệu. Nhãn riêng cho sự kiện do nguồn nêu và nhận định của nguồn. Bản tin không sao chép tiêu đề, trích đoạn, toàn văn hay suy luận tự do từ kết quả AI.
- Việc cần rà soát dùng tối đa 10 cảnh báo thị trường chung đã ghi nhận trong kỳ. Bản tin không đưa cảnh báo ngân sách theo đối tượng hoặc ghi chú xử lý vào chứng cứ chung.

## CF-010B–C — Prompt và đầu ra

Prompt market-brief-v1 gửi loại nhận định, hạn chế và mã tham chiếu cục bộ. URL, nội dung bài báo, số liệu, ID bản ghi và dữ liệu thu mua riêng nằm ngoài payload. Schema 1.0.0 chỉ cho phép sắp xếp tập nhận định được cấp. Mỗi nhận định phải giữ đúng evidence_ids và metric_ids. Backend chèn số liệu từ snapshot.

Parser từ chối JSON lỗi, khóa trùng, phản hồi quá lớn và trường thừa. Validator từ chối nhận định bịa, bỏ sót hoặc trùng, thay chứng cứ hoặc mã chỉ số và mọi trường tự thêm giá, tỷ lệ hay văn bản. Lỗi được lưu bằng mã và vị trí trường nếu có. Bản nháp dùng thứ tự mặc định của backend khi AI không khả dụng. Quyền gửi dữ liệu ra ngoài mặc định tắt.

## CF-010D — Lưu và đọc bản nháp

Điểm tích hợp nội bộ là **cafeflow.brief_service.create_market_brief()**. Hàm nhận kỳ, ngày neo, mốc dữ liệu có timezone, chính sách độ mới và ID các lần phân tích tin được phép dùng. Transport được truyền riêng với quyền gửi tường minh. Chưa có tác vụ định kỳ hay ghi từ giao diện.

Migration **market.0005_market_brief** lưu kỳ, KPI, chứng cứ và thông tin phiên bản AI. Nội dung giống hệt nhau dùng lại cùng bản ghi theo hash. Nội dung đổi sinh bản ghi mới. PostgreSQL chặn UPDATE và DELETE trên snapshot. Trạng thái hiện tại là bản nháp.

- Web **/briefs/** và **/briefs/<id>/** hiển thị snapshot đã lưu.
- API **GET /api/v1/briefs/** và **GET /api/v1/briefs/<id>/** dùng cùng quyền đọc. Danh sách lọc period=daily hoặc period=weekly. Chi tiết trả snapshot và hash.

## CF-010E — Ma trận kiểm thử

| Nhóm | Tình huống |
| --- | --- |
| Kết quả hợp lệ và quyền | Sắp xếp hợp lệ giữ nguyên số liệu, quyền gửi mặc định tắt, fallback khi đầu ra sai. |
| Parser và validator | JSON lỗi, khóa trùng, quá kích thước, thiếu trường, sai schema, thiếu nhận định, trùng nhận định, ID nhận định bịa, ID chứng cứ bịa, thiếu chứng cứ, sai mã số liệu, số liệu tự thêm, văn bản tự thêm. |
| PostgreSQL | Lọc revision và chuỗi/thời điểm không phù hợp, kỳ tuần có dữ liệu kỳ trước và lỗi nguồn, kỳ rỗng, tin chưa phân tích hoặc chưa có quyền, loại cảnh báo ngân sách riêng, snapshot bất biến và quyền web/API. |

Các tình huống dùng fixture và mock transport. Đánh giá độc lập bằng dữ liệu được phép, phân tích lỗi model vận hành và minh chứng R12 còn mở. Tập 40 tin holdout của CF-009G giữ riêng.
