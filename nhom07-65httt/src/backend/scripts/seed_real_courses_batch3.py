"""Third batch of 10 complete real courses (#21-#30) covering Flutter & Dart Mobile Dev,
Golang Microservices, AWS Cloud & Terraform, Data Engineering (PySpark/Kafka/dbt),
Graphic Design & Typography, Content Marketing & Copywriting, Agile/Scrum & Product Ownership,
Corporate Finance & Valuation (NYU Stern), IELTS Academic 4 Skills, and Negotiation & Executive Communication.

Every YouTube video ID has been verified live & embeddable via YouTube's official oEmbed API.
"""

from __future__ import annotations

from typing import Any

BATCH3_REAL_COURSES: list[dict[str, Any]] = [
    # ─── 21. FLUTTER & DART MOBILE DEVELOPMENT ────────────────────────────
    {
        "title": "Phát triển Ứng dụng Di động Đa nền tảng với Flutter & Dart",
        "category_name": "Lập trình",
        "price_vnd": 299000,
        "level": "BEGINNER",
        "language": "vi",
        "thumbnail_video": "VPvVD8t02U8",
        "description": (
            "Khóa học lập trình ứng dụng di động iOS & Android từ một mã nguồn duy nhất bằng Flutter và ngôn ngữ Dart. "
            "Học viên nắm vững cú pháp Dart hiện đại (Null Safety, Async/Await), kiến trúc Widget Tree, "
            "quản lý trạng thái (State Management), điều hướng màn hình, kết nối REST API/Firebase và đóng gói phát hành lên Store."
        ),
        "requirements": "Biết lập trình cơ bản (biến, hàm, hướng đối tượng). Cài sẵn Flutter SDK và VS Code hoặc Android Studio.",
        "learning_outcomes": [
            "Thành thạo ngôn ngữ Dart hiện đại: Sound Null Safety, Future/Stream và lập trình hướng đối tượng",
            "Thiết kế giao diện Mobile mượt mà 60–120fps bằng StatelessWidget, StatefulWidget và Material 3",
            "Xây dựng ứng dụng đa nền tảng hoàn chỉnh có gọi API, lưu trạng thái và sẵn sàng phát hành iOS/Android",
        ],
        "tags": ["Flutter", "Dart", "Mobile", "Cross-Platform", "Android", "iOS"],
        "sections": [
            {
                "title": "Chương 1: Ngôn ngữ Dart & Kiến trúc Widget trong Flutter",
                "description": "Nắm chắc nền tảng Dart và tư duy xây dựng giao diện khai báo (Declarative UI).",
                "lessons": [
                    {
                        "title": "Bài 1: Ngôn ngữ Dart Toàn tập — Null Safety, OOP & Bất đồng bộ",
                        "description": "Khóa học Dart đầy đủ từ cơ bản đến nâng cao (freeCodeCamp.org).",
                        "video_id": "Ej_Pcr4uC2Q",
                        "video_duration": 3600,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Làm chủ kiểu dữ liệu, **Sound Null Safety** (`String?`, `??`, `?.`) giúp loại bỏ lỗi NullPointerException ngay từ lúc biên dịch.
- Hiểu lập trình hướng đối tượng trong Dart (`class`, `mixin`, `abstract`) và bất đồng bộ với `Future`, `async/await`, `Stream`.

## Ví dụ mẫu Dart chuẩn
```dart
Future<List<String>> fetchCourses() async {
  await Future.delayed(const Duration(milliseconds: 300));
  return ['Flutter', 'FastAPI', 'PostgreSQL'];
}
```

*Nguồn bài giảng video: freeCodeCamp.org — Dart Programming Tutorial (YouTube Embed).*""",
                        "mindmap": "# Bài 1: Ngôn ngữ Dart\n## Cốt lõi\n- Sound Null Safety\n- Collections & Generics\n## Nâng cao\n- Class, Mixin, Extension\n- Future & Stream",
                    },
                    {
                        "title": "Bài 2: Tư duy Flutter — Widget Tree, Hot Reload & Layout Cơ bản",
                        "description": "Khởi động nhanh kiến trúc Flutter (Fireship).",
                        "video_id": "1xipg02Wu8s",
                        "video_duration": 720,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Hiểu triết lý **"Everything is a Widget"** trong Flutter: từ `Text`, `Padding`, `Row/Column` đến `Scaffold`.
- Phân biệt `StatelessWidget` (giao diện tĩnh theo dữ liệu đầu vào) và `StatefulWidget` (có `setState` cập nhật lại cây Widget).

## Nguyên tắc hiệu năng
- Ưu tiên dùng từ khóa `const` cho Widget bất biến để Flutter không phải rebuild lại khung hình thừa.

*Nguồn bài giảng video: Fireship — Flutter Basic Training (YouTube Embed).*""",
                        "mindmap": "# Bài 2: Kiến trúc Flutter\n## Widget Tree\n- StatelessWidget\n- StatefulWidget\n## Layout\n- Row / Column / Stack\n- Hot Reload & const",
                    },
                ],
            },
            {
                "title": "Chương 2: State Management, Kết nối Backend & Phát hành Ứng dụng",
                "description": "Xây dựng ứng dụng Mobile hoàn chỉnh kết nối dữ liệu thực tế.",
                "lessons": [
                    {
                        "title": "Bài 3: Xây dựng Ứng dụng Flutter Thực chiến & Quản lý State",
                        "description": "Crash course xây dựng ứng dụng Flutter hoàn chỉnh (Academind).",
                        "video_id": "x0uinJvhNxI",
                        "video_duration": 3600,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Chia nhỏ màn hình thành các Widget độc lập, truyền dữ liệu và callback gọn gàng.
- Xử lý danh sách dài hiệu quả bằng `ListView.builder` (lazy rendering chỉ dựng phần tử đang hiển thị).

## Checklist UI di động
- Luôn bọc vùng giao diện bằng `SafeArea` để tránh tai thỏ/thanh trạng thái.
- Kiểm tra hiển thị trên cả màn hình nhỏ (360dp) và tablet.

*Nguồn bài giảng video: Academind — Flutter Crash Course for Beginners (YouTube Embed).*""",
                        "mindmap": "# Bài 3: State & UI Thực chiến\n## Tối ưu danh sách\n- ListView.builder\n- SafeArea & Responsive\n## State\n- Lifting State Up\n- Provider / Riverpod",
                    },
                    {
                        "title": "Bài 4: Dự án Mobile Fullstack — Auth, REST API/Firebase & Đóng gói Store",
                        "description": "Khóa học xây dựng và triển khai ứng dụng Flutter end-to-end (freeCodeCamp.org).",
                        "video_id": "VPvVD8t02U8",
                        "video_duration": 3600,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Gọi REST API bằng gói `http`/`dio`, phân giải JSON an toàn sang Model và xử lý trạng thái Loading/Error/Empty.
- Tổ chức cấu trúc dự án theo tính năng (`features/auth`, `features/courses`), viết Unit/Widget Test và build file `.aab` (Android) / `.ipa` (iOS).

*Nguồn bài giảng video: freeCodeCamp.org — Flutter Course for Beginners (YouTube Embed).*""",
                        "mindmap": "# Bài 4: Ứng dụng Fullstack\n## Dữ liệu\n- REST API & JSON Model\n- Auth Token Storage\n## Phát hành\n- Widget Tests\n- Build APK/AAB & iOS",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra: Flutter & Dart Đa nền tảng",
            "description": "Đánh giá kiến thức Dart Null Safety, Widget Tree và xây dựng ứng dụng Flutter.",
            "questions": [
                (
                    "Ưu điểm chính của Sound Null Safety trong ngôn ngữ Dart là gì?",
                    [
                        "Tăng kích thước file APK",
                        "Phát hiện lỗi truy cập giá trị null ngay tại thời điểm biên dịch, giảm crash lúc chạy",
                        "Bắt buộc dùng JavaScript thay cho Dart",
                        "Tự động xóa dữ liệu người dùng",
                    ],
                    1,
                    "Sound Null Safety buộc kiểu biến mặc định không được null trừ khi khai báo dấu `?`, giúp ngăn lỗi null ngay lúc compile.",
                ),
                (
                    "Widget nào phù hợp nhất để hiển thị danh sách 1.000 khóa học mà vẫn giữ cuộn mượt?",
                    [
                        "Column bọc toàn bộ 1.000 phần tử cùng lúc",
                        "ListView.builder (render lười các phần tử nằm trong khung nhìn)",
                        "Container tĩnh",
                        "Stack chồng tất cả lên nhau",
                    ],
                    1,
                    "ListView.builder chỉ tạo và render các item đang nằm trong vùng hiển thị, tiết kiệm RAM và giữ 60–120fps.",
                ),
                (
                    "Khi nào nên thêm từ khóa `const` trước constructor của một Widget trong Flutter?",
                    [
                        "Khi Widget có dữ liệu bất biến để Flutter tái sử dụng mà không rebuild thừa",
                        "Chỉ khi dùng trên iOS",
                        "Khi muốn tắt Hot Reload",
                        "Không bao giờ nên dùng const",
                    ],
                    0,
                    "Widget `const` được khởi tạo lúc biên dịch và Flutter bỏ qua việc rebuild nhánh đó khi cha gọi setState.",
                ),
                (
                    "Sự khác biệt cốt lõi giữa StatelessWidget và StatefulWidget là gì?",
                    [
                        "StatelessWidget không hiển thị được hình ảnh",
                        "StatefulWidget duy trì đối tượng State có thể thay đổi theo thời gian và gọi setState để cập nhật UI",
                        "StatefulWidget chỉ chạy trên web",
                        "Cả hai giống hệt nhau",
                    ],
                    1,
                    "StatefulWidget tách đối tượng State có vòng đời dài hơn Widget để lưu trữ dữ liệu thay đổi và vẽ lại UI khi cần.",
                ),
            ],
        },
        "assignment": {
            "title": "Dự án thực hành: Ứng dụng Mobile Learning Hub bằng Flutter",
            "description": "Xây dựng ứng dụng Flutter 3 màn hình kết nối API danh sách khóa học và quản lý danh sách yêu thích.",
            "instructions": (
                "1. Khởi tạo dự án Flutter với Material 3, tách thư mục models/, services/ và screens/.\n"
                "2. Xây dựng 3 màn hình: Danh sách khóa học (ListView.builder + tìm kiếm), Chi tiết khóa học và Danh sách đã lưu.\n"
                "3. Xử lý đầy đủ 3 trạng thái Loading, Error (có nút Thử lại) và Empty State."
            ),
        },
    },
    # ─── 22. GOLANG SYSTEMS & MICROSERVICES ───────────────────────────────
    {
        "title": "Lập trình Hệ thống & Microservices Hiệu năng cao với Golang (Go)",
        "category_name": "Lập trình",
        "price_vnd": 399000,
        "level": "INTERMEDIATE",
        "language": "vi",
        "thumbnail_video": "yyUHQIec83I",
        "description": (
            "Làm chủ ngôn ngữ Go (Golang) — lựa chọn hàng đầu cho Backend hiệu năng cao, Microservices và công cụ Cloud-Native "
            "(Docker, Kubernetes, Terraform). Học viên thực hành cú pháp Go chuẩn, Interface, xử lý lỗi tường minh, "
            "đồng thời với Goroutines & Channels, và xây dựng HTTP API chịu tải cao."
        ),
        "requirements": "Đã có nền tảng lập trình backend cơ bản với bất kỳ ngôn ngữ nào (Python, JS, Java hoặc C/C++).",
        "learning_outcomes": [
            "Viết mã Go chuẩn mực: struct, slice, map, pointer, interface và xử lý error không ngoại lệ ẩn",
            "Thiết kế chương trình xử lý song song an toàn với Goroutines, Channels, WaitGroup và Context",
            "Xây dựng RESTful Microservice biên dịch ra binary siêu nhẹ chạy trong Docker Multi-stage",
        ],
        "tags": ["Golang", "Go", "Microservices", "Concurrency", "Backend"],
        "sections": [
            {
                "title": "Chương 1: Nền tảng Ngôn ngữ Go & Tư duy Thiết kế Tối giản",
                "description": "Từ tổng quan kiến trúc biên dịch của Go đến thành thạo struct, slice và package.",
                "lessons": [
                    {
                        "title": "Bài 1: Tổng quan Golang trong 100 giây — Vì sao Cloud-Native chọn Go?",
                        "description": "Giới thiệu nhanh ưu điểm biên dịch tĩnh và đồng thời của Go (Fireship).",
                        "video_id": "446E-r0rXHI",
                        "video_duration": 180,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Hiểu lý do Go biên dịch thẳng ra **single static binary** (không cần VM nặng), khởi động tính bằng mili-giây và tốn ít RAM.
- Nắm bộ công cụ tích hợp sẵn: `go mod`, `go test`, `go fmt`, `go vet`.

*Nguồn bài giảng video: Fireship — Go in 100 Seconds (YouTube Embed).*""",
                        "mindmap": "# Bài 1: Tổng quan Go\n## Ưu điểm\n- Static Binary siêu nhẹ\n- Garbage Collector độ trễ thấp\n## Toolchain\n- go mod / go test / go fmt",
                    },
                    {
                        "title": "Bài 2: Khóa học Golang Toàn tập — Biến, Struct, Package & Error Handling",
                        "description": "Khóa học Golang thực chiến từ cơ bản đến ứng dụng (TechWorld with Nana).",
                        "video_id": "yyUHQIec83I",
                        "video_duration": 3600,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Làm chủ `slice` vs `array`, `map`, con trỏ (`*T`, `&x`) và khai báo phương thức trên `struct`.
- Thực hành mẫu xử lý lỗi tường minh `val, err := doWork(); if err != nil { return err }` đặc trưng của Go.

```go
type Course struct {
    ID       string `json:"id"`
    Title    string `json:"title"`
    PriceVND int    `json:"price_vnd"`
}
```

*Nguồn bài giảng video: TechWorld with Nana — Golang Tutorial for Beginners (YouTube Embed).*""",
                        "mindmap": "# Bài 2: Cốt lõi Go\n## Cấu trúc dữ liệu\n- Slice & Map\n- Struct & Pointer\n## Thiết kế\n- Implicit Interface\n- Explicit Error Handling",
                    },
                ],
            },
            {
                "title": "Chương 2: Concurrency (Goroutines/Channels) & Dự án Backend Go",
                "description": "Xử lý hàng chục nghìn tác vụ đồng thời và xây dựng HTTP service chuẩn production.",
                "lessons": [
                    {
                        "title": "Bài 3: Lập trình Đồng thời trong Go — Goroutines, Channels & Select",
                        "description": "Giải thích trực quan mô hình CSP Concurrency của Go (Jake Wright).",
                        "video_id": "LvgVSSpwND8",
                        "video_duration": 1680,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Hiểu phương châm kinh điển của Go: *"Do not communicate by sharing memory; instead, share memory by communicating."*
- Sử dụng `go func()`, `chan`, `select`, `sync.WaitGroup` và kiểm tra race condition bằng lệnh `go test -race ./...`.

*Nguồn bài giảng video: Jake Wright — Concurrency in Go (YouTube Embed).*""",
                        "mindmap": "# Bài 3: Concurrency\n## Nguyên lý CSP\n- Goroutines siêu nhẹ\n- Buffered & Unbuffered Channels\n## An toàn\n- select & context.WithTimeout\n- go test -race",
                    },
                    {
                        "title": "Bài 4: Xây dựng HTTP Microservices & Dự án Thực chiến với Go",
                        "description": "Khóa học Go kèm dự án thực tế (freeCodeCamp.org).",
                        "video_id": "un6ZyFkqFKo",
                        "video_duration": 3600,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Xây dựng REST API với thư viện chuẩn `net/http`, middleware logging/recovery, graceful shutdown khi nhận tín hiệu `SIGTERM`.
- Đóng gói ứng dụng Go bằng Dockerfile multi-stage (`golang:1.22-alpine` → `scratch`/`distroless`) chỉ nặng ~15MB.

*Nguồn bài giảng video: freeCodeCamp.org — Go Programming Course with Bonus Projects (YouTube Embed).*""",
                        "mindmap": "# Bài 4: Go Microservices\n## HTTP Server\n- net/http & JSON encoding\n- Graceful Shutdown\n## Triển khai\n- Context cancellation\n- Multi-stage Docker (~15MB)",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra: Golang & Xử lý Đồng thời",
            "description": "Kiểm tra hiểu biết về ngôn ngữ Go, Goroutines, Channels và kiến trúc Microservices.",
            "questions": [
                (
                    "Vì sao Goroutine tiêu tốn ít tài nguyên hơn nhiều so với OS Thread truyền thống?",
                    [
                        "Vì Goroutine không chạy trên CPU",
                        "Goroutine có stack khởi tạo rất nhỏ (~2KB) và được Go runtime ghép kênh (M:N) lên số ít OS thread",
                        "Goroutine không thể gọi hàm",
                        "Goroutine chỉ chạy được 1 tác vụ mỗi giây",
                    ],
                    1,
                    "Go scheduler quản lý hàng trăm nghìn goroutines trong user-space với stack tự giãn bắt đầu chỉ ~2KB.",
                ),
                (
                    "Lệnh nào trong Go giúp phát hiện lỗi tranh chấp dữ liệu (data race) khi chạy kiểm thử?",
                    [
                        "go fmt -all",
                        "go test -race ./...",
                        "go doc -race",
                        "go clean -cache",
                    ],
                    1,
                    "Cờ `-race` kích hoạt Race Detector tích hợp sẵn của Go để báo chính xác nơi đọc/ghi đồng thời không an toàn.",
                ),
                (
                    "Interface trong Go được triển khai (implement) theo cơ chế nào?",
                    [
                        "Bắt buộc khai báo từ khóa `implements` như Java",
                        "Ngầm định (implicitly): bất kỳ kiểu dữ liệu nào có đủ các phương thức của interface đều thỏa mãn interface đó",
                        "Chỉ dùng được với kiểu số nguyên",
                        "Go không có interface",
                    ],
                    1,
                    "Triển khai ngầm định giúp giảm phụ thuộc chặt giữa các package và dễ viết mock test.",
                ),
                (
                    "Gói `context.Context` trong HTTP handler của Go chủ yếu dùng để làm gì?",
                    [
                        "Vẽ giao diện HTML",
                        "Truyền tín hiệu hủy (cancellation), deadline/timeout và metadata theo vòng đời request",
                        "Thay thế cơ sở dữ liệu PostgreSQL",
                        "Tự động tạo mật khẩu",
                    ],
                    1,
                    "Context giúp hủy truy vấn DB hoặc goroutine con ngay lập tức khi client ngắt kết nối hoặc hết timeout.",
                ),
            ],
        },
        "assignment": {
            "title": "Dự án thực hành: Concurrent URL Health Checker & REST API bằng Go",
            "description": "Xây dựng dịch vụ Go kiểm tra trạng thái song song danh sách endpoint sử dụng Worker Pool và Channels.",
            "instructions": (
                "1. Tạo Worker Pool gồm N goroutines đọc URL từ channel và trả kết quả HTTP status + latency về channel kết quả.\n"
                "2. Áp dụng `context.WithTimeout` 3 giây cho từng request và viết HTTP endpoint `POST /api/check`.\n"
                "3. Chạy `go test -race ./...` đảm bảo 0 data race và đính kèm Dockerfile multi-stage."
            ),
        },
    },
    # ─── 23. AWS CLOUD & TERRAFORM INFRASTRUCTURE ─────────────────────────
    {
        "title": "Điện toán Đám mây AWS & Hạ tầng Cloud Production (Solutions Architect)",
        "category_name": "Lập trình",
        "price_vnd": 449000,
        "level": "INTERMEDIATE",
        "language": "vi",
        "thumbnail_video": "Ia-UEYYR44s",
        "description": (
            "Lộ trình làm chủ nền tảng đám mây Amazon Web Services (AWS) theo khung chứng chỉ Cloud Practitioner "
            "và Solutions Architect Associate, kết hợp Infrastructure as Code (Terraform). Học viên nắm vững IAM, VPC, "
            "EC2, S3, RDS, CloudFront, Load Balancing và tự động hóa hạ tầng sản xuất an toàn, tối ưu chi phí."
        ),
        "requirements": "Hiểu cơ bản về mạng máy tính (IP, DNS, HTTP/HTTPS) và Linux/Docker.",
        "learning_outcomes": [
            "Thiết kế kiến trúc AWS đạt chuẩn Well-Architected Framework: bảo mật IAM Least Privilege, VPC Public/Private Subnet",
            "Lựa chọn và kết hợp đúng các dịch vụ lõi: EC2, Auto Scaling, ALB, S3, RDS Multi-AZ và CloudFront",
            "Tự động hóa khởi tạo hạ tầng AWS lặp lại được, kiểm soát phiên bản bằng Terraform (IaC)",
        ],
        "tags": ["AWS", "Cloud", "Terraform", "DevOps", "Solutions Architect"],
        "sections": [
            {
                "title": "Chương 1: Nền tảng Điện toán Đám mây & Các Dịch vụ Lõi AWS",
                "description": "Hiểu hạ tầng toàn cầu AWS, mô hình trách nhiệm chung và các dịch vụ cơ bản.",
                "lessons": [
                    {
                        "title": "Bài 1: Điện toán Đám mây là gì & Tổng quan Hệ sinh thái AWS",
                        "description": "Giới thiệu chính thức từ Amazon Web Services.",
                        "video_id": "a9__D53WsUs",
                        "video_duration": 300,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Hiểu sự khác biệt giữa CapEx (đầu tư phần cứng cố định) và OpEx (trả theo mức sử dụng trên Cloud).
- Nắm khái niệm **Region**, **Availability Zone (AZ)** và **Edge Location** giúp triển khai hệ thống có độ sẵn sàng cao.

*Nguồn bài giảng video: Amazon Web Services — What is AWS? (YouTube Embed).*""",
                        "mindmap": "# Bài 1: Tổng quan AWS\n## Hạ tầng toàn cầu\n- Regions\n- Availability Zones (AZ)\n- Edge Locations\n## Lợi ích\n- Pay-as-you-go\n- Elasticity",
                    },
                    {
                        "title": "Bài 2: Khóa học AWS Cloud Practitioner — IAM, EC2, S3, RDS & Pricing",
                        "description": "Giáo trình chuẩn chứng chỉ AWS Cloud Practitioner (freeCodeCamp.org).",
                        "video_id": "SOTamWNgDKc",
                        "video_duration": 3600,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Áp dụng **Shared Responsibility Model**: AWS bảo vệ hạ tầng vật lý (*Security OF the Cloud*), khách hàng bảo vệ dữ liệu, IAM và cấu hình OS (*Security IN the Cloud*).
- Thiết lập nguyên tắc đặc quyền tối thiểu (**Least Privilege**) trên IAM, bật MFA cho root account và lưu trữ đối tượng an toàn trên Amazon S3.

*Nguồn bài giảng video: freeCodeCamp.org — AWS Certified Cloud Practitioner Course (YouTube Embed).*""",
                        "mindmap": "# Bài 2: Dịch vụ Lõi AWS\n## Bảo mật\n- Shared Responsibility\n- IAM Roles & Least Privilege\n## Compute & Storage\n- EC2 & Auto Scaling\n- S3 & RDS",
                    },
                ],
            },
            {
                "title": "Chương 2: Kiến trúc Solutions Architect & Tự động hóa Hạ tầng với Terraform",
                "description": "Thiết kế kiến trúc chịu lỗi cao và quản lý Cloud bằng mã nguồn (IaC).",
                "lessons": [
                    {
                        "title": "Bài 3: Kiến trúc AWS Solutions Architect — VPC, ALB, High Availability & CDN",
                        "description": "Giáo trình AWS Solutions Architect Associate (freeCodeCamp.org).",
                        "video_id": "Ia-UEYYR44s",
                        "video_duration": 3600,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Thiết kế mạng **VPC** phân tách rõ Public Subnet (ALB, NAT Gateway) và Private Subnet (App Server, RDS Database không lộ IP công cộng).
- Sử dụng **Multi-AZ RDS** cho khả năng tự động failover và **Read Replica** để mở rộng tải đọc.

*Nguồn bài giảng video: freeCodeCamp.org — AWS Solutions Architect Associate (YouTube Embed).*""",
                        "mindmap": "# Bài 3: Solutions Architect\n## Mạng VPC\n- Public vs Private Subnets\n- Security Groups & NACL\n## Độ sẵn sàng cao\n- ALB + Auto Scaling Group\n- RDS Multi-AZ & CloudFront",
                    },
                    {
                        "title": "Bài 4: Infrastructure as Code (IaC) — Tự động hóa AWS bằng Terraform",
                        "description": "Khóa học Terraform thực chiến trên AWS (freeCodeCamp.org).",
                        "video_id": "SLB_c_ayRMo",
                        "video_duration": 3600,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Thay thế thao tác bấm tay (ClickOps) dễ lỗi bằng file cấu hình HCL khai báo trong Git.
- Nắm vòng đời lệnh chuẩn: `terraform init` → `terraform plan` (xem trước thay đổi) → `terraform apply` → `terraform destroy` và quản lý Remote State trên S3 + DynamoDB Lock.

*Nguồn bài giảng video: freeCodeCamp.org — Terraform Course for AWS (YouTube Embed).*""",
                        "mindmap": "# Bài 4: Terraform IaC\n## Vòng đời\n- init / plan / apply / destroy\n## Thực hành chuẩn\n- Modules tái sử dụng\n- Remote State S3 + Lock",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra: Điện toán Đám mây AWS & Terraform",
            "description": "Đánh giá kiến thức VPC, bảo mật IAM, độ sẵn sàng cao và quy trình Terraform.",
            "questions": [
                (
                    "Trong kiến trúc VPC an toàn trên AWS, cơ sở dữ liệu RDS nên được đặt ở đâu?",
                    [
                        "Public Subnet với Security Group mở 0.0.0.0/0",
                        "Private Subnet chỉ cho phép kết nối từ Security Group của tầng ứng dụng",
                        "Trực tiếp trên Amazon S3 Public Bucket",
                        "Trên trình duyệt người dùng",
                    ],
                    1,
                    "Đặt RDS ở Private Subnet không có Public IP và khóa Security Group theo nguồn app giúp loại bỏ truy cập trái phép từ Internet.",
                ),
                (
                    "Theo AWS Shared Responsibility Model, phần nào thuộc trách nhiệm của khách hàng?",
                    [
                        "Bảo vệ an ninh vật lý trung tâm dữ liệu AWS",
                        "Quản lý quyền IAM, mã hóa dữ liệu ứng dụng và cấu hình Security Group",
                        "Thay thế ổ cứng hỏng tại máy chủ vật lý của AWS",
                        "Vận hành hệ thống điều hòa phòng máy AWS",
                    ],
                    1,
                    "AWS chịu trách nhiệm bảo mật *của* đám mây (hạ tầng vật lý), còn khách hàng bảo mật *bên trong* đám mây (IAM, dữ liệu, firewall).",
                ),
                (
                    "Lệnh Terraform nào cho phép xem trước danh sách tài nguyên sẽ được tạo/sửa/xóa mà chưa áp dụng thật?",
                    [
                        "terraform destroy",
                        "terraform plan",
                        "terraform push",
                        "terraform kill",
                    ],
                    1,
                    "`terraform plan` so sánh cấu hình HCL với state hiện tại để tạo execution plan an toàn trước khi `apply`.",
                ),
                (
                    "Triển khai RDS Multi-AZ mang lại lợi ích cốt lõi nào?",
                    [
                        "Tự động failover sang bản dự phòng ở Availability Zone khác khi AZ chính gặp sự cố",
                        "Giảm giá thuê máy chủ xuống 0 đồng",
                        "Tự động viết truy vấn SQL thay lập trình viên",
                        "Thay thế hoàn toàn nhu cầu sao lưu (backup)",
                    ],
                    0,
                    "RDS Multi-AZ nhân bản đồng bộ sang AZ dự phòng để đảm bảo High Availability khi bảo trì hoặc sự cố hạ tầng.",
                ),
            ],
        },
        "assignment": {
            "title": "Dự án thực hành: Thiết kế Sơ đồ Kiến trúc AWS 3-Tier & Script Terraform",
            "description": "Thiết kế kiến trúc web 3 tầng trên AWS và viết cấu hình Terraform khai báo VPC + S3 + EC2/ECS.",
            "instructions": (
                "1. Vẽ sơ đồ kiến trúc 3 tầng (CloudFront + ALB tại Public Subnet, App + RDS Multi-AZ tại Private Subnet trên 2 AZ).\n"
                "2. Viết file `main.tf` và `variables.tf` khai báo VPC, 2 subnet và 1 S3 bucket bật mã hóa SSE-S3, chặn Public Access.\n"
                "3. Đưa ra ước tính chi phí hàng tháng cơ bản và danh sách 5 nguyên tắc bảo mật IAM áp dụng."
            ),
        },
    },
    # ─── 24. DATA ENGINEERING: PYSPARK, KAFKA & DBT ───────────────────────
    {
        "title": "Kỹ thuật Dữ liệu (Data Engineering): PySpark, Apache Kafka & dbt",
        "category_name": "Trí tuệ nhân tạo",
        "price_vnd": 449000,
        "level": "INTERMEDIATE",
        "language": "vi",
        "thumbnail_video": "PHsC_t0j1dU",
        "description": (
            "Khóa học Kỹ thuật Dữ liệu hiện đại (Modern Data Stack) giúp bạn xây dựng hệ thống đường ống dữ liệu "
            "(ETL/ELT Pipeline) quy mô lớn phục vụ Business Intelligence và AI. Học viên thực hành xử lý dữ liệu lớn "
            "phân tán bằng PySpark, truyền tải sự kiện thời gian thực với Apache Kafka và mô hình hóa Data Warehouse bằng dbt."
        ),
        "requirements": "Nắm vững SQL (JOIN, GROUP BY, Window Functions) và lập trình Python cơ bản.",
        "learning_outcomes": [
            "Thiết kế kiến trúc Data Pipeline chuẩn Medallion (Bronze → Silver → Gold) cho doanh nghiệp",
            "Xử lý hàng triệu bản ghi phân tán với PySpark DataFrame và xây dựng luồng sự kiện thời gian thực qua Apache Kafka",
            "Biến đổi và kiểm thử chất lượng dữ liệu tự động trong Data Warehouse bằng dbt (Data Build Tool)",
        ],
        "tags": ["Data Engineering", "PySpark", "Kafka", "dbt", "ETL", "Data Warehouse"],
        "sections": [
            {
                "title": "Chương 1: Kiến trúc Data Pipeline Hiện đại & Xử lý Dữ liệu lớn với PySpark",
                "description": "Hiểu toàn cảnh Data Engineering và xử lý dữ liệu phân tán bằng Apache Spark.",
                "lessons": [
                    {
                        "title": "Bài 1: Nhập môn Kỹ thuật Dữ liệu — ETL vs ELT, Data Lake & Warehouse",
                        "description": "Khóa học Data Engineering cho người mới bắt đầu (freeCodeCamp.org).",
                        "video_id": "PHsC_t0j1dU",
                        "video_duration": 3600,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Phân biệt rõ **OLTP** (PostgreSQL giao dịch trực tuyến) và **OLAP** (Data Warehouse phân tích báo cáo, Star Schema).
- Hiểu kiến trúc **Medallion**: tầng *Bronze* (dữ liệu thô), *Silver* (đã làm sạch, chuẩn hóa), *Gold* (bảng tổng hợp sẵn cho BI/Dashboard).

*Nguồn bài giảng video: freeCodeCamp.org — Data Engineering Course for Beginners (YouTube Embed).*""",
                        "mindmap": "# Bài 1: Nền tảng Data Engineering\n## Hệ thống\n- OLTP vs OLAP\n- Data Lake vs Data Warehouse\n## Kiến trúc\n- ETL vs ELT\n- Bronze → Silver → Gold",
                    },
                    {
                        "title": "Bài 2: Xử lý Dữ liệu Lớn Phân tán với PySpark DataFrame",
                        "description": "Hướng dẫn thực hành PySpark từ cơ bản đến tối ưu (freeCodeCamp.org).",
                        "video_id": "_C8kWso4ne4",
                        "video_duration": 3600,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Hiểu cơ chế **Lazy Evaluation** của Spark: các phép biến đổi (`filter`, `select`, `groupBy`) chỉ thực sự chạy khi gặp hành động (`show`, `count`, `write`).
- Tránh lỗi hiệu năng phổ biến như `Data Skew` và ưu tiên lưu trữ định dạng cột nén **Parquet** thay vì CSV.

*Nguồn bài giảng video: freeCodeCamp.org — PySpark Tutorial (YouTube Embed).*""",
                        "mindmap": "# Bài 2: PySpark\n## Cơ chế\n- Lazy Evaluation\n- Transformations vs Actions\n## Tối ưu\n- Định dạng Parquet\n- Partitioning & Broadcast Join",
                    },
                ],
            },
            {
                "title": "Chương 2: Streaming Thời gian thực với Apache Kafka & Modeling bằng dbt",
                "description": "Kết hợp luồng sự kiện thời gian thực và chuẩn hóa tầng phân tích bằng dbt.",
                "lessons": [
                    {
                        "title": "Bài 3: Apache Kafka — Topics, Partitions, Consumer Groups & Event Streaming",
                        "description": "Crash course kiến trúc nội bộ Apache Kafka (Hussein Nasser).",
                        "video_id": "R873BlNVUB4",
                        "video_duration": 2700,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Hiểu kiến trúc **Distributed Commit Log** của Kafka: Producer ghi sự kiện vào `Topic/Partition`, Consumer Group đọc song song và lưu vết bằng `Offset`.
- Ứng dụng Kafka cho nhật ký hành vi học viên (clickstream), đồng bộ đơn hàng và cảnh báo thời gian thực.

*Nguồn bài giảng video: Hussein Nasser — Apache Kafka Crash Course (YouTube Embed).*""",
                        "mindmap": "# Bài 3: Apache Kafka\n## Kiến trúc\n- Broker, Topic & Partition\n- Offset & Retention\n## Mở rộng\n- Producer Partition Key\n- Consumer Group Parallelism",
                    },
                    {
                        "title": "Bài 4: Biến đổi & Kiểm thử Dữ liệu Data Warehouse với dbt",
                        "description": "Xây dựng dự án dbt đầu tiên từ A đến Z (Kahan Data Solutions).",
                        "video_id": "5rNquRnNb4E",
                        "video_duration": 1800,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Áp dụng tư duy kỹ thuật phần mềm vào SQL phân tích: mỗi bảng biến đổi là một model `.sql` có kiểm soát phiên bản Git và tự động vẽ đồ thị phụ thuộc (**Lineage DAG**).
- Viết kiểm thử dữ liệu khai báo (`not_null`, `unique`, `relationships`, `accepted_values`) chạy ngay trong CI/CD trước khi dữ liệu lên dashboard Superset.

*Nguồn bài giảng video: Kahan Data Solutions — Intro to Data Build Tool (dbt) (YouTube Embed).*""",
                        "mindmap": "# Bài 4: dbt Modeling\n## Mô hình hóa\n- Staging → Marts (Fact/Dim)\n- ref() & Lineage DAG\n## Data Quality\n- Schema Tests (unique/not_null)\n- Auto Documentation",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra: Kỹ thuật Dữ liệu Hiện đại",
            "description": "Kiểm tra kiến thức kiến trúc ELT, PySpark, Apache Kafka và dbt.",
            "questions": [
                (
                    "Trong Apache Spark, 'Lazy Evaluation' có nghĩa là gì?",
                    [
                        "Spark bỏ qua toàn bộ dữ liệu lỗi",
                        "Spark xây dựng kế hoạch thực thi tối ưu từ các phép Transformation và chỉ tính toán khi gọi Action",
                        "Spark chạy chậm hơn Pandas 10 lần",
                        "Spark chỉ xử lý được file CSV nhỏ hơn 10MB",
                    ],
                    1,
                    "Nhờ Lazy Evaluation, Catalyst Optimizer của Spark có thể gộp filter/projection để tối ưu trước khi chạy thật trên cluster.",
                ),
                (
                    "Trong Apache Kafka, đơn vị nào cho phép chia nhỏ tải và đọc song song trong một Consumer Group?",
                    [
                        "Partition của một Topic",
                        "Một file JSON duy nhất",
                        "Một bảng tạm HTML",
                        "Trình duyệt web",
                    ],
                    0,
                    "Mỗi Partition được gán cho tối đa một consumer trong cùng Consumer Group, do đó số partition quyết định độ song song tối đa.",
                ),
                (
                    "Vì sao định dạng tệp Parquet thường vượt trội hơn CSV trong Data Lake/Analytics?",
                    [
                        "Parquet là định dạng hướng cột (columnar), nén tốt và chỉ cần đọc đúng các cột câu truy vấn cần",
                        "Parquet có thể mở trực tiếp bằng Notepad",
                        "Parquet không lưu được kiểu số",
                        "Parquet không hỗ trợ Spark",
                    ],
                    0,
                    "Lưu trữ hướng cột giúp giảm mạnh I/O đĩa và dung lượng lưu trữ khi chạy các truy vấn tổng hợp OLAP.",
                ),
                (
                    "Vai trò chính của dbt (Data Build Tool) trong quy trình ELT là gì?",
                    [
                        "Thu thập dữ liệu cảm biến IoT",
                        "Quản lý tầng Transform (T) bằng SQL mô-đun hóa, có Lineage DAG, version control và data quality tests",
                        "Thay thế hoàn toàn cơ sở dữ liệu PostgreSQL",
                        "Thiết kế giao diện frontend",
                    ],
                    1,
                    "dbt biến các câu lệnh SQL chuyển đổi trong Data Warehouse thành quy trình kỹ thuật phần mềm có kiểm thử tự động.",
                ),
            ],
        },
        "assignment": {
            "title": "Dự án thực hành: Thiết kế Pipeline ELT Star Schema cho Hệ thống LMS",
            "description": "Xây dựng đặc tả đường ống dữ liệu từ PostgreSQL OLTP sang tầng Gold Fact/Dimension phục vụ phân tích BI.",
            "instructions": (
                "1. Thiết kế lược đồ Star Schema gồm bảng Fact (`fct_enrollments`) và 3 bảng Dimension (`dim_students`, `dim_courses`, `dim_date`).\n"
                "2. Viết 2 truy vấn SQL dạng dbt model (`stg_enrollments.sql` và `fct_daily_revenue.sql`) kèm file `schema.yml` định nghĩa test `not_null` và `unique`.\n"
                "3. Mô tả cách dùng Kafka để đẩy sự kiện `lesson_completed` theo thời gian thực vào tầng Bronze."
            ),
        },
    },
    # ─── 25. GRAPHIC DESIGN, COLOR, TYPOGRAPHY & LAYOUT ───────────────────
    {
        "title": "Thiết kế Đồ họa Chuyên nghiệp, Màu sắc, Typography & Bố cục",
        "category_name": "Thiết kế",
        "price_vnd": 249000,
        "level": "BEGINNER",
        "language": "vi",
        "thumbnail_video": "GQS7wPujL2k",
        "description": (
            "Nền tảng mỹ thuật ứng dụng và thiết kế đồ họa bài bản cho người mới bắt đầu, Marketer và Product Designer. "
            "Học viên nắm vững 6 nguyên lý thị giác cốt lõi, lý thuyết màu sắc (Color Theory), nghệ thuật chữ (Typography) "
            "và hệ lưới bố cục (Layout & Composition) để tạo ấn phẩm số và bộ nhận diện thương hiệu chuyên nghiệp."
        ),
        "requirements": "Không yêu cầu năng khiếu vẽ tay. Có thể thực hành trên Figma, Canva hoặc Adobe Illustrator.",
        "learning_outcomes": [
            "Vận dụng nhuần nhuyễn nguyên lý thị giác: Tương phản, Phân cấp, Cân bằng, Lặp lại và Khoảng trắng",
            "Phối bảng màu thương hiệu khoa học theo bánh xe màu (Complementary, Analogous, Triadic) và tâm lý màu sắc",
            "Chọn, kết hợp cặp phông chữ (Font Pairing) và dàn trang theo lưới bố cục sạch đẹp, dễ đọc",
        ],
        "tags": ["Graphic Design", "Typography", "Color Theory", "Branding", "Layout"],
        "sections": [
            {
                "title": "Chương 1: Nguyên lý Thiết kế Đồ họa & Lý thuyết Màu sắc",
                "description": "Hiểu ngôn ngữ thị giác và cách màu sắc dẫn dắt cảm xúc người xem.",
                "lessons": [
                    {
                        "title": "Bài 1: Nền tảng Thiết kế Đồ họa — Hình khối, Tương phản & Phân cấp Thị giác",
                        "description": "Khóa học Graphic Design căn bản hoàn chỉnh (Envato).",
                        "video_id": "GQS7wPujL2k",
                        "video_duration": 2400,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Nắm bộ quy tắc **CRAP** trong thiết kế: *Contrast* (Tương phản), *Repetition* (Lặp lại đồng nhất), *Alignment* (Căn thẳng hàng), *Proximity* (Nhóm các phần tử liên quan gần nhau).
- Biết cách dùng **Visual Hierarchy** để mắt người xem đọc đúng thứ tự: Tiêu đề chính → Thông điệp phụ → Nút hành động (CTA).

*Nguồn bài giảng video: Envato — Graphic Design Basics Free Course (YouTube Embed).*""",
                        "mindmap": "# Bài 1: Nền tảng Đồ họa\n## Nguyên lý CRAP\n- Contrast (Tương phản)\n- Repetition (Nhất quán)\n- Alignment & Proximity\n## Phân cấp\n- Kích thước & Trọng lượng\n- Khoảng trắng (Whitespace)",
                    },
                    {
                        "title": "Bài 2: Lý thuyết Màu sắc — Bánh xe Màu, Phối màu & Tâm lý Thương hiệu",
                        "description": "Phân tích chuyên sâu yếu tố Màu sắc trong thiết kế (Gareth David Studio).",
                        "video_id": "byDNMLTuOqI",
                        "video_duration": 1080,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Phân biệt **Hue** (sắc độ), **Saturation** (độ bão hòa), **Value/Lightness** (độ sáng tối) và không gian màu **RGB** (màn hình) vs **CMYK** (in ấn).
- Áp dụng quy tắc **60–30–10**: 60% màu nền trung tính, 30% màu phụ trợ, 10% màu nhấn (Accent) cho CTA.

*Nguồn bài giảng video: Gareth David Studio — Colour Visual Element of Graphic Design (YouTube Embed).*""",
                        "mindmap": "# Bài 2: Lý thuyết Màu sắc\n## Thuộc tính\n- Hue / Saturation / Value\n- RGB (Web) vs CMYK (In)\n## Phối màu\n- Quy tắc 60-30-10\n- Analogous & Complementary",
                    },
                ],
            },
            {
                "title": "Chương 2: Nghệ thuật Chữ (Typography) & Dàn trang Bố cục Chuyên nghiệp",
                "description": "Làm chủ chữ viết và không gian để mọi ấn phẩm đều sắc nét, hiện đại.",
                "lessons": [
                    {
                        "title": "Bài 3: Typography Toàn diện — Serif, Sans-Serif, Kerning & Font Pairing",
                        "description": "Nghệ thuật sử dụng chữ trong thiết kế đồ họa (Gareth David Studio).",
                        "video_id": "d5ZbjSUku44",
                        "video_duration": 1200,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Phân biệt các nhóm chữ **Serif** (cổ điển, uy tín), **Sans-Serif** (hiện đại, tối ưu màn hình), **Display** và **Monospace**.
- Tinh chỉnh **Leading** (khoảng cách dòng 1.4–1.6 cho văn bản dài), **Tracking** và giới hạn tối đa **2 họ phông chữ** trong một ấn phẩm.

*Nguồn bài giảng video: Gareth David Studio — Typography Visual Element of Graphic Design (YouTube Embed).*""",
                        "mindmap": "# Bài 3: Typography\n## Phân loại\n- Serif vs Sans-Serif\n- Display & Monospace\n## Tinh chỉnh\n- Leading & Tracking\n- Tối đa 2 Font Families",
                    },
                    {
                        "title": "Bài 4: Bố cục & Dàn trang (Layout & Composition) — Lưới & Khoảng trắng",
                        "description": "Nguyên tắc bố cục và khoảng trắng trong thiết kế đồ họa (GCFLearnFree).",
                        "video_id": "a5KYlHNKQB8",
                        "video_duration": 360,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Hiểu vai trò của **Whitespace (Negative Space)** — khoảng trắng không phải là vùng bỏ phí mà là "không khí" giúp nội dung chính nổi bật và sang trọng.
- Sử dụng quy tắc một phần ba (**Rule of Thirds**) và lưới 12 cột để căn chỉnh poster, slide thuyết trình và banner mạng xã hội.

*Nguồn bài giảng video: GCFLearnFree — Beginning Graphic Design: Layout & Composition (YouTube Embed).*""",
                        "mindmap": "# Bài 4: Bố cục & Lưới\n## Không gian\n- Whitespace / Negative Space\n- Margin & Padding đồng đều\n## Căn chỉnh\n- Rule of Thirds\n- Grid System",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra: Thiết kế Đồ họa, Màu sắc & Typography",
            "description": "Kiểm tra nguyên lý thị giác, phối màu 60-30-10, không gian màu và typography.",
            "questions": [
                (
                    "Khi xuất file thiết kế để đi in offset tờ rơi/brochure, nên sử dụng hệ màu nào?",
                    [
                        "RGB",
                        "CMYK",
                        "Hex Web Color",
                        "Grayscale duy nhất",
                    ],
                    1,
                    "CMYK (Cyan, Magenta, Yellow, Key/Black) là hệ màu trừ chuẩn cho mực in, tránh lệch màu khi đưa ra nhà in.",
                ),
                (
                    "Quy tắc phối màu 60–30–10 trong thiết kế giao diện và ấn phẩm có ý nghĩa gì?",
                    [
                        "Dùng 60 màu khác nhau trên một trang",
                        "60% màu chủ đạo/nền, 30% màu bổ trợ và 10% màu nhấn nổi bật cho điểm kêu gọi hành động",
                        "Chỉ dùng 10% diện tích cho văn bản",
                        "Giảm độ sáng màn hình xuống 60%",
                    ],
                    1,
                    "Tỷ lệ 60–30–10 giúp bố cục hài hòa, dễ chịu cho mắt và làm nổi bật rõ nút CTA hoặc thông điệp trọng tâm.",
                ),
                (
                    "Nguyên tắc Proximity (Gần kề) trong bố cục yêu cầu điều gì?",
                    [
                        "Nhóm các phần tử có liên quan về mặt ngữ nghĩa lại gần nhau để người xem hiểu cấu trúc ngay lập tức",
                        "Đặt mọi chữ dính sát vào lề ảnh",
                        "Xóa toàn bộ khoảng trắng trên trang",
                        "Dùng ít nhất 6 phông chữ khác nhau",
                    ],
                    0,
                    "Gần kề giúp mắt người gom nhóm thông tin tự nhiên mà không cần thêm quá nhiều đường kẻ hay khung viền rối mắt.",
                ),
                (
                    "Để văn bản đoạn dài dễ đọc trên web/slide, khoảng cách dòng (Line Height / Leading) lý tưởng thường nằm trong khoảng nào?",
                    [
                        "0.8 đến 0.9 lần cỡ chữ",
                        "1.4 đến 1.6 lần cỡ chữ",
                        "3.5 lần cỡ chữ",
                        "Bằng đúng 0",
                    ],
                    1,
                    "Line-height từ 1.4–1.6 tạo độ thoáng vừa đủ để mắt chuyển dòng chính xác, giảm mỏi mắt khi đọc văn bản dài.",
                ),
            ],
        },
        "assignment": {
            "title": "Dự án thực hành: Bộ Nhận diện Mini & Banner Khóa học",
            "description": "Thiết kế bảng hướng dẫn phong cách (Mini Brand Style Guide) và 2 banner quảng bá khóa học đồng nhất.",
            "instructions": (
                "1. Xây dựng Mini Style Guide gồm: Bảng màu 60-30-10 (kèm mã Hex), cặp 2 phông chữ hỗ trợ tiếng Việt (Heading + Body) và hệ khoảng cách.\n"
                "2. Thiết kế 1 Banner ngang (1200x628) và 1 Poster vuông (1080x1080) áp dụng đúng quy tắc phân cấp thị giác và khoảng trắng.\n"
                "3. Nộp link Figma/Canva hoặc ảnh xuất PNG kèm giải thích ngắn lý do chọn màu và phông chữ."
            ),
        },
    },
    # ─── 26. CONTENT MARKETING, COPYWRITING & STORYTELLING ────────────────
    {
        "title": "Content Marketing, Copywriting Thuyết phục & Nghệ thuật Kể chuyện Thương hiệu",
        "category_name": "Marketing",
        "price_vnd": 249000,
        "level": "BEGINNER",
        "language": "vi",
        "thumbnail_video": "0R_3iarc8IA",
        "description": (
            "Học cách tạo ra nội dung mang lại khách hàng bền vững thay vì chỉ chạy quảng cáo đốt tiền. "
            "Khóa học kết hợp chiến lược Product-led Content Marketing của Ahrefs, kỹ thuật viết quảng cáo chuyển đổi "
            "(AIDA, PAS, Value Proposition) và khoa học kể chuyện (Storytelling) giúp bài viết, landing page và email tăng tỷ lệ chuyển đổi."
        ),
        "requirements": "Không yêu cầu kinh nghiệm Marketing trước. Phù hợp sinh viên, chủ doanh nghiệp nhỏ và người xây thương hiệu cá nhân.",
        "learning_outcomes": [
            "Xây dựng chiến lược Content Marketing gắn chặt với sản phẩm (Product-led Content) và hành trình khách hàng",
            "Viết tiêu đề, landing page và email bán hàng thuyết phục bằng công thức PAS, AIDA và Proof Stacking",
            "Ứng dụng cấu trúc Storytelling kích hoạt cảm xúc và niềm tin thương hiệu trên đa kênh số",
        ],
        "tags": ["Content Marketing", "Copywriting", "Storytelling", "Branding", "Growth"],
        "sections": [
            {
                "title": "Chương 1: Chiến lược Content Marketing & Product-Led Content",
                "description": "Lập kế hoạch nội dung thu hút đúng đối tượng khách hàng mục tiêu.",
                "lessons": [
                    {
                        "title": "Bài 1: Content Marketing Toàn tập — Chiến lược, Kênh Phân phối & Đo lường",
                        "description": "Hướng dẫn Content Marketing cho người mới (Ahrefs).",
                        "video_id": "0R_3iarc8IA",
                        "video_duration": 1800,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Hiểu sự khác biệt giữa viết bài "câu view" và **Content Marketing có mục tiêu kinh doanh** (thu hút khách hàng tiềm năng theo từng giai đoạn nhận biết → cân nhắc → quyết định).
- Tái sử dụng 1 nội dung trụ cột (Pillar Content) thành bài blog, chuỗi bài mạng xã hội, video ngắn và newsletter.

*Nguồn bài giảng video: Ahrefs — Content Marketing For Beginners (YouTube Embed).*""",
                        "mindmap": "# Bài 1: Content Marketing\n## Chiến lược\n- Chân dung độc giả\n- Phễu nội dung TOFU/MOFU/BOFU\n## Phân phối\n- Pillar Content\n- Repurposing đa kênh",
                    },
                    {
                        "title": "Bài 2: Product-Led Content — Lồng ghép Sản phẩm Tự nhiên để Tạo Doanh thu",
                        "description": "Cách Ahrefs biến bài viết hướng dẫn thành cỗ máy tăng trưởng (Ahrefs).",
                        "video_id": "xOB-Pa2aERs",
                        "video_duration": 900,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Áp dụng **Business Potential Score (0–3)**: ưu tiên chủ đề mà sản phẩm của bạn là công cụ tự nhiên giúp độc giả giải quyết vấn đề.
- Thay vì chèn banner quảng cáo gượng ép, minh họa thẳng cách dùng sản phẩm qua ảnh chụp thực tế và case study.

*Nguồn bài giảng video: Ahrefs — Product-led Content (YouTube Embed).*""",
                        "mindmap": "# Bài 2: Product-Led Content\n## Chọn chủ đề\n- Business Potential Score\n- Search Intent thực\n## Triển khai\n- Giải quyết nỗi đau trước\n- Minh họa bằng sản phẩm thật",
                    },
                ],
            },
            {
                "title": "Chương 2: Copywriting Chuyển đổi & Khoa học Kể chuyện (Storytelling)",
                "description": "Viết câu chữ đánh trúng tâm lý khách hàng và kể câu chuyện khó quên.",
                "lessons": [
                    {
                        "title": "Bài 3: Copywriting Thực chiến — Công thức PAS, AIDA & Viết Lợi ích (Benefits)",
                        "description": "Khóa học Copywriting thực hành cho người mới (Mike Nardi).",
                        "video_id": "Pum2gV7N_9A",
                        "video_duration": 2400,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Phân biệt **Tính năng (Feature)** vs **Lợi ích thực tế (Benefit)**: khách hàng không mua "khóa học 20 video", họ mua "năng lực tự xây dự án và vượt qua phỏng vấn thực tập".
- Áp dụng khung **PAS** (*Problem → Agitate → Solution*) và viết lời kêu gọi hành động (CTA) rõ ràng, giảm rủi ro.

*Nguồn bài giảng video: Mike Nardi — Practical Copywriting Course for Beginners (YouTube Embed).*""",
                        "mindmap": "# Bài 3: Copywriting\n## Tư duy\n- Feature vs Benefit\n- Nghiên cứu giọng khách hàng\n## Công thức\n- AIDA & PAS\n- Headline & CTA mạnh",
                    },
                    {
                        "title": "Bài 4: Khoa học Kể chuyện (Storytelling) — Kích hoạt Cảm xúc & Ghi nhớ",
                        "description": "Bài nói TEDx nổi tiếng về khoa học thần kinh của Storytelling (David JP Phillips).",
                        "video_id": "Nj-hdQMa3uA",
                        "video_duration": 1000,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Hiểu cơ chế **"Angel's Cocktail"** (Dopamine tạo tập trung, Oxytocin tạo đồng cảm và tin tưởng, Endorphin tạo thư giãn) khi kể chuyện thương hiệu.
- Biết cách ghi lại kho câu chuyện thật của khách hàng (Before → Struggle → Turning Point → After) để đưa vào bài bán hàng và thuyết trình.

*Nguồn bài giảng video: TEDx Talks — The Magical Science of Storytelling (YouTube Embed).*""",
                        "mindmap": "# Bài 4: Storytelling\n## Khoa học não bộ\n- Dopamine (Hồi hộp)\n- Oxytocin (Đồng cảm)\n## Ứng dụng\n- Câu chuyện khách hàng\n- Case Study chuyển hóa",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra: Content Marketing & Copywriting",
            "description": "Đánh giá hiểu biết về Product-led Content, công thức viết chuyển đổi và Storytelling.",
            "questions": [
                (
                    "Điểm cốt lõi của Product-Led Content (nội dung gắn với sản phẩm) là gì?",
                    [
                        "Chỉ viết bài tự khen sản phẩm mà không quan tâm nhu cầu người đọc",
                        "Chọn chủ đề giải quyết vấn đề thực của khách hàng và lồng ghép sản phẩm như một phần tự nhiên của giải pháp",
                        "Ẩn hoàn toàn tên thương hiệu trong bài viết",
                        "Sao chép bài viết của đối thủ",
                    ],
                    1,
                    "Product-led Content tạo giá trị thực trước rồi minh họa cách sản phẩm giúp người đọc thực thi nhanh và hiệu quả hơn.",
                ),
                (
                    "Trong công thức Copywriting PAS, chữ 'A' (Agitate) có vai trò gì?",
                    [
                        "Làm rõ hậu quả và cảm xúc khó chịu nếu vấn đề không được giải quyết, tạo động lực hành động",
                        "Đưa ra mã giảm giá ngay câu đầu tiên",
                        "Kết thúc bài viết thật nhanh",
                        "Liệt kê thông số kỹ thuật dài dòng",
                    ],
                    0,
                    "Agitate giúp người đọc cảm nhận rõ chi phí của việc trì hoãn trước khi bạn giới thiệu giải pháp (Solution).",
                ),
                (
                    "Câu nào dưới đây viết theo hướng Lợi ích (Benefit) thay vì chỉ liệt kê Tính năng (Feature)?",
                    [
                        "Nền tảng sử dụng PostgreSQL 16 và Redis",
                        "Gợi ý chính xác lộ trình học phù hợp lịch rảnh, giúp bạn tiết kiệm 50% thời gian tự mò mẫm",
                        "Hệ thống có 14 bảng cơ sở dữ liệu",
                        "Giao diện viết bằng TypeScript",
                    ],
                    1,
                    "Lợi ích trả lời thẳng câu hỏi 'Điều này giúp cuộc sống/công việc của tôi tốt hơn như thế nào?'.",
                ),
                (
                    "Theo David JP Phillips, hormone nào được tiết ra nhờ câu chuyện đồng cảm, giúp người nghe tin tưởng thương hiệu hơn?",
                    [
                        "Cortisol",
                        "Oxytocin",
                        "Adrenaline thuần túy",
                        "Melatonin",
                    ],
                    1,
                    "Oxytocin gắn với sự đồng cảm, gắn kết và tin cậy — yếu tố cốt lõi biến người đọc thành khách hàng trung thành.",
                ),
            ],
        },
        "assignment": {
            "title": "Dự án thực hành: Viết Landing Page & Kế hoạch Content 4 Tuần",
            "description": "Xây dựng bộ nội dung hoàn chỉnh cho một khóa học trên Learning Hub gồm Landing Page Copy và 4 bài Product-led Content.",
            "instructions": (
                "1. Viết nội dung Landing Page theo khung PAS/AIDA gồm: Tiêu đề chính (Headline), Sub-headline, 5 lợi ích nổi bật, 1 câu chuyện chuyển hóa học viên và CTA.\n"
                "2. Lập lịch 4 bài blog/post Product-led Content cho từng giai đoạn phễu (TOFU → MOFU → BOFU), chấm Business Potential Score (0–3).\n"
                "3. Nộp bản Markdown hoàn chỉnh kèm 3 phương án tiêu đề A/B testing."
            ),
        },
    },
    # ─── 27. AGILE, SCRUM MASTER & PRODUCT OWNERSHIP ──────────────────────
    {
        "title": "Quản trị Dự án Agile, Scrum Master & Sở hữu Sản phẩm (Product Ownership)",
        "category_name": "Kinh doanh",
        "price_vnd": 299000,
        "level": "BEGINNER",
        "language": "vi",
        "thumbnail_video": "J-psYRsMZ1A",
        "description": (
            "Làm chủ phương pháp quản trị dự án linh hoạt Agile và khung làm việc Scrum đang được áp dụng tại hầu hết "
            "công ty công nghệ toàn cầu. Học viên hiểu rõ 3 vai trò Scrum (Product Owner, Scrum Master, Developers), "
            "4 sự kiện Sprint, cách viết User Story, ước lượng Story Points và tối ưu hóa giá trị bàn giao qua từng chu kỳ."
        ),
        "requirements": "Phù hợp sinh viên CNTT/Kinh tế, Business Analyst, Product Owner, Project Manager và lập trình viên làm việc nhóm.",
        "learning_outcomes": [
            "Phân biệt tư duy Agile vs Waterfall và áp dụng đúng 4 giá trị của Tuyên ngôn Agile vào dự án thực tế",
            "Điều phối trọn vẹn 1 vòng đời Sprint: Sprint Planning, Daily Scrum, Sprint Review và Sprint Retrospective",
            "Quản trị Product Backlog hiệu quả: viết User Story chuẩn INVEST, tiêu chí chấp nhận và sắp xếp ưu tiên theo giá trị",
        ],
        "tags": ["Agile", "Scrum", "Project Management", "Product Owner", "Leadership"],
        "sections": [
            {
                "title": "Chương 1: Tư duy Agile & Khung làm việc Scrum Chuẩn Quốc tế",
                "description": "Hiểu bản chất linh hoạt thích ứng và các thành phần cốt lõi của Scrum.",
                "lessons": [
                    {
                        "title": "Bài 1: Agile là gì? So sánh Agile vs Waterfall & Tuyên ngôn Agile",
                        "description": "Giải thích súc tích và chính xác bản chất Agile (Mark Shead).",
                        "video_id": "Z9QbYZh1YXY",
                        "video_duration": 720,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Nắm 4 giá trị cốt lõi trong **Agile Manifesto**: ưu tiên *Cá nhân & tương tác*, *Phần mềm chạy được*, *Hợp tác khách hàng* và *Phản hồi với thay đổi*.
- Hiểu vì sao dự án phần mềm nhiều biến động thất bại khi dùng Waterfall cứng nhắc và cần phản hồi ngắn theo từng vòng lặp (Iteration).

*Nguồn bài giảng video: Mark Shead — What is Agile? (YouTube Embed).*""",
                        "mindmap": "# Bài 1: Tư duy Agile\n## 4 Giá trị cốt lõi\n- Con người & Tương tác\n- Phần mềm chạy được\n- Hợp tác khách hàng\n- Thích ứng thay đổi",
                    },
                    {
                        "title": "Bài 2: Tổng quan Scrum trong 7 Phút — 3 Vai trò, 3 Tạo tác & 5 Sự kiện",
                        "description": "Bức tranh cô đọng toàn bộ khung Scrum (Uzility).",
                        "video_id": "9TycLR0TqFA",
                        "video_duration": 450,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Phân định rõ trách nhiệm: **Product Owner** (tối đa hóa giá trị sản phẩm — *làm đúng việc*), **Developers** (tự tổ chức xây dựng Increment — *làm việc đúng cách*), **Scrum Master** (tháo gỡ rào cản và huấn luyện quy trình).
- Nắm 3 tạo tác minh bạch: *Product Backlog*, *Sprint Backlog* và *Increment* đạt chuẩn **Definition of Done (DoD)**.

*Nguồn bài giảng video: Uzility — Introduction to Scrum (YouTube Embed).*""",
                        "mindmap": "# Bài 2: Khung Scrum\n## 3 Vai trò\n- Product Owner\n- Scrum Master\n- Developers\n## 3 Tạo tác\n- Product Backlog\n- Sprint Backlog\n- Increment (DoD)",
                    },
                ],
            },
            {
                "title": "Chương 2: Sở hữu Sản phẩm (Product Ownership) & Điều phối Thực chiến",
                "description": "Kỹ năng ưu tiên Backlog, ước lượng và cải tiến liên tục cho đội ngũ công nghệ.",
                "lessons": [
                    {
                        "title": "Bài 3: Agile Product Ownership — Cân bằng Giá trị, Rủi ro & Tốc độ Đội ngũ",
                        "description": "Bài giảng kinh điển của tác giả mô hình Spotify (Henrik Kniberg).",
                        "video_id": "502ILHjX9EE",
                        "video_duration": 960,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Hiểu nghệ thuật **nói Không** của Product Owner: xây ít tính năng hơn nhưng đúng thứ khách hàng thực sự dùng để tránh nợ kỹ thuật và phình to sản phẩm.
- Tránh áp lực ép tốc độ ngắn hạn gây sập chất lượng; cân bằng giữa *Build the right thing*, *Build the thing right* và *Build it fast*.

*Nguồn bài giảng video: Henrik Kniberg — Agile Product Ownership in a Nutshell (YouTube Embed).*""",
                        "mindmap": "# Bài 3: Product Ownership\n## Quyết định\n- Sắp xếp ưu tiên theo Giá trị/Chi phí\n- Kỹ năng nói Không\n## Chất lượng\n- Tránh nợ kỹ thuật\n- Phản hồi sớm từ người dùng",
                    },
                    {
                        "title": "Bài 4: Khóa học Agile & Scrum Toàn tập — User Story, Planning Poker & Retrospective",
                        "description": "Khóa học thực hành quy trình Agile Scrum đầy đủ (Simplilearn).",
                        "video_id": "J-psYRsMZ1A",
                        "video_duration": 3600,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Viết User Story chuẩn: *"Với vai trò [người dùng], tôi muốn [hành động] để đạt được [giá trị]"* kèm **Acceptance Criteria** kiểm thử được.
- Sử dụng Planning Poker (dãy Fibonacci `1, 2, 3, 5, 8, 13`), biểu đồ Burndown Chart và tổ chức Sprint Retrospective cải tiến quy trình thực sự.

*Nguồn bài giảng video: Simplilearn — Agile Full Course & Scrum Tutorial (YouTube Embed).*""",
                        "mindmap": "# Bài 4: Thực chiến Scrum\n## Lập kế hoạch\n- User Story (INVEST)\n- Acceptance Criteria & Story Points\n## Cải tiến\n- Burndown Chart\n- Sprint Review vs Retrospective",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra: Quản trị Dự án Agile & Scrum",
            "description": "Đánh giá hiểu biết về vai trò Scrum, sự kiện Sprint và quản trị Product Backlog.",
            "questions": [
                (
                    "Ai là người chịu trách nhiệm duy nhất về việc sắp xếp thứ tự ưu tiên của Product Backlog?",
                    [
                        "Scrum Master",
                        "Product Owner",
                        "Khách hàng bên ngoài tự sửa trực tiếp",
                        "Quản trị viên hệ thống mạng",
                    ],
                    1,
                    "Trong Scrum Guide, Product Owner là một cá nhân duy nhất chịu trách nhiệm tối đa hóa giá trị sản phẩm và thứ tự Product Backlog.",
                ),
                (
                    "Sự khác biệt chính giữa Sprint Review và Sprint Retrospective là gì?",
                    [
                        "Sprint Review kiểm tra sản phẩm (Increment) với các bên liên quan; Sprint Retrospective nhìn lại quy trình & cách làm việc của đội ngũ để cải tiến",
                        "Cả hai đều là buổi họp điểm danh 15 phút mỗi sáng",
                        "Sprint Review chỉ dành cho giám đốc tài chính",
                        "Sprint Retrospective dùng để viết code",
                    ],
                    0,
                    "Review tập trung vào *sản phẩm* (what we built), còn Retrospective tập trung vào *cách làm việc* (how we work together).",
                ),
                (
                    "Mục đích chính của buổi họp Daily Scrum (tối đa 15 phút) là gì?",
                    [
                        "Báo cáo chi tiết từng dòng code để sếp chấm công",
                        "Giúp nhóm Developers đồng bộ tiến độ hướng tới Sprint Goal và phát hiện sớm các trở ngại",
                        "Thay đổi toàn bộ phạm vi dự án mỗi ngày",
                        "Đàm phán hợp đồng với khách hàng",
                    ],
                    1,
                    "Daily Scrum là cuộc họp điều phối nội bộ của Developers cho 24 giờ tiếp theo, không phải buổi báo cáo kiểm soát.",
                ),
                (
                    "Definition of Done (DoD) trong Scrum dùng để đảm bảo điều gì?",
                    [
                        "Tiêu chuẩn chất lượng chung mà mọi hạng mục phải đạt được (code review, test, tài liệu) trước khi coi là hoàn thành",
                        "Ngày hết hạn hợp đồng lao động",
                        "Danh sách tính năng đã bị hủy bỏ",
                        "Số giờ làm thêm của lập trình viên",
                    ],
                    0,
                    "DoD tạo sự minh bạch chung về chất lượng Increment, tránh tình trạng 'xong 90%' nhưng chưa test hay chưa deploy được.",
                ),
            ],
        },
        "assignment": {
            "title": "Dự án thực hành: Lập Kế hoạch Sprint 2 Tuần cho Tính năng Mới",
            "description": "Đóng vai Product Owner & Scrum Master xây dựng Product Backlog, User Stories và Sprint Plan hoàn chỉnh.",
            "instructions": (
                "1. Viết 6 User Stories theo chuẩn INVEST (kèm Acceptance Criteria và Story Points theo dãy Fibonacci) cho tính năng 'Chứng chỉ hoàn thành khóa học'.\n"
                "2. Sắp xếp ưu tiên Product Backlog và chọn phạm vi cho Sprint 1 (2 tuần) kèm Sprint Goal rõ ràng.\n"
                "3. Định nghĩa bộ tiêu chí Definition of Done (DoD) gồm ít nhất 5 mục và kịch bản chạy buổi Sprint Retrospective."
            ),
        },
    },
    # ─── 28. CORPORATE FINANCE, ACCOUNTING & VALUATION (NYU STERN) ─────────
    {
        "title": "Phân tích Báo cáo Tài chính Doanh nghiệp, Kế toán & Định giá (NYU Stern)",
        "category_name": "Tài chính",
        "price_vnd": 349000,
        "level": "INTERMEDIATE",
        "language": "vi",
        "thumbnail_video": "znmQ7oMiQrM",
        "description": (
            "Đọc vị sức khỏe tài chính doanh nghiệp từ góc nhìn kế toán quản trị và nhà đầu tư chuyên nghiệp. "
            "Học viên nắm vững 3 báo cáo tài chính cốt lõi (Bảng cân đối kế toán, Báo cáo kết quả kinh doanh, "
            "Lưu chuyển tiền tệ) kết hợp bài giảng định giá doanh nghiệp kinh điển từ GS. Aswath Damodaran (ĐH NYU Stern)."
        ),
        "requirements": "Không yêu cầu bằng cấp kế toán. Cần kỹ năng tính toán cơ bản và Excel/Google Sheets.",
        "learning_outcomes": [
            "Đọc hiểu mối liên kết chặt chẽ giữa Income Statement, Balance Sheet và Cash Flow Statement",
            "Tính toán và diễn giải các chỉ số tài chính trọng yếu: Biên lợi nhuận, ROE, ROIC, Debt/Equity và Free Cash Flow",
            "Hiểu nền tảng định giá nội tại (Intrinsic Valuation / DCF) và gắn kết câu chuyện kinh doanh với con số tài chính",
        ],
        "tags": ["Tài chính doanh nghiệp", "Kế toán", "Báo cáo tài chính", "Định giá DCF", "NYU Stern"],
        "sections": [
            {
                "title": "Chương 1: Nền tảng Kế toán & Đọc hiểu 3 Báo cáo Tài chính Cốt lõi",
                "description": "Hiểu ngôn ngữ của kinh doanh: doanh thu, lợi nhuận, tài sản và dòng tiền thực.",
                "lessons": [
                    {
                        "title": "Bài 1: Nguyên lý Kế toán Căn bản — Phương trình Kế toán & Ghi sổ Kép",
                        "description": "Hướng dẫn trực quan toàn bộ nền tảng kế toán (Accounting Stuff).",
                        "video_id": "yYX4bvQSqbo",
                        "video_duration": 840,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Nắm phương trình vàng: **Tài sản (Assets) = Nợ phải trả (Liabilities) + Vốn chủ sở hữu (Equity)**.
- Phân biệt kế toán **Dồn tích (Accrual Basis)** với kế toán **Tiền mặt (Cash Basis)** — lý do doanh nghiệp báo lãi trên sổ sách vẫn có thể phá sản vì cạn tiền mặt.

*Nguồn bài giảng video: Accounting Stuff — Accounting Basics Explained (YouTube Embed).*""",
                        "mindmap": "# Bài 1: Nguyên lý Kế toán\n## Phương trình cốt lõi\n- Assets = Liabilities + Equity\n- Ghi sổ kép (Debit / Credit)\n## Cơ sở ghi nhận\n- Accrual vs Cash Basis",
                    },
                    {
                        "title": "Bài 2: Ba Báo cáo Tài chính Cốt lõi & Mối liên kết giữa Lợi nhuận và Dòng tiền",
                        "description": "Hiểu trọn vẹn 3 báo cáo tài chính trong 8 phút (Accounting Stuff).",
                        "video_id": "Fi1wkUczuyk",
                        "video_duration": 540,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Hiểu vai trò từng báo cáo: **Income Statement** (hiệu quả kinh doanh trong một kỳ), **Balance Sheet** (ảnh chụp tài sản/nợ tại một thời điểm), **Cash Flow Statement** (dòng tiền thực từ Kinh doanh, Đầu tư và Tài chính).
- Nhận diện dấu hiệu cảnh báo sớm: lợi nhuận ròng tăng nhưng dòng tiền kinh doanh (CFO) âm kéo dài.

*Nguồn bài giảng video: Accounting Stuff — Financial Statements Basics (YouTube Embed).*""",
                        "mindmap": "# Bài 2: 3 Báo cáo Tài chính\n## Cấu trúc\n- Income Statement (P&L)\n- Balance Sheet\n- Cash Flow (CFO / CFI / CFF)\n## Tín hiệu sức khỏe\n- Free Cash Flow = CFO - CapEx",
                    },
                ],
            },
            {
                "title": "Chương 2: Định giá Doanh nghiệp & Giá trị Nội tại (GS. Aswath Damodaran)",
                "description": "Bài giảng chuẩn đại học NYU Stern về định giá tài sản và phân tích đầu tư.",
                "lessons": [
                    {
                        "title": "Bài 3: Nhập môn Định giá Doanh nghiệp — Giá trị Nội tại vs Giá thị trường",
                        "description": "Bài giảng NYU Stern — Session 1: Introduction to Valuation (Aswath Damodaran).",
                        "video_id": "znmQ7oMiQrM",
                        "video_duration": 3600,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Phân biệt **Valuation** (định giá dựa trên dòng tiền, tăng trưởng và rủi ro) với **Pricing** (định giá tương đối theo cung cầu thị trường và hệ số P/E, EV/EBITDA).
- Nhận diện định kiến (bias) của người phân tích và nguyên tắc giữ mô hình định giá đơn giản, minh bạch giả định.

*Nguồn bài giảng video: Aswath Damodaran (NYU Stern) — Session 1: Introduction to Valuation (YouTube Embed).*""",
                        "mindmap": "# Bài 3: Nhập môn Định giá\n## 3 Cách tiếp cận\n- Intrinsic Valuation (DCF)\n- Relative Pricing (P/E, EV/EBITDA)\n- Contingent Claim\n## Nguyên tắc\n- Cầu nối giữa Câu chuyện & Con số",
                    },
                    {
                        "title": "Bài 4: Nền tảng Chiết khấu Dòng tiền (DCF) — Tăng trưởng, Rủi ro & WACC",
                        "description": "Bài giảng NYU Stern — Session 2: Intrinsic Value Foundation (Aswath Damodaran).",
                        "video_id": "8vYQpWXQ5hE",
                        "video_duration": 3600,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Nắm 4 động lực duy nhất quyết định giá trị nội tại của mọi doanh nghiệp: (1) Dòng tiền từ tài sản hiện có, (2) Tốc độ tăng trưởng kỳ vọng, (3) Chất lượng tái đầu tư (ROIC vs chi phí vốn), và (4) Mức độ rủi ro phản ánh qua **tỷ lệ chiết khấu (WACC)**.

*Nguồn bài giảng video: Aswath Damodaran (NYU Stern) — Session 2: Intrinsic Value Foundation (YouTube Embed).*""",
                        "mindmap": "# Bài 4: Mô hình DCF\n## 4 Động lực giá trị\n- Existing Cash Flows\n- Expected Growth\n- Reinvestment Efficiency\n- Discount Rate (WACC)",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra: Báo cáo Tài chính & Định giá Doanh nghiệp",
            "description": "Đánh giá khả năng đọc báo cáo tài chính và nguyên lý định giá nội tại.",
            "questions": [
                (
                    "Báo cáo tài chính nào phản ánh tình hình Tài sản, Nợ phải trả và Vốn chủ sở hữu tại một thời điểm cụ thể?",
                    [
                        "Báo cáo kết quả kinh doanh (Income Statement)",
                        "Bảng cân đối kế toán (Balance Sheet)",
                        "Báo cáo lưu chuyển tiền tệ (Cash Flow Statement)",
                        "Bảng chấm công nhân viên",
                    ],
                    1,
                    "Balance Sheet là ảnh chụp nhanh (snapshot) vị thế tài sản và nguồn vốn tại ngày kết thúc kỳ báo cáo.",
                ),
                (
                    "Vì sao một công ty có thể báo cáo Lợi nhuận ròng dương nhưng vẫn thiếu tiền mặt nghiêm trọng?",
                    [
                        "Do kế toán dồn tích ghi nhận doanh thu khi bán chịu (khoản phải thu) dù khách hàng chưa trả tiền thực tế",
                        "Do công ty không có tên thương hiệu",
                        "Do lợi nhuận luôn lớn hơn doanh thu",
                        "Điều này không bao giờ xảy ra",
                    ],
                    0,
                    "Kế toán dồn tích ghi nhận doanh thu lúc chuyển giao hàng hóa/dịch vụ; nếu thu hồi công nợ chậm hoặc tồn kho phình to, tiền mặt thực sẽ cạn.",
                ),
                (
                    "Dòng tiền tự do (Free Cash Flow cơ bản) thường được ước tính bằng công thức nào?",
                    [
                        "Tổng tài sản cộng tổng nợ",
                        "Dòng tiền từ hoạt động kinh doanh (CFO) trừ Chi tiêu vốn đầu tư tài sản cố định (CapEx)",
                        "Doanh thu chia cho số nhân viên",
                        "Vốn điều lệ nhân với lãi suất ngân hàng",
                    ],
                    1,
                    "FCF = CFO − CapEx cho biết lượng tiền mặt thực sự còn lại để trả nợ, tái đầu tư hoặc chia cổ tức.",
                ),
                (
                    "Theo GS. Aswath Damodaran, khi mức độ rủi ro của dòng tiền doanh nghiệp tăng lên, điều gì xảy ra với giá trị nội tại DCF?",
                    [
                        "Tỷ lệ chiết khấu tăng lên, làm giá trị hiện tại của các dòng tiền tương lai giảm xuống",
                        "Giá trị nội tại luôn tăng gấp đôi",
                        "Không có bất kỳ ảnh hưởng nào",
                        "Tỷ lệ chiết khấu giảm về 0%",
                    ],
                    0,
                    "Rủi ro cao hơn đòi hỏi suất sinh lời yêu cầu (WACC) cao hơn ở mẫu số công thức DCF, làm giảm giá trị hiện tại.",
                ),
            ],
        },
        "assignment": {
            "title": "Dự án thực hành: Phân tích Báo cáo Tài chính 1 Doanh nghiệp Niêm yết",
            "description": "Tải báo cáo tài chính gần nhất của 1 công ty niêm yết (VD: FPT, VNM hoặc công ty công nghệ quốc tế) và lập báo cáo phân tích 1 trang.",
            "instructions": (
                "1. Trích xuất số liệu 3 năm gần nhất: Doanh thu, Lợi nhuận gộp, Lợi nhuận ròng, CFO, CapEx, Tổng nợ vay và Vốn chủ sở hữu.\n"
                "2. Tính các chỉ số: Biên lợi nhuận gộp, Biên ròng, ROE, Nợ/VCSH và Free Cash Flow.\n"
                "3. Viết nhận định 300 chữ nêu 2 điểm mạnh tài chính và 2 rủi ro cần theo dõi kèm giả định tăng trưởng 5 năm tới."
            ),
        },
    },
    # ─── 29. IELTS ACADEMIC 4 SKILLS (BAND 7.0-8.5+) ──────────────────────
    {
        "title": "Luyện thi IELTS Học thuật Toàn diện 4 Kỹ năng (Mục tiêu Band 7.0–8.5+)",
        "category_name": "Ngôn ngữ",
        "price_vnd": 299000,
        "level": "INTERMEDIATE",
        "language": "vi",
        "thumbnail_video": "wzdG66VK75c",
        "description": (
            "Lộ trình ôn luyện IELTS Academic bài bản cho cả 4 kỹ năng Listening, Reading, Writing và Speaking "
            "dựa trên hệ thống bài giảng chuẩn giám khảo từ IELTS Advantage. Học viên tránh bẫy mẹo vặt kém hiệu quả, "
            "hiểu chính xác 4 tiêu chí chấm điểm (Band Descriptors) và nắm chiến lược làm bài đạt Band 7.0–8.5+."
        ),
        "requirements": "Trình độ tiếng Anh nền tảng từ A2–B1 (tương đương IELTS 4.5–5.0 trở lên).",
        "learning_outcomes": [
            "Áp dụng chiến lược nghe chủ động, dự đoán từ loại và bẫy đổi ý (Distractors) trong IELTS Listening",
            "Xử lý chính xác mọi dạng bài IELTS Reading (True/False/Not Given, Matching Headings) bằng kỹ năng đọc hiểu sâu",
            "Lập dàn ý chặt chẽ cho IELTS Writing Task 2 và trả lời IELTS Speaking tự nhiên, mạch lạc theo 4 tiêu chí chấm điểm",
        ],
        "tags": ["IELTS", "Academic English", "Listening", "Reading", "Writing", "Speaking"],
        "sections": [
            {
                "title": "Chương 1: Chiến lược IELTS Listening & IELTS Reading Đạt điểm Cao",
                "description": "Phương pháp luyện nghe chủ động và xử lý bài đọc học thuật nhanh, chính xác.",
                "lessons": [
                    {
                        "title": "Bài 1: IELTS Listening Toàn diện — Dự đoán, Paraphrasing & Tránh bẫy Distractors",
                        "description": "Khóa học IELTS Listening đầy đủ chiến lược thực chiến (IELTS Advantage).",
                        "video_id": "q7xCHfDRdug",
                        "video_duration": 3600,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Tận dụng 30 giây đọc trước câu hỏi để xác định **từ khóa, giới hạn số từ** (`NO MORE THAN TWO WORDS`) và loại thông tin cần nghe (số, ngày, danh từ số nhiều).
- Cảnh giác với **Distractors** (người nói đưa thông tin rồi tự đính chính ngay sau đó bằng *actually, oh wait, sorry*).

*Nguồn bài giảng video: IELTS Advantage — The ONLY IELTS Listening Course You Need (YouTube Embed).*""",
                        "mindmap": "# Bài 1: IELTS Listening\n## Trước khi nghe\n- Kiểm tra Word Limit\n- Dự đoán từ loại\n## Trong khi nghe\n- Nghe ý nghĩa & Synonyms\n- Bắt bẫy Distractors",
                    },
                    {
                        "title": "Bài 2: IELTS Reading trong 30 Phút — Chiến lược Skimming, Scanning & True/False/Not Given",
                        "description": "Giải mã cấu trúc và chiến lược bài thi IELTS Reading (IELTS Advantage).",
                        "video_id": "hT4uSyRrUE4",
                        "video_duration": 1800,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Phân biệt rõ **FALSE** (đoạn văn khẳng định điều trái ngược hoàn toàn) với **NOT GIVEN** (đoạn văn không đủ thông tin để kết luận, tuyệt đối không suy diễn bằng kiến thức ngoài).
- Luyện nhận diện **Paraphrasing** (từ đồng nghĩa, chuyển đổi cấu trúc câu) thay vì chỉ tìm từ khóa giống hệt mặt chữ.

*Nguồn bài giảng video: IELTS Advantage — Understand IELTS Reading in 30 Minutes (YouTube Embed).*""",
                        "mindmap": "# Bài 2: IELTS Reading\n## Dạng bài khó\n- True / False / Not Given\n- Matching Headings\n## Kỹ năng lõi\n- Paraphrasing\n- Đọc hiểu câu chứa đáp án",
                    },
                ],
            },
            {
                "title": "Chương 2: Chinh phục IELTS Writing Task 2 & IELTS Speaking Tự nhiên",
                "description": "Đáp ứng chính xác 4 tiêu chí chấm điểm của giám khảo cho 2 kỹ năng sản xuất ngôn ngữ.",
                "lessons": [
                    {
                        "title": "Bài 3: IELTS Writing Task 2 Toàn tập — Phân tích Đề, Lập dàn ý & Viết Đoạn Chuẩn Band 8",
                        "description": "Khóa học chuyên sâu IELTS Writing Task 2 (IELTS Advantage).",
                        "video_id": "wzdG66VK75c",
                        "video_duration": 3600,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Nắm chắc 4 tiêu chí chiếm 25% điểm mỗi tiêu chí: **Task Response**, **Coherence & Cohesion**, **Lexical Resource**, **Grammatical Range & Accuracy**.
- Dành 5–10 phút đầu lập dàn ý 4 đoạn rõ ràng (*Introduction → Body 1 → Body 2 → Conclusion*), mỗi đoạn thân bài chỉ phát triển **1–2 ý chính sâu kèm giải thích + ví dụ cụ thể**.

*Nguồn bài giảng video: IELTS Advantage — IELTS Writing Task 2 Complete Course (YouTube Embed).*""",
                        "mindmap": "# Bài 3: IELTS Writing Task 2\n## 4 Tiêu chí chấm\n- Task Response (25%)\n- Coherence & Cohesion (25%)\n- Lexical & Grammar (50%)\n## Cấu trúc đoạn Body\n- Topic Sentence → Explain → Example",
                    },
                    {
                        "title": "Bài 4: Chiến lược IELTS Speaking Band 8–9 — Lưu loát, Mở rộng Ý & Phát âm Tự nhiên",
                        "description": "Phương pháp trả lời IELTS Speaking Part 1, 2, 3 chuẩn giám khảo (IELTS Advantage).",
                        "video_id": "7lqSx_ucv4A",
                        "video_duration": 1200,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Hiểu đúng bản chất **Fluency & Coherence**: không phải nói nhanh như gió mà là nói mạch lạc, không ngập ngừng tìm từ quá lâu và trả lời thẳng câu hỏi trước khi mở rộng.
- Không học thuộc lòng bài mẫu (memorized scripts khiến giám khảo trừ nặng điểm); luyện kể trải nghiệm thật cho Part 2 và cấu trúc *Direct Answer → Reason → Example* cho Part 3.

*Nguồn bài giảng video: IELTS Advantage — IELTS Speaking Strategy (YouTube Embed).*""",
                        "mindmap": "# Bài 4: IELTS Speaking\n## 3 Phần thi\n- Part 1: Trả lời trực tiếp + mở rộng\n- Part 2: Kể chuyện 2 phút\n- Part 3: Thảo luận phân tích\n## Trọng tâm\n- Tự nhiên > Từ vựng đao to búa lớn",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra: Chiến lược IELTS Học thuật 4 Kỹ năng",
            "description": "Kiểm tra hiểu biết về tiêu chí chấm điểm và chiến thuật làm bài IELTS.",
            "questions": [
                (
                    "Trong IELTS Reading, đáp án là 'NOT GIVEN' khi nào?",
                    [
                        "Khi bài đọc đưa ra thông tin hoàn toàn trái ngược với câu phát biểu",
                        "Khi bài đọc không cung cấp đủ thông tin để xác nhận câu phát biểu là đúng hay sai",
                        "Khi câu hỏi chứa từ mới khó hiểu",
                        "Khi đáp án nằm ở đoạn cuối cùng",
                    ],
                    1,
                    "FALSE khi bài đọc bác bỏ trực tiếp mệnh đề, còn NOT GIVEN khi bài đọc không đề cập hoặc không đủ dữ kiện kết luận.",
                ),
                (
                    "Trong IELTS Writing Task 2, bốn tiêu chí chấm điểm chính gồm những gì?",
                    [
                        "Chữ viết đẹp, độ dài > 600 từ, trích dẫn nổi tiếng, viết nhanh",
                        "Task Response, Coherence & Cohesion, Lexical Resource, Grammatical Range & Accuracy",
                        "Listening, Reading, Grammar, Spelling",
                        "Chỉ chấm riêng số lượng từ vựng hiếm",
                    ],
                    1,
                    "Mỗi tiêu chí chiếm đúng 25% tổng điểm Writing Task 2, nên cần cân bằng thay vì chỉ nhồi từ vựng khó.",
                ),
                (
                    "Trong IELTS Listening, nếu đề yêu cầu 'NO MORE THAN TWO WORDS AND/OR A NUMBER', đáp án nào sau đây hợp lệ?",
                    [
                        "three large green books",
                        "25 students",
                        "the university library building",
                        "over twenty five new courses",
                    ],
                    1,
                    "'25 students' gồm 1 số và 1 từ, hoàn toàn tuân thủ giới hạn tối đa 2 từ và/hoặc 1 con số.",
                ),
                (
                    "Điều nào nên TRÁNH nhất khi thi IELTS Speaking?",
                    [
                        "Học thuộc lòng kịch bản có sẵn và nhồi nhét thành ngữ không phù hợp ngữ cảnh",
                        "Trả lời thẳng câu hỏi rồi giải thích lý do kèm ví dụ cá nhân",
                        "Tự sửa lỗi nhỏ một cách tự nhiên rồi tiếp tục nói",
                        "Sử dụng ngữ điệu nhấn trọng âm tự nhiên",
                    ],
                    0,
                    "Giám khảo IELTS được đào tạo phát hiện ngay bài học thuộc lòng và sẽ hạ nặng điểm Fluency & Lexical Resource.",
                ),
            ],
        },
        "assignment": {
            "title": "Bài tập thực hành: Viết Bài luận IELTS Writing Task 2 & Kịch bản Speaking Part 2",
            "description": "Viết hoàn chỉnh 1 bài IELTS Writing Task 2 (260–300 từ) và lập dàn ý 1 phút cho đề Speaking Part 2.",
            "instructions": (
                "1. Chọn đề Writing Task 2: 'Online learning platforms are replacing traditional university classrooms. Do the advantages outweigh the disadvantages?' — lập dàn ý rõ ràng rồi viết bài 260–300 từ.\n"
                "2. Tự kiểm tra theo 4 tiêu chí (Task Response, Cohesion, Vocabulary, Grammar) và liệt kê 5 cụm từ học thuật tự nhiên đã dùng.\n"
                "3. Lập dàn ý gạch đầu dòng (chuẩn bị 1 phút) cho đề Speaking Part 2: 'Describe a skill you learned online that helped your studies or career.'"
            ),
        },
    },
    # ─── 30. COMMUNICATION, NEGOTIATION & CRITICAL THINKING ───────────────
    {
        "title": "Kỹ năng Giao tiếp, Đàm phán (FBI), Tư duy Phản biện & Thuyết trình Ấn tượng",
        "category_name": "Kỹ năng mềm",
        "price_vnd": 0,
        "level": "BEGINNER",
        "language": "vi",
        "thumbnail_video": "MjhDkNmtjy0",
        "description": (
            "Bộ kỹ năng mềm nền tảng giúp sinh viên và người đi làm nổi bật trong làm việc nhóm, phỏng vấn tuyển dụng, "
            "thương lượng lương/dự án và thuyết trình trước đám đông. Tuyển chọn các bài giảng kinh điển từ TED, TED-Ed "
            "và cựu chuyên gia đàm phán con tin FBI Chris Voss kèm hướng dẫn thực hành tiếng Việt dễ áp dụng ngay."
        ),
        "requirements": "Miễn phí cho mọi học viên. Không yêu cầu kiến thức nền tảng trước.",
        "learning_outcomes": [
            "Áp dụng 10 nguyên tắc giao tiếp lắng nghe sâu giúp xây dựng thiện cảm và tránh hiểu lầm trong công việc",
            "Vận dụng kỹ thuật đàm phán thực chiến (Tactical Empathy, Mirroring, Labeling, Calibrated Questions) để thương lượng hiệu quả",
            "Rèn luyện quy trình tư duy phản biện 5 bước và thiết kế slide thuyết trình cuốn hút, không gây nhàm chán",
        ],
        "tags": ["Kỹ năng mềm", "Giao tiếp", "Đàm phán", "Tư duy phản biện", "Thuyết trình"],
        "sections": [
            {
                "title": "Chương 1: Nghệ thuật Giao tiếp Lắng nghe & Đàm phán Thực chiến",
                "description": "Nâng cấp chất lượng mọi cuộc trò chuyện và thương lượng trong công việc.",
                "lessons": [
                    {
                        "title": "Bài 1: 10 Nguyên tắc để Có Cuộc Trò chuyện Tốt hơn & Lắng nghe Thực sự",
                        "description": "Bài nói TED triệu lượt xem về nghệ thuật hội thoại (Celeste Headlee).",
                        "video_id": "R1vskiVDwl4",
                        "video_duration": 720,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Bỏ thói quen "nghe để chuẩn bị đáp trả"; tập trung đặt **câu hỏi mở** (*Ai, Cái gì, Như thế nào, Tại sao*) để đối phương chia sẻ góc nhìn thật.
- Tôn trọng nguyên tắc: không đa nhiệm (cất điện thoại), không biến câu chuyện của người khác thành chuyện của mình, và sẵn sàng nói *"Tôi không biết"* khi cần.

*Nguồn bài giảng video: TED — 10 Ways to Have a Better Conversation | Celeste Headlee (YouTube Embed).*""",
                        "mindmap": "# Bài 1: Giao tiếp Hiệu quả\n## Lắng nghe sâu\n- Không đa nhiệm\n- Đặt câu hỏi mở\n## Thái độ\n- Không áp đặt định kiến\n- Thành thật & Ngắn gọn",
                    },
                    {
                        "title": "Bài 2: Đàm phán Kiểu FBI (Never Split The Difference) — Đồng cảm Chiến thuật",
                        "description": "Bài nói TEDx của cựu trưởng nhóm đàm phán con tin FBI (Chris Voss).",
                        "video_id": "MjhDkNmtjy0",
                        "video_duration": 1080,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Hiểu **Tactical Empathy** (đồng cảm chiến thuật): gọi tên cảm xúc đối phương bằng **Labeling** (*"Có vẻ như anh đang lo lắng về tiến độ..."*) và phản chiếu 1–3 từ cuối (**Mirroring**).
- Dùng **Calibrated Questions** (*"Làm thế nào để chúng ta giải quyết bài toán ngân sách này?"*) thay vì tranh cãi thắng–thua, giúp chuyển đối phương thành người đồng giải quyết vấn đề.

*Nguồn bài giảng video: TEDx Talks — Never Split The Difference | Chris Voss (YouTube Embed).*""",
                        "mindmap": "# Bài 2: Đàm phán FBI\n## Kỹ thuật cốt lõi\n- Mirroring (Phản chiếu)\n- Labeling (Gọi tên cảm xúc)\n## Câu hỏi hiệu chỉnh\n- How / What Questions\n- Tìm câu 'That's right'",
                    },
                ],
            },
            {
                "title": "Chương 2: Tư duy Phản biện & Thiết kế Slide Thuyết trình Đỉnh cao",
                "description": "Ra quyết định sắc bén và truyền đạt ý tưởng rõ ràng trước hội đồng hoặc khách hàng.",
                "lessons": [
                    {
                        "title": "Bài 3: 5 Bước Rèn luyện Tư duy Phản biện & Tránh Thiên kiến Nhận thức",
                        "description": "Bài giảng hoạt họa cô đọng từ TED-Ed (Samantha Agoos).",
                        "video_id": "dItUGF8GdTw",
                        "video_duration": 300,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Thực hành quy trình **5 bước Tư duy Phản biện**: (1) Đặt câu hỏi rõ ràng, (2) Thu thập dữ liệu từ nguồn đáng tin, (3) Áp dụng bằng chứng & kiểm chứng giả định, (4) Cân nhắc hệ quả dài hạn, (5) Khám phá góc nhìn trái chiều để giảm thiên kiến xác nhận (*Confirmation Bias*).

*Nguồn bài giảng video: TED-Ed — 5 Tips to Improve Your Critical Thinking (YouTube Embed).*""",
                        "mindmap": "# Bài 3: Tư duy Phản biện\n## 5 Bước chuẩn\n- 1. Đặt đúng câu hỏi\n- 2. Thu thập bằng chứng\n- 3. Kiểm tra giả định\n- 4. Xét hệ quả & Góc nhìn đối lập",
                    },
                    {
                        "title": "Bài 4: Tránh 'Cái chết vì PowerPoint' — Thiết kế Slide Khoa học Não bộ",
                        "description": "Bài nói TEDx kinh điển về thiết kế thuyết trình (David JP Phillips).",
                        "video_id": "Iwpi1Lm6dFo",
                        "video_duration": 1260,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Nắm 5 nguyên tắc thiết kế slide giúp khán giả **nhớ nội dung thay vì đọc chữ**:
  1. **Mỗi slide chỉ mang 1 thông điệp chính**.
  2. Tối đa **6 đối tượng/slide** (vượt quá 6 đối tượng não phải mất thêm 500% năng lượng để đếm và quét).
  3. Tiêu đề nhỏ hơn hoặc vừa phải; phần nhấn mạnh quan trọng nhất phải có kích thước và độ tương phản lớn nhất.
  4. Không đặt cả đoạn văn dài để khán giả vừa đọc vừa nghe cùng lúc.

*Nguồn bài giảng video: TEDx Talks — How to Avoid Death by PowerPoint (YouTube Embed).*""",
                        "mindmap": "# Bài 4: Thuyết trình Ấn tượng\n## Quy tắc Slide\n- 1 Thông điệp / Slide\n- Tối đa 6 đối tượng\n## Thị giác\n- Tương phản dẫn hướng mắt\n- Không đọc nguyên văn đoạn dài",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra: Giao tiếp, Đàm phán, Tư duy Phản biện & Thuyết trình",
            "description": "Kiểm tra các kỹ thuật giao tiếp, đàm phán Chris Voss, tư duy phản biện và thiết kế slide.",
            "questions": [
                (
                    "Trong kỹ thuật đàm phán của Chris Voss, câu hỏi hiệu chỉnh (Calibrated Question) thường bắt đầu bằng từ nào?",
                    [
                        "Tại sao bạn lại sai?",
                        "'Làm thế nào (How)...' hoặc 'Điều gì (What)...' để mời đối phương cùng tìm giải pháp",
                        "Bạn có đồng ý ngay không?",
                        "Ai là người có lỗi?",
                    ],
                    1,
                    "Câu hỏi 'How/What' tránh tạo cảm giác phòng thủ như 'Why', đồng thời dẫn dắt đối phương tự đề xuất phương án có lợi cho cả hai.",
                ),
                (
                    "Thiên kiến xác nhận (Confirmation Bias) trong tư duy phản biện là gì?",
                    [
                        "Xu hướng chỉ tìm kiếm và tin vào những thông tin ủng hộ sẵn niềm tin ban đầu của mình, bỏ qua bằng chứng trái chiều",
                        "Khả năng xác nhận email nhanh",
                        "Thói quen kiểm tra chéo 3 nguồn dữ liệu độc lập",
                        "Kỹ năng ghi nhớ số liệu tài chính",
                    ],
                    0,
                    "Nhận diện Confirmation Bias giúp ta chủ động tìm bằng chứng phản biện trước khi đưa ra quyết định quan trọng.",
                ),
                (
                    "Theo David JP Phillips (How to avoid death by PowerPoint), mỗi slide nên giới hạn tối đa bao nhiêu đối tượng để não khán giả tiếp nhận tức thì?",
                    [
                        "Tối đa 6 đối tượng",
                        "Ít nhất 25 đối tượng",
                        "50 dòng văn bản kín màn hình",
                        "Không có giới hạn nào",
                    ],
                    0,
                    "Với 6 đối tượng trở xuống, não nhận diện tức thì (subitizing); vượt quá 6 đối tượng khán giả phải tốn sức đếm và mất tập trung vào lời giảng.",
                ),
                (
                    "Kỹ thuật 'Labeling' trong đàm phán có dạng câu điển hình nào?",
                    [
                        "Tôi ra lệnh cho bạn phải giảm giá 50%",
                        "Có vẻ như anh đang rất quan tâm đến rủi ro bảo trì sau khi bàn giao...",
                        "Đừng nói nữa, nghe tôi giải thích",
                        "Chuyện này không liên quan đến tôi",
                    ],
                    1,
                    "Labeling bắt đầu bằng 'Có vẻ như / Nghe có vẻ...' để gọi tên cảm xúc đối phương một cách khách quan, giúp hạ căng thẳng nhanh chóng.",
                ),
            ],
        },
        "assignment": {
            "title": "Bài tập thực hành: Kịch bản Đàm phán & Bộ 5 Slide Thuyết trình Chuẩn",
            "description": "Xây dựng kịch bản đàm phán mức lương/đồ án và thiết kế 5 slide bảo vệ ý tưởng áp dụng nguyên tắc tối đa 6 đối tượng.",
            "instructions": (
                "1. Chọn 1 tình huống thực tế (thương lượng lương thực tập hoặc thống nhất phạm vi đồ án nhóm), viết kịch bản gồm 2 câu Labeling, 1 kỹ thuật Mirroring và 2 câu Calibrated Questions.\n"
                "2. Dùng quy trình Tư duy Phản biện 5 bước phân tích 1 quyết định quan trọng sắp tới của bạn (nêu rõ ít nhất 2 góc nhìn trái chiều).\n"
                "3. Thiết kế cấu trúc 5 slide trình bày dự án đảm bảo mỗi slide chỉ có 1 thông điệp chính và không quá 6 đối tượng."
            ),
        },
    },
]
