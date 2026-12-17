# Crawler và pipeline dữ liệu khóa học SmartEdu

Thư mục này gồm hai phần:

- **Crawler** thu thập metadata khóa học Udemy ra CSV. Crawler đang bị khóa cho đến khi có văn bản cho phép.
- **Pipeline ngoại tuyến 5 bước** (Raw → Staging → Taxonomy → Khử trùng → DQ) để tạo bản phát hành `dataset_version`, nạp vào database và kiểm chứng thủ công.

Mọi lệnh dưới đây chạy **từ thư mục `nhom07-65httt/data`**.

## Cài đặt

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Chạy nhanh toàn bộ pipeline

```powershell
python pipeline_cli.py audit                        # báo cáo baseline của CSV Udemy cũ
python pipeline_cli.py robots-audit                 # kiểm toán bản chụp robots.txt (không truy cập mạng)
python pipeline_cli.py ingest --source internal     # tạo lô Raw từ khóa nội bộ -> in ra batch_id, ví dụ internal-20261217-122829
python pipeline_cli.py ingest --source legacy       # tạo lô Raw từ CSV Udemy cũ -> in ra batch_id, ví dụ legacy-20261217-122830
python pipeline_cli.py transform --batch-id <internal-...>
python pipeline_cli.py transform --batch-id <legacy-...>
python pipeline_cli.py release --batch-id <internal-...> <legacy-...> --version 0.1.0
python pipeline_cli.py db-load --version 0.1.0              # chỉ kiểm tra (dry-run)
python pipeline_cli.py db-load --version 0.1.0 --write      # nạp vào SQLite
python pipeline_cli.py verify-sample --batch-id <internal-...> <legacy-...>
python pipeline_cli.py verify-score                  # chấm phiếu datasets/reports/verification/sheet.csv
```

Nếu muốn chạy lại `release` với cùng `--version`, hãy xóa `datasets/releases/<version>` trước hoặc dùng số phiên bản mới; bản phát hành không bị ghi đè. Tương tự, `verify-sample` không ghi đè phiếu đã có, để tránh mất kết quả đã điền.

## Các bước của pipeline

| Bước | Lệnh | Kết quả |
|---|---|---|
| 0. Kiểm kê nguồn | `audit`, `robots-audit` | `datasets/reports/baseline.md`, `datasets/reports/robots.md` |
| 1. Raw bất biến theo lô | `ingest --source legacy\|internal` | `datasets/raw/<batch_id>/records.jsonl` + `manifest.json` (SHA-256 tệp nguồn). Lô đã tạo không bị ghi đè. |
| 2. Staging: làm sạch, chuẩn hóa | `transform` | Unicode NFC, giải mã HTML, chuẩn hóa URL/thời lượng/ngôn ngữ/cấp độ. Giá và thời lượng thiếu giữ `null`. Gắn `offer_type` (`EXTERNAL_REFERENCE` / `INTERNAL`). |
| 3. Ánh xạ Skill Taxonomy | `transform` | Dùng `../taxonomy/skills.json` để gắn `skills` và `skill_ids`. Kỹ năng chỉ được suy luận khi nguồn không nêu, và luôn có cờ rà soát. |
| 4. Khử trùng 2 tầng | `transform` | Tầng 1: trùng `(source_name, source_course_id)` hoặc URL → `exact_duplicate`. Tầng 2: tiêu đề giống ≥ 0,9 → `near_duplicate`, ghi vào `datasets/reports/<batch>/near_duplicates.json`. |
| 5. Cờ chất lượng DQ | `transform` | Gắn `quality_flags` và `quality_status`, tạo báo cáo `datasets/reports/<batch>/dq.md`. Chỉ bản ghi không còn cờ mới vào `datasets/approved/`. |
| Phát hành | `release` | `datasets/releases/<version>/courses.jsonl`, `courses.csv`, `metadata.json` (thống kê, lô nguồn, phiên bản taxonomy, checksum). |
| Nạp DB | `db-load --write` | `datasets/db/smartedu_dataset.sqlite` (bảng `dataset_versions`, `courses`, `course_skills`, `lessons`, `quiz_questions`) và `datasets/reports/db_load_<version>.json`. |
| Kiểm chứng 30 mẫu | `verify-sample`, `verify-score` | Phiếu `datasets/reports/verification/sheet.csv` (kèm `sample.json`, kết quả chấm `result.md`). Xem quy trình trong `datasets/verification_protocol.md`. |

Đặc điểm của bước nạp DB:
- Toàn bộ chạy trong một transaction, upsert theo `course_id`, nên nạp lại cùng một phiên bản không làm tăng số dòng.
- Sau khi nạp, số dòng trong DB được đối chiếu với bản phát hành; nếu lệch thì rollback.
- Nếu `courses.jsonl` không khớp checksum trong `metadata.json`, lệnh từ chối nạp.

Kết quả hiện tại:
- Bản phát hành `0.1.0` gồm 24 khóa `INTERNAL` (72 bài học, 240 câu Quiz).
- 3.001 bản ghi Udemy cũ đều ở trạng thái `needs_review` vì thiếu mô tả và cấp độ. Pipeline không tự bịa dữ liệu nên chúng chưa vào bản phát hành.

## Dữ liệu

