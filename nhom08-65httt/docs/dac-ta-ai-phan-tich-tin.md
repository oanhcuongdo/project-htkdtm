# Hợp đồng nền tảng AI phân tích tin R10

CF-009A–C cung cấp ranh giới LLM, schema và prompt. Luồng thu thập, gọi provider, kiểm chứng dẫn chứng và lưu kết quả chưa được nối vào ứng dụng.

## CF-009A — Cấu hình và ranh giới LLM

Module `cafeflow.llm_service` dùng dependency `requests` đã có. `LLMConfig.from_env()` đọc `CAFEFLOW_LLM_PROVIDER`, `CAFEFLOW_LLM_MODEL`, `CAFEFLOW_LLM_API_KEY` và hai tùy chọn `CAFEFLOW_LLM_TIMEOUT_SECONDS` (mặc định 10, tối đa 30 giây mỗi connect/read) và `CAFEFLOW_LLM_MAX_RETRIES` (mặc định 1, từ 0 đến 2 lần retry). Cấu hình chỉ được đọc khi lớp gọi yêu cầu. Giữ khóa trong môi trường cục bộ hoặc kho bí mật.

Chọn một transport triển khai `LLMTransport` khi nhóm chốt nhà cung cấp/model. Transport nhận vai trò system/user, phải áp dụng timeout, tắt retry nội bộ, giữ TLS, ánh xạ lỗi HTTP/mạng sang exception của requests và chỉ trả chuỗi nội dung model. Chưa có adapter vendor, endpoint hoặc SDK mới. Tests truyền transport giả lập và không gọi API thật.

`LLMService.complete_json()` yêu cầu JSON object thuần. Retry lỗi timeout, kết nối, HTTP 429 và 5xx với backoff 0,5 rồi 1 giây nếu được cấu hình. Lỗi cấu hình, xác thực, yêu cầu bị từ chối, TLS và đầu ra sai JSON kết thúc ngay. Lớp gọi dùng `LLMError.code` và không trả dữ liệu dự phòng. Giới hạn parse là 64.000 ký tự; adapter sẽ cần giới hạn đọc phản hồi trước khi trả chuỗi. Không ghi payload hoặc dữ liệu upstream vào log.

## CF-009B — Taxonomy và schema

`cafeflow.news_analysis_schema.news_analysis_schema()` cung cấp JSON Schema Draft 2020-12, version `1.0.0`. Năm mã theo đề cương: `supply_demand` (cung cầu), `weather_crop` (thời tiết/mùa vụ), `exports` (xuất khẩu), `policy` (chính sách), `other` (yếu tố khác). Đây là nhãn AI; giữ nguyên `NewsArticle.topic` từ nguồn.

- `article_id` là định danh bài do hệ thống cấp. Khi tích hợp, nối lại metadata nguồn bằng ID; URL, nội dung gốc và thời điểm thu thập vẫn do backend quản lý.
- `relevant` là true, false hoặc null khi thiếu căn cứ. Chỉ tạo chủ đề/sự kiện/dẫn chứng cho bài liên quan. Mỗi trường đơn chưa biết dùng null, danh sách không có mục dùng rỗng. Giữ nguyên số và đơn vị trích xuất trong `reported_value`.
- `assertion_kind` phân biệt sự kiện được tường thuật với nhận định do nguồn nêu. `market_impact_inference` là suy luận riêng của AI, có tham chiếu evidence ID. Dẫn chứng gồm mã cục bộ trong bài, trường nguồn và trích đoạn nguyên văn.
- CF-009D thực thi schema, đối chiếu article ID, đoạn trích và các tham chiếu evidence. Tích hợp sau này cần lưu model, phiên bản schema/prompt và hash để truy vết. Dữ liệu thiếu/vô căn cứ chưa được phép xuất bản.

## CF-009C — Prompt phiên bản

