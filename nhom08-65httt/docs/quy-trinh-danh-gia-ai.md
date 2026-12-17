# Chuẩn bị đánh giá R10 và R12

Áp dụng mục 9.4 và 16.2 của đề cương. Công cụ hiện chỉ chấm một bộ tệp đã thu thập và duyệt, chạy ngoại tuyến. Các test của công cụ dùng fixture tổng hợp. Chưa có kết quả đánh giá vận hành.

**Cổng dữ liệu thật (14/12/2026):** ma trận quyền cho ICO, Giacaphe, Vietcombank và VietnamBiz đang ở trạng thái “chưa xác nhận” đối với ít nhất một trong các quyền lưu, hiển thị hoặc gửi AI. Chưa tạo/khóa 60 ca tin thật và chưa gán nhãn vàng. Chỉ dùng corpus khi có `permission_ref`, quyền thu thập/lưu/hiển thị/AI được ghi riêng, bài đăng lại đã xác định chủ quyền, và nhóm trùng sự kiện đã khóa trước khi chia 20 development / 40 holdout. Trong lúc chờ, chỉ dùng fixture tổng hợp; không đưa bài nguồn vào provider AI.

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

- **Tin R10:** So sánh relevant, nhãn exact-match và precision/recall/F1 micro. Sai/lỗi/thiếu kết quả nằm trong mẫu số accuracy và nhãn vàng bị bỏ sót tính vào false negative. Đầu ra đã qua validator có thể ghi `status: "ok"`, `relevant: null` và `topics: []` khi chưa đủ căn cứ xác định liên quan. Scorer đếm ca này vào `relevance_abstentions`, giữ trong mẫu số và không cộng điểm relevant hoặc exact-match. Kiểm tra event_fields, missing_values, assertion_type theo các mức pass, fail, uncertain. Không coi trường sự kiện null là thiếu nếu chứng cứ không cung cấp giá trị.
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

## 6. Phiếu duyệt và thứ tự chạy thực tế

1. **Duyệt dữ liệu.** Hiệp bàn giao danh sách nguồn, phạm vi quyền thu/lưu/gửi và thời hạn lưu. Huy kiểm tra quyền cho đúng provider và mục đích của từng ca. Minh chốt rubric, nhóm sự kiện và phân công người chấm. Giữ riêng 20 tin development, 40 tin holdout và ít nhất 20 ca bản tin. Chỉ người được giao mở holdout sau khi khóa phiên bản.
2. **Duyệt cấu hình.** Ghi provider, model ghim theo phiên bản, transport và SHA, prompt/schema/rubric, mốc dữ liệu, giới hạn kích thước prompt, giới hạn token đầu ra, timeout connect/read và hạn thời gian tổng. Nếu provider dùng alias, lưu định danh model thực do provider trả. Transport hiện là giao diện truyền vào, chưa có adapter vận hành. Công cụ chấm đọc tệp đã chuẩn bị, chưa tự gọi provider hoặc xuất `run.json` từ CSDL.
3. **Duyệt chi phí và khóa.** Chốt trước trần số ca, số request, token và chi phí theo tiền tệ, dùng bảng giá của model đã duyệt. `LLMService` giới hạn retry trong một claim; với cấu hình tối đa có thể có 3 request/claim và tối đa 3 claim/tin. Chạy pilot tuần tự, đề xuất 0 retry và một claim/ca đến khi duyệt mở rộng. Tắt retry của SDK để tránh nhân số lần gọi; đặt tổng thời gian một claim dưới lease 3 phút. Đếm cả lần timeout hoặc kết quả chưa rõ chi phí. Dừng trước yêu cầu tiếp theo nếu vượt trần đã duyệt hoặc không còn ước lượng chi phí an toàn. Scorer chỉ tổng hợp chi phí đã ghi, runner vận hành phải chặn trước khi gọi.
4. **Cấp khóa riêng.** Dùng khóa dự án đánh giá với quyền tối thiểu và giới hạn do provider hỗ trợ. Cấp cho tiến trình qua `CAFEFLOW_LLM_API_KEY` hoặc secret store, giữ ngoài Git, tham số dòng lệnh, log, trace và tệp kết quả. Tính `settings_hash` từ cấu hình đã loại bí mật. Ghi mã lỗi đã làm sạch; chỉ lưu payload/dẫn chứng nếu quyền sử dụng và lưu trữ cho phép.
5. **Chạy development trước.** Trên môi trường đánh giá riêng, chạy lô nhỏ đã được duyệt và xác nhận model, giới hạn, trạng thái lưu, thông tin chi phí và khả năng chấm lại. Với tin, chỉ số vận hành lấy từ kết quả đã qua validator và phiên bản bài khớp. Với bản tin, khóa snapshot, kỳ, KPI và evidence trước khi sinh. Nếu sửa prompt, model hoặc rubric sau pilot, khóa phiên bản mới trước khi mở holdout.
6. **Đo và chấm lại.** Ghi kết quả theo mã ca, giữ ca lỗi/bị chặn/thiếu trong báo cáo. Ghi riêng mỗi lượt phát sinh phí, model thực, trạng thái validator, chế độ sinh và lý do fallback. Với R12, chấm bản fallback cho chất lượng hệ thống nhưng báo riêng số ca backend fallback và số ca AI thành công. Không quy kết kết quả fallback cho model. Chấm đôi và phân xử theo mục 3.

### Gói minh chứng và báo cáo

Lưu riêng manifest đã khóa, run JSON đã làm sạch, ánh xạ ID tới snapshot/lần phân tích, phiếu chấm và kết quả JSON/Markdown. Ghi SHA/hồ sơ quyền theo mục 2, băm tệp chốt để phát hiện chỉnh sửa, rồi chạy lại CLI trên cùng tệp để đối chiếu báo cáo. Phép đối chiếu này xác nhận khả năng chấm lại cùng đầu ra. Quyền sử dụng và định danh model thực cần được người duyệt xác nhận từ hồ sơ. Lưu nội dung nguồn đã được phép ở nơi hạn chế truy cập. Bản tổng hợp cho nhóm gồm:

| Mục | Nội dung |
| --- | --- |
| Phiên đo | Dataset/hash, phạm vi quyền, SHA, model thực và phiên bản transport/prompt/schema/rubric. |
| Độ phủ | Số ca dự kiến, chạy, lỗi, bị chặn, chưa chấm, chấm đôi và bất đồng. Báo riêng đầu ra AI và fallback. |
| R10 | Relevant accuracy, exact-match, F1 micro, số ca từ chối kết luận, tỷ lệ có căn cứ và nhóm lỗi. |
| R12 | Kết quả ít nhất 20 ca độc lập theo sáu tiêu chí, đối chiếu KPI/snapshot, số lỗi hoặc thiếu dẫn chứng và kết quả fallback. |
| Vận hành | Độ trễ, chi phí và độ phủ của số liệu chi phí, số request/retry, lý do dừng, điều kiện còn thiếu và người xác nhận. |
