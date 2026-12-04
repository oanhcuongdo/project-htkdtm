# Chuẩn bị đánh giá R10 và R12

Áp dụng mục 9.4 và 16.2 của đề cương. Công cụ hiện chỉ chấm một bộ tệp đã thu thập và duyệt, chạy ngoại tuyến. Các test của công cụ dùng fixture tổng hợp. Chưa có kết quả đánh giá vận hành.

## 1. Khóa tập dữ liệu trước khi chạy

| Tập | Nội dung và quyền sử dụng |
| --- | --- |
| R10 development | 20 tin đã được cấp quyền, dùng thử prompt, parser và rubric. |
| R10 holdout | 40 tin độc lập đã khóa. Gộp các bài cùng sự kiện vào một nhóm trước khi chia để tránh rò rỉ qua nội dung đăng lại. Chỉ mở để chấm sau khi khóa cấu hình, prompt và model. |
| R12 fixture | Các tình huống tự động, dùng kiểm tra quy tắc và lỗi dự kiến. |
| R12 independent | Ít nhất 20 tình huống do nhóm chốt trước. Bao phủ kỳ ngày/tuần, thiếu nguồn, dữ liệu quá hạn, lỗi nguồn, tin thiếu phân tích, cảnh báo riêng, không có cảnh báo, và các số liệu dễ diễn giải sai. Dùng snapshot và chứng cứ đã được cấp quyền. |

Ghi mã ca và mã nhóm sự kiện ổn định. Khi dùng nguồn thật, giữ ánh xạ giữa mã ca, nguồn, URL, revision/hash và quyền thu thập, lưu hoặc gửi ở hồ sơ hạn chế truy cập. Tệp chấm chỉ cần mã tham chiếu và nhãn, không sao chép bài báo hay credential. Báo cáo công khai nên giữ số tổng hợp và ví dụ đã được phép công bố. Công cụ so khớp ID và nhóm giữa hai tập; người chuẩn bị vẫn phải phát hiện bài viết lại hoặc cùng sự kiện.

## 2. Định dạng để chấm lại

Hai tệp JSON dùng protocol **cafeflow-eval-v1**:

| Tệp | Trường |
| --- | --- |
| Manifest | protocol, dataset_id, suite (news/brief), split và cases. Mỗi case có id. Case news thêm event_group, relevant và topics theo taxonomy. Case brief thêm scenario. |
| Run | protocol, manifest_hash, mode (fixture/mock/real), run_id, git_sha, provider, model, prompt_version, prompt_hash, schema_version, rubric_version, started_at có timezone và results. Run thực ghi permissions_ref, transport_version, settings_hash của cấu hình đã loại bí mật. Holdout ghi thêm development_manifest_hash. |
| Mỗi kết quả | id, status (ok/invalid_output/timeout/rate_limit/provider_error/policy_blocked). News thành công thêm relevant và topics. Có thể ghi error_code đã làm sạch, latency_ms và cost với amount là chuỗi thập phân và currency là mã 3 chữ cái. Ghi evidence_ids được cấp cho ca. Ca thành công có thể bổ sung reviews và adjudication. |
| Phiếu chấm | reviewer là bí danh độc lập, checks và claims keyed theo mã mệnh đề. Claim chứa verdict (supported/unsupported/insufficient) và evidence_ids. Một mệnh đề supported cần ít nhất một mã chứng cứ tồn tại trong tập cấp cho ca. |

Hàm **manifest_hash()** băm JSON chuẩn hóa với khóa sắp xếp. Định danh Git, model và phiên bản prompt/schema/rubric được khóa trước lượt đo. Dùng model đã ghim hoặc ghi model thực do provider xác nhận. Ghi thời gian từ khi gửi đến khi nhận/timeout, và chi phí thực provider báo nếu có. Mất kết quả, phí chưa báo và không có chi phí là ba tình huống riêng.

## 3. Rubric và báo cáo

- **Tin R10:** So sánh relevant, nhãn exact-match và precision/recall/F1 micro. Sai/lỗi/thiếu kết quả nằm trong mẫu số accuracy và nhãn vàng bị bỏ sót tính vào false negative. Kiểm tra event_fields, missing_values, assertion_type theo các mức pass, fail, uncertain. Không chấm một giá trị null là thiếu nếu chứng cứ thật sự không có giá trị.
- **Bản tin R12:** Chấm numbers (đối chiếu Decimal, đơn vị và dấu với KPI snapshot), source_links (ID và URL đúng), period (mốc và kỳ đúng), missing_data (phân biệt không có dữ liệu, dữ liệu cũ và lỗi), claim_type (phân biệt dữ kiện, nhận định nguồn, việc cần rà), coverage (có đủ phần cần có và không bỏ cảnh báo quan trọng).
- **Căn cứ:** Khóa danh sách mệnh đề nguyên tử và ID trước khi chấm đôi. Chỉ chấm supported khi chứng cứ đúng bài, đúng mốc và thực sự hỗ trợ mệnh đề. Unsupported là sai, mâu thuẫn hoặc không có nguồn. Insufficient là chứng cứ còn thiếu hoặc chưa đủ rõ. Tỷ lệ có căn cứ dùng tất cả mệnh đề đã chấm làm mẫu số. Chỉ nêu mức ≥80% nhãn và ≥90% có căn cứ sau khi đã kiểm tra độ phủ và các lỗi còn mở.
- Hai người chấm độc lập một phần mẫu do nhóm xác định trước, không xem phiếu của nhau. Bất đồng chuyển người thứ ba. Ca chưa xử lý bất đồng vẫn chờ chấm. Không loại ca xấu khỏi báo cáo. Báo số lượng đủ/thiếu, lỗi theo mã, ca nào bị ảnh hưởng, ví dụ đã được phép và nguyên nhân như sai thời điểm, sai đơn vị, sai nguồn, sai quy kết hoặc pipeline lỗi.

## 4. Chạy ngoại tuyến

Từ **nhom08-65httt/src/backend** với Python của dự án:

```powershell
python -m cafeflow.ai_evaluation "D:\danh-gia-rieng\manifest.json" "D:\danh-gia-rieng\run.json" --format markdown
python -m cafeflow.ai_evaluation "D:\danh-gia-rieng\manifest-holdout.json" "D:\danh-gia-rieng\run.json" --development-manifest "D:\danh-gia-rieng\manifest-development.json"
```

Thay các đường dẫn mẫu bằng tệp cục bộ. Định dạng mặc định JSON trả thống kê, tỷ lệ, độ phủ, chi phí theo tiền tệ, thời gian, phân loại lỗi và mã ca. Bảng Markdown dùng cho tổng hợp. Mẫu số bằng 0 được ghi thiếu kết quả, không ghi 0% thay thế. Công cụ từ chối chấm holdout bằng mode mock và kiểm tra chéo 20/40 trước khi chấm.

## 5. Điều kiện trước khi chạy thật

- Hiệp/Huy xác nhận quyền theo từng nguồn, từng mục đích gửi/lưu và thời hạn lưu. Chốt cách giữ bộ holdout và giới hạn người được mở tập.
- Huy chốt provider/model thực, thông số chạy, transport, ngân sách và dữ liệu được phép gửi. Khóa prompt, taxonomy, phiên bản schema và cài đặt. Không ghi API key vào run.
- Huy và Minh đối chiếu rubric, khối lượng chấm đôi, danh sách 20 tình huống độc lập và KPI đối chứng. Khóa manifest trước khi chạy và lưu SHA cho lần đo. Phân tích lỗi với dữ liệu được phép trước khi đề nghị nghiệm thu. CF-009G và CF-010E vẫn mở.