`cafeflow.news_event_prompt.build_news_event_prompt()` tạo riêng thông điệp system và JSON nguồn trong thông điệp user. Prompt `news-event-v1` mang SHA-256 của toàn bộ thông điệp system, gồm schema. Builder không gọi mạng hoặc làm thay đổi dữ liệu. Bên gọi chỉ bật `approved_for_external_processing` sau khi xác minh quyền gửi và loại thông tin nhạy cảm. Payload chỉ nhận ID, tiêu đề và trích đoạn đã duyệt, với giới hạn ký tự. Toàn văn, URL, metadata nguồn riêng và dữ liệu nhạy cảm không thuộc payload.

Nội dung tin là dữ liệu không đáng tin cậy. Prompt cấm thi hành chỉ dẫn từ bài, gọi công cụ, truy cập URL, tạo giao dịch và tự điền số/giá/ngày/địa danh/nguồn. Tách vai trong prompt giúp giảm rủi ro nhưng vẫn cần đối chiếu kết quả tại CF-009D. Fixture `src/backend/cafeflow/test_data/news_event_example.json` trong thư mục nhóm là bài giả lập cho unit test. Tập holdout 40 tin giữ riêng. Chưa đo các mục tiêu 80% nhãn đúng và 90% mệnh đề có căn cứ của CF-009G.

## CF-009D — Kiểm tra JSON và dẫn chứng

`cafeflow.news_analysis_validator.validate_news_analysis(response, article_id=…, title=…, excerpt=…)` nhận JSON thô hoặc object từ parser nghiêm ngặt của `LLMService`. Đầu vào bài phải là đúng ID và hai trường văn bản đã cấp cho prompt. JSON thô tối đa 64.000 ký tự, chỉ nhận object, từ chối key trùng, số JSON không hữu hạn và dữ liệu ngoài schema. Với object đã parse, key trùng phải được phát hiện ở bước parse. Module kiểm tra các từ khóa của schema v1.0.0 hiện tại, không cần thêm dependency.

Kết quả bất biến có `valid`, `error` và `semantic_review`. Lỗi đầu tiên có `code` và đường dẫn trường, ví dụ `unknown_topic` tại `$.topics[0]`, `article_mismatch` tại `$.article_id`, `duplicate_evidence_id`, `quote_not_found` hoặc `unknown_evidence_id`. Lỗi parse không định vị được trường con dùng `$`. Không đưa key lạ, giá trị, nội dung nguồn hoặc chi tiết parser vào lỗi. Kết quả thất bại phải bị chặn trước khi ứng dụng dùng như phân tích thành công.

- Nhãn `e1`, `e2` là nhãn trong một phản hồi theo hợp đồng v1, không phải ID từ database hay nguồn tin. Chỉ chấp nhận nhãn đúng dạng, duy nhất, gắn với bài hiện tại thông qua trích dẫn có thật trong đúng `title` hoặc `excerpt`. Suy luận chỉ tham chiếu nhãn đã đối chiếu trong cùng phản hồi.
- Đối chiếu trích dẫn liên tục theo Unicode NFC và gom khoảng trắng, giữ nguyên dấu, chữ hoa/thường và dấu câu. Số/đơn vị của `reported_value` phải xuất hiện cùng nhau trong trích dẫn; không tự quy đổi. Ngày sự kiện phải là ngày lịch hợp lệ và có trong dẫn chứng theo ISO hoặc dạng tiếng Việt rõ ràng (`ngày D/M/YYYY`, `D tháng M năm YYYY`). Kiểm tra các token số/đơn vị nhận diện được trong mô tả và suy luận; suy luận dùng các trích dẫn mà nó tham chiếu.
- `semantic_review` chỉ ra phần cần rà lại, gồm liên quan/chủ đề, mệnh đề có thực sự được dẫn chứng hỗ trợ, phân biệt sự kiện/nhận định nguồn và suy luận tác động nếu có. Một đoạn trích đúng có thể chứa chỉ dẫn độc hại, phủ định hoặc lời đồn. Validator chỉ xử lý nó như văn bản. Các phép kiểm tất định không xác nhận sự thật, quan hệ nhân quả, cách gán nhãn hay mọi cách biểu diễn số và ngày. Dùng đánh giá độc lập CF-009G cho các phần này.