| Tệp | Nội dung |
|---|---|
| `datasets/udemy_courses.csv` | CSV Udemy cũ, 3.001 dòng, crawl ngày 18/11/2026. Giữ nguyên, không sửa. |
| `datasets/internal/courses.json` | 24 khóa SmartEdu tự biên soạn (5 tiếng Anh, 19 tiếng Việt). Mỗi khóa có 3 bài học và Quiz 10 câu (4 lựa chọn, có giải thích). |
| `datasets/sources.md` | Danh mục nguồn, trạng thái pháp lý, robots |
| `datasets/sources/udemy/robots_2026-12-17.txt` | Bản chụp robots.txt kèm `.meta.json` (thời điểm tải, SHA-256) |
| `datasets/schema_dictionary.md` | Từ điển trường dữ liệu (schema 1.1) và danh sách cờ chất lượng |
| `datasets/verification_protocol.md` | Quy trình kiểm chứng thủ công 30 mẫu |

Git chỉ theo dõi `manifest.json` của các lô Raw, Staging và Approved. Các tệp `*.jsonl` lớn và file SQLite có thể tạo lại bằng lệnh nên được bỏ qua trong `.gitignore`.

## Crawler Udemy

### Quyền thu thập

`source_authorized: false` nên crawler chưa gửi request nào; lệnh crawl thật sẽ báo lỗi cho đến khi có văn bản cho phép hoặc API được phê duyệt. Robots.txt không thay thế sự cho phép đó: Udemy không chặn `/course/<slug>/`, nhưng Điều khoản sử dụng hạn chế truy cập tự động.

Crawler xử lý robots.txt và khoảng nghỉ như sau:
- Tự so khớp quy tắc robots theo RFC 9309, hỗ trợ ký tự `*` và `$`.
- Nếu không đọc được robots.txt thì mặc định chặn (fail closed).
- Khoảng nghỉ giữa hai request lấy giá trị lớn hơn giữa `request_delay` và `Crawl-delay`.

### Metadata thu thập (crawler v2)

Crawler đọc JSON-LD `schema.org/Course` trước, sau đó mới dùng thẻ meta và nội dung trang. Các trường thu được:
- Mô tả: `description`
- Kỹ năng: `skills` (lấy từ `about` / `keywords`)
- Giảng viên và nhà cung cấp: `instructors`, `provider`
- Đánh giá: `rating`, `rating_count`
- Giá: `price`, `currency`
- Phân loại: `level`, `language`, `category`
- Nội dung: `duration` (kể cả dạng ISO-8601), `lecture_count`, `section_count`
- Mục tiêu, yêu cầu đầu vào, đối tượng học: `learning_objectives`, `requirements`, `target_audience`, lưu dạng mảng JSON
- Khác: `certificate`, `last_updated`, `image_url`

CSV của crawler v2 có thêm 3 cột `description`, `skills`, `provider`. Crawler từ chối ghi nối vào CSV cũ 27 cột, nên mặc định ghi ra tệp mới `datasets/udemy_courses_v2.csv`.

### Kiểm tra không truy cập mạng

```powershell
Copy-Item config.udemy.example.yaml config.udemy.yaml
python crawl.py --config config.udemy.yaml --max-pages 1 --max-courses 10 --dry-run
```

Kết quả dry-run cần có `network_requests: 0`. Không bật `source_authorized` khi chưa có căn cứ cho phép.

### Crawl giới hạn số lượng (sau khi có văn bản cho phép)

```powershell
Copy-Item config.udemy.example.yaml config.udemy.100.yaml
notepad config.udemy.100.yaml
```

Trong `config.udemy.100.yaml`, đặt:

```yaml
output_file: "datasets/udemy_courses_100.csv"
max_courses: 100
max_total_courses: 100
append: false
source_authorized: true
authorization_reference: "MA-VAN-BAN-HOAC-API"
```

Thay `authorization_reference` bằng mã hoặc liên kết văn bản cho phép thực tế, rồi chạy:

```powershell
python crawl.py --config config.udemy.100.yaml --max-courses 100
```

Với `crawl_mode: "sitemap"`, đặt `--max-courses 0` và `max_total_courses: 0` để bỏ giới hạn số lượng; crawler sẽ đi qua mọi URL khóa học có trong sitemap. `--max-pages` chỉ áp dụng cho `crawl_mode: "listing"`. Sau khi crawl, đặt `sources.legacy_csv` trong `config.yaml` trỏ tới tệp mới rồi chạy lại pipeline.

## Kiểm thử

```powershell
python -m unittest discover -s tests -v
```

Bộ test gồm 40 test, không truy cập mạng:

| Tệp | Phạm vi |
|---|---|
| `tests/test_pipeline.py` | Làm sạch, chuẩn hóa, NULL, taxonomy, khử trùng, Raw bất biến, release, bộ khóa nội bộ |
| `tests/test_release_and_verification.py` | Khóa INTERNAL từ Raw đến Release, cờ Quiz/bài học, nạp SQLite idempotent/rollback/checksum, lấy mẫu và chấm kiểm chứng, robots |
| `tests/test_scraper.py` | Parser JSON-LD (fixture tự viết), fallback meta, sitemap, crawler bị khóa khi chưa có quyền, bảo vệ CSV cũ |