## CF-009E–F — Lưu trữ và phục hồi trên PostgreSQL

Migration `market.0004_news_analysis` phụ thuộc `0003_news_article`. `NewsAnalysis` liên kết bài viết bằng khóa ngoại bảo vệ lịch sử và giữ một bản ghi cho mỗi `dedup_key`. Khóa SHA-256 kế thừa pipeline, gồm ID bài, content hash, hash input thực gửi, provider/model, phiên bản schema và phiên bản/hash prompt. `NewsAnalysisAttempt` giữ lịch sử các lần xử lý, với unique theo số lần của phiên bản, mã giữ quyền UUID duy nhất và ràng buộc tối đa một lần đang xử lý hoặc thành công cho mỗi phiên bản. Thay đổi nội dung, model hoặc prompt tạo phiên bản riêng.

`cafeflow.news_analysis_storage.analyze_saved_news()` nhận một `NewsArticle` đã lưu, cấu hình và transport từ bên gọi. Bên gọi xác nhận riêng quyền gửi nội dung ra ngoài và quyền lưu kết quả đã kiểm chứng, kể cả dẫn chứng có trích đoạn. Cả hai mặc định tắt. Adapter kiểm tra bản ghi hiện hành khớp với snapshot được cấp quyền trước khi giữ chỗ. Pipeline tiếp tục dùng `quality_status` để lọc chất lượng metadata (`valid`/`partial`) và kiểm tra đầu vào prompt.

- `reserve()` giữ chỗ nguyên tử trong giao dịch ngắn trên kết nối autocommit và commit trước khi gọi transport. `finish()` dùng giao dịch riêng và chỉ ghi khi token đúng phiên bản, còn xử lý và chưa hết hạn theo đồng hồ PostgreSQL. Lần ghi muộn hoặc ghi lại sau khi đã kết thúc trả lỗi `NewsAnalysisClaimLost`.
- Thời hạn một claim là 3 phút. Gọi lại cùng đầu vào có thể thu hồi claim hết hạn và thử lại, tối đa 3 claim kể cả lần đầu. `expire_interrupted_news_attempts()` đóng các claim hết hạn, kể cả khi bài đã đổi phiên bản. Đây là thao tác nội bộ, không gửi nội dung hoặc tự lên lịch.
- Các lỗi timeout, kết nối, rate limit và provider tạm thời không khả dụng có thể thử lại sau 1 phút. Lỗi xác thực, phản hồi sai hoặc validator từ chối kết thúc xử lý của khóa đó. Lỗi cấu hình trước khi giữ chỗ không tạo bản ghi. Retry trong mỗi claim vẫn theo CF-009A, tối đa hai lần thử lại theo cấu hình. Với ba claim, giới hạn lý thuyết là chín lần gọi transport. Nếu provider đã nhận yêu cầu trước khi worker gián đoạn, phục hồi có thể gửi thêm yêu cầu. Tính duy nhất áp dụng cho kết quả thành công theo khóa trong PostgreSQL.
- Thành công lưu JSON đã qua validator, dẫn chứng, cờ rà ngữ nghĩa và thời điểm hoàn tất UTC. Thất bại chỉ lưu mã lỗi và vị trí trường. Kho lưu hash và cấu hình provider/model. Credential, prompt nguyên văn, phản hồi thô và toàn văn nguồn nằm ngoài hợp đồng lưu trữ. Khi vận hành cần định danh model đã ghim hoặc cơ chế xác nhận model thực của provider nếu dùng alias.

Kiểm thử tích hợp sử dụng fixture, mock transport và PostgreSQL test, bao gồm hai kết nối độc lập cạnh tranh cùng một khóa. Chưa nối worker, n8n hoặc API đọc kết quả AI. Chưa cấp quyền nội dung thực, gọi LLM thật, dùng bộ holdout hoặc nghiệm thu R10.
