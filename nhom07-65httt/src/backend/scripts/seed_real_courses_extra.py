"""Additional 10 complete real courses (#11-#20) covering UI/UX Design, Java & Spring Boot,
DSA, System Design & Kubernetes, Cybersecurity, Digital Marketing & SEO, Product/Startup,
Personal Finance, Academic/Business English, and Learning/Productivity Skills.

Every YouTube video ID has been verified live & embeddable via YouTube's official oEmbed API.
"""

from __future__ import annotations

from typing import Any

EXTRA_REAL_COURSES: list[dict[str, Any]] = [
    # ─── 11. UI/UX & FIGMA DESIGN SYSTEM ──────────────────────────────────
    {
        "title": "Thiết kế UI/UX & Figma Design System Chuyên nghiệp",
        "category_name": "Thiết kế",
        "price_vnd": 249000,
        "level": "BEGINNER",
        "language": "vi",
        "thumbnail_video": "c9Wg6Cb_YlU",
        "description": (
            "Khóa học thiết kế giao diện và trải nghiệm người dùng (UI/UX) thực chiến trên Figma. "
            "Học viên đi từ nghiên cứu người dùng, phác thảo Wireframe, xây dựng Design Tokens (màu sắc, chữ, khoảng cách), "
            "Component Auto-Layout, Prototype tương tác đến bàn giao thiết kế chuẩn cho lập trình viên Frontend."
        ),
        "requirements": "Không yêu cầu nền tảng thiết kế trước. Chỉ cần tài khoản Figma miễn phí trên trình duyệt.",
        "learning_outcomes": [
            "Thực hiện quy trình thiết kế UX chuẩn: User Flow, Wireframe và Prototype kiểm thử người dùng",
            "Xây dựng Design System đồng nhất trên Figma với Auto-Layout, Variants và Color/Typography Tokens",
            "Đảm bảo độ tương phản WCAG AA/AAA và bàn giao spec thiết kế mượt mà cho team lập trình",
        ],
        "tags": ["UI/UX", "Figma", "Design System", "Wireframing", "Prototyping"],
        "sections": [
            {
                "title": "Chương 1: Nền tảng Figma & Quy trình Thiết kế UX",
                "description": "Làm chủ công cụ Figma và tư duy lấy người dùng làm trung tâm.",
                "lessons": [
                    {
                        "title": "Bài 1: Làm chủ Figma trong 24 phút — Frame, Auto-Layout & Component",
                        "description": "Khởi đầu nhanh với Figma UI Design (AJ&Smart).",
                        "video_id": "FTFaQWZBqQ8",
                        "video_duration": 1440,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Phân biệt Frame, Group, Constraints và sức mạnh của **Auto-Layout** khi thiết kế giao diện co giãn.
- Tạo Component tái sử dụng (Button, Input, Course Card) để sửa một nơi cập nhật toàn bộ dự án.

## Nguyên tắc cốt lõi
- Luôn dùng hệ lưới **8pt Grid** (`8px, 16px, 24px, 32px`) để khoảng cách giữa các khối hài hòa.
- Đặt tên layer và component rõ ràng theo ngữ nghĩa (VD: `Button/Primary/Hover`) giúp lập trình viên ánh xạ thẳng sang Tailwind CSS.

*Nguồn bài giảng video: AJ&Smart — Figma UI Design Tutorial (YouTube Embed).*""",
                        "mindmap": "# Bài 1: Nền tảng Figma\n## Công cụ cốt lõi\n- Frame vs Group\n- Auto-Layout & Constraints\n## Hệ thống hóa\n- 8pt Grid System\n- Components & Variants",
                    },
                    {
                        "title": "Bài 2: Tư duy UX — Nghiên cứu Người dùng, Wireframe & Mockup",
                        "description": "Khóa học UI/UX toàn diện trên Figma (freeCodeCamp).",
                        "video_id": "c9Wg6Cb_YlU",
                        "video_duration": 3600,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Phân biệt rõ **UX** (luồng thao tác, giải quyết đúng nỗi đau người dùng) và **UI** (thẩm mỹ thị giác, phân cấp thông tin).
- Phác thảo Low-fidelity Wireframe trước khi tô màu để tiết kiệm thời gian sửa đổi cấu trúc.

## Thực hành nhanh
- Vẽ luồng 4 màn hình cho sinh viên: *Hồ sơ năng lực → Gợi ý khóa học → Chi tiết khóa → Học & Làm Quiz*.

*Nguồn bài giảng video: freeCodeCamp.org — UI / UX Design Tutorial (YouTube Embed).*""",
                        "mindmap": "# Bài 2: Quy trình UX\n## Khám phá\n- User Persona & Pain Points\n- User Flow\n## Phác thảo\n- Low-fi Wireframe\n- High-fi Mockup",
                    },
                ],
            },
            {
                "title": "Chương 2: Design System, Accessibility & Hoàn thiện Website trên Figma",
                "description": "Thiết kế hệ thống giao diện hoàn chỉnh, đạt chuẩn tiếp cận và sẵn sàng code.",
                "lessons": [
                    {
                        "title": "Bài 3: Xây dựng Design Tokens, Phân cấp Chữ & Tương phản WCAG",
                        "description": "Khóa học Figma UI Design cho người mới (freeCodeCamp).",
                        "video_id": "jwCmIBJ8Jtc",
                        "video_duration": 3500,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Áp dụng quy tắc phối màu **60–30–10** (60% nền trung tính, 30% màu thương hiệu/cấu trúc, 10% màu nhấn hành động CTA).
- Kiểm tra tỷ lệ tương phản chữ/nền tối thiểu **4.5:1** theo tiêu chuẩn WCAG AA cho cả Light Mode và Dark Mode.

*Nguồn bài giảng video: freeCodeCamp.org — Figma Tutorial for UI Design (YouTube Embed).*""",
                        "mindmap": "# Bài 3: Design System\n## Tokens\n- Màu sắc (60-30-10)\n- Typography Scale\n- Border & Elevation\n## Accessibility\n- Tương phản WCAG >= 4.5:1\n- Focus state rõ ràng",
                    },
                    {
                        "title": "Bài 4: Thiết kế Website Hoàn chỉnh từ Đầu đến Cuối & Bàn giao Dev",
                        "description": "Hướng dẫn thiết kế trọn bộ website trên Figma (Flux Academy) + Quiz cuối khóa.",
                        "video_id": "HZuk6Wkx_Eg",
                        "video_duration": 2100,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Hoàn thiện giao diện Landing Page & Dashboard có đủ 4 trạng thái: Default, Loading Skeleton, Empty State và Error State.
- Kiểm tra kích thước vùng chạm trên mobile tối thiểu `44×44px` và xuất spec cho đội Frontend.

*Nguồn bài giảng video: Flux Academy — Complete Website Design in Figma (YouTube Embed).*""",
                        "mindmap": "# Bài 4: Hoàn thiện & Handoff\n## Đủ 4 trạng thái UI\n- Default & Hover\n- Loading Skeleton\n- Empty & Error State\n## Handoff\n- Dev Mode Specs\n- Responsive Breakpoints",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra cuối khóa: UI/UX & Figma Design System",
            "description": "Đánh giá kiến thức quy trình UX, Auto-Layout, Design Tokens và Accessibility (đạt >= 70%).",
            "questions": [
                ("Lợi ích chính của việc vẽ Low-fidelity Wireframe trước khi thiết kế giao diện chi tiết là gì?", ["Chọn sẵn font đẹp", "Kiểm chứng nhanh luồng thao tác và bố cục thông tin với chi phí chỉnh sửa thấp", "Tự động sinh code React", "Tăng độ phân giải ảnh"], 1, "Wireframe giúp chốt cấu trúc và luồng UX sớm trước khi tốn công chăm chút màu sắc/đồ họa."),
                ("Tính năng Auto-Layout trong Figma tương đồng gần nhất với công nghệ CSS nào?", ["CSS float", "CSS Flexbox", "CSS z-index", "CSS filter"], 1, "Auto-Layout hoạt động theo mô hình hàng/cột, khoảng cách gap và padding tương tự Flexbox."),
                ("Tỷ lệ tương phản màu tối thiểu cho văn bản thường theo chuẩn WCAG AA là bao nhiêu?", ["1.5:1", "2.0:1", "4.5:1", "10:1"], 2, "Chuẩn WCAG 2.1 AA yêu cầu độ tương phản ít nhất 4.5:1 cho văn bản kích thước thông thường."),
                ("Trong thiết kế ứng dụng thực tế, ngoài trạng thái có dữ liệu, nhà thiết kế cần chuẩn bị thêm những trạng thái nào?", ["Chỉ cần màn hình có dữ liệu đẹp", "Loading (Skeleton), Empty State (rỗng) và Error State (lỗi)", "Chỉ cần Dark Mode", "Chỉ cần màn hình 4K"], 1, "Chuẩn bị đủ Loading, Empty và Error State tránh màn hình trắng và tăng độ tin cậy sản phẩm."),
                ("Quy tắc phối màu 60–30–10 phân bổ 10% dành cho thành phần nào?", ["Màu nền chính của trang", "Màu nhấn nổi bật cho nút kêu gọi hành động (CTA) và điểm chú ý quan trọng", "Màu chữ đoạn văn dài", "Màu viền bảng"], 1, "10% accent color giúp nút hành động chính nổi bật rõ rệt mà không gây rối mắt."),
            ],
        },
        "assignment": {
            "title": "Dự án thực hành: Thiết kế Design System & 3 Màn hình Web trên Figma",
            "description": "Tạo file Figma gồm trang Style Guide (Colors, Typography, Button/Card Components) và 3 màn hình responsive.",
            "instructions": (
                "1. Định nghĩa Color Tokens, Typography Scale và tạo ít nhất 4 Component dùng Auto-Layout.\n"
                "2. Thiết kế 3 màn hình: Danh mục khóa học, Chi tiết khóa học và Bảng tiến độ học tập.\n"
                "3. Nộp link Figma chế độ View kèm mô tả ngắn các quyết định UX."
            ),
        },
    },

    # ─── 12. JAVA OOP & SPRING BOOT ───────────────────────────────────────
    {
        "title": "Lập trình Java OOP & Xây dựng Backend với Spring Boot",
        "category_name": "Lập trình",
        "price_vnd": 349000,
        "level": "INTERMEDIATE",
        "language": "vi",
        "thumbnail_video": "9SGDpanrc8U",
        "description": (
            "Khóa học lập trình Java bài bản kết hợp Spring Boot Framework — nền tảng backend doanh nghiệp hàng đầu "
            "tại các ngân hàng và công ty công nghệ lớn. Nắm vững Java OOP, Collections, Streams, Dependency Injection, "
            "Spring Data JPA và xây dựng RESTful API bảo mật."
        ),
        "requirements": "Biết tư duy lập trình cơ bản và kiến thức SQL cơ bản.",
        "learning_outcomes": [
            "Làm chủ 4 trụ cột OOP trong Java, Collections Framework và Java 8+ Lambda/Streams",
            "Xây dựng RESTful API chuẩn doanh nghiệp bằng Spring Boot, Spring Web và Spring Data JPA",
            "Áp dụng kiến trúc phân tầng Controller → Service → Repository và quản lý lỗi toàn cục",
        ],
        "tags": ["Java", "Spring Boot", "OOP", "Backend", "REST API"],
        "sections": [
            {
                "title": "Chương 1: Java Nền tảng, OOP & Java 8+ Hiện đại",
                "description": "Vững chắc cú pháp kiểu tĩnh, hướng đối tượng và lập trình hàm trong Java.",
                "lessons": [
                    {
                        "title": "Bài 1: Nền tảng Java — Kiểu dữ liệu, Control Flow & Tư duy OOP",
                        "description": "Khóa học Java căn bản dễ hiểu (Programming with Mosh).",
                        "video_id": "eIrMbAQSU34",
                        "video_duration": 9000,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Hiểu cách JVM biên dịch bytecode và chạy độc lập nền tảng.
- Nắm chắc 4 trụ cột OOP: Đóng gói (Encapsulation), Kế thừa (Inheritance), Đa hình (Polymorphism) và Trừu tượng hóa (Abstraction với `interface`/`abstract class`).

## Kiến thức cốt lõi
```java
public record CourseSummary(String id, String title, int priceVnd) {
    public CourseSummary {
        if (priceVnd < 0) throw new IllegalArgumentException("Giá không được âm");
    }
}
```

*Nguồn bài giảng video: Programming with Mosh — Java Full Course for Beginners (YouTube Embed).*""",
                        "mindmap": "# Bài 1: Java & OOP\n## JVM & Kiểu tĩnh\n- Primitives vs Reference\n- Record & Class\n## 4 trụ cột OOP\n- Encapsulation\n- Inheritance & Polymorphism\n- Interface Abstraction",
                    },
                    {
                        "title": "Bài 2: Java Collections, Generics, Optional & Stream API",
                        "description": "Khóa học Java 8 đầy đủ từ freeCodeCamp.",
                        "video_id": "grEKMHGYyns",
                        "video_duration": 33600,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Sử dụng đúng `List`, `Set`, `Map` theo độ phức tạp thời gian tra cứu.
- Xử lý dữ liệu sạch gọn với `Stream API` (`filter`, `map`, `collect`) và tránh `NullPointerException` bằng `Optional<T>`.

*Nguồn bài giảng video: freeCodeCamp.org — Learn Java 8 Full Tutorial (YouTube Embed).*""",
                        "mindmap": "# Bài 2: Java 8+ Hiện đại\n## Collections\n- ArrayList / HashSet / HashMap\n## Functional Style\n- Lambda Expressions\n- Stream API (filter/map/reduce)\n- Optional chống NullPointer",
                    },
                ],
            },
            {
                "title": "Chương 2: Xây dựng Backend Doanh nghiệp với Spring Boot",
                "description": "Thiết kế REST API, Dependency Injection và tích hợp PostgreSQL bằng Spring Data JPA.",
                "lessons": [
                    {
                        "title": "Bài 3: Spring Boot Core — IoC Container, Beans & REST Controller",
                        "description": "Khóa học Spring Boot cho người mới từ freeCodeCamp.",
                        "video_id": "vtPkZShrvXQ",
                        "video_duration": 6600,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Hiểu cơ chế **Dependency Injection (DI)** và quản lý Bean (`@RestController`, `@Service`, `@Repository`).
- Dùng DTO tách biệt dữ liệu API khỏi Entity cơ sở dữ liệu và validate bằng Jakarta Validation (`@NotBlank`, `@Min`).

*Nguồn bài giảng video: freeCodeCamp.org — Spring Boot Tutorial for Beginners (YouTube Embed).*""",
                        "mindmap": "# Bài 3: Spring Boot Core\n## Dependency Injection\n- IoC Container & Beans\n- Constructor Injection\n## Web Layer\n- @RestController & DTO\n- Validation & HTTP Status",
                    },
                    {
                        "title": "Bài 4: Spring Data JPA, PostgreSQL & Global Exception Handling",
                        "description": "Khóa học Spring Boot Full Course (Amigoscode) + Quiz cuối khóa.",
                        "video_id": "9SGDpanrc8U",
                        "video_duration": 7200,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Ánh xạ `@Entity` sang bảng PostgreSQL, viết truy vấn với `JpaRepository` và quản lý transaction bằng `@Transactional`.
- Xử lý lỗi tập trung qua `@RestControllerAdvice` trả mã lỗi chuẩn JSON cho Frontend.

*Nguồn bài giảng video: Amigoscode — Spring Boot Full Course (YouTube Embed).*""",
                        "mindmap": "# Bài 4: Spring Data JPA\n## Persistence\n- @Entity & JpaRepository\n- @Transactional\n## Reliability\n- @RestControllerAdvice\n- Integration Testing",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra cuối khóa: Java OOP & Spring Boot",
            "description": "Đánh giá kiến thức Java OOP, Stream API, Spring DI và JPA (đạt >= 70%).",
            "questions": [
                ("Trong Java, lớp `Optional<T>` được thiết kế chủ yếu nhằm mục đích gì?", ["Thay thế vòng lặp for", "Biểu diễn tường minh giá trị có thể rỗng để hạn chế lỗi `NullPointerException`", "Tăng tốc độ đọc đĩa", "Tự động tạo bảng SQL"], 1, "`Optional<T>` buộc lập trình viên xử lý trường hợp vắng mặt giá trị một cách an toàn."),
                ("Cách tiêm phụ thuộc (Dependency Injection) được khuyến nghị hàng đầu trong Spring Boot là gì?", ["Field Injection với `@Autowired`", "Constructor Injection", "Dùng biến static toàn cục", "Gọi `new Service()` trực tiếp trong Controller"], 1, "Constructor Injection giúp phụ thuộc bất biến (`final`), rõ ràng và dễ viết Unit Test."),
                ("Vì sao nên dùng lớp DTO riêng thay vì trả trực tiếp `@Entity` JPA trong REST API?", ["Vì JSON không đọc được Entity", "Tránh lộ cột nhạy cảm (như `password_hash`), tránh lỗi lazy-loading vòng lặp và tách hợp đồng API khỏi DB", "Để file code dài hơn", "Spring Boot cấm trả Entity"], 1, "Tách DTO bảo mật dữ liệu và giữ API ổn định khi schema DB thay đổi."),
                ("Annotation `@Transactional` trong Spring Service đảm bảo tính chất nào khi thao tác nhiều bảng DB?", ["Tự động dịch sang tiếng Anh", "Tính nguyên tử (Atomicity): nếu một bước ném ngoại lệ unchecked, toàn bộ thay đổi sẽ tự rollback", "Tự động nén ảnh", "Tắt kiểm tra khóa ngoại"], 1, "`@Transactional` bảo đảm mọi thao tác trong giao dịch hoặc thành công toàn bộ hoặc rollback toàn bộ."),
                ("Cấu trúc dữ liệu nào trong Java Collections có độ phức tạp trung bình O(1) khi tra cứu theo khóa?", ["LinkedList", "HashMap", "ArrayList (tìm theo giá trị)", "TreeSet"], 1, "`HashMap` dùng bảng băm cho phép tra cứu/chèn/xóa theo key với độ phức tạp trung bình O(1)."),
            ],
        },
        "assignment": {
            "title": "Dự án thực hành: Spring Boot REST API Quản lý Khóa học & Học viên",
            "description": "Xây dựng ứng dụng Spring Boot kết nối PostgreSQL gồm 2 Entity, DTO validation và xử lý lỗi toàn cục.",
            "instructions": (
                "1. Khởi tạo dự án Spring Boot (Maven/Gradle) với Spring Web, Spring Data JPA và PostgreSQL Driver.\n"
                "2. Cài đặt CRUD API cho `Course` sử dụng Constructor Injection và DTO.\n"
                "3. Thêm `@RestControllerAdvice` trả phản hồi lỗi chuẩn 400/404."
            ),
        },
    },

    # ─── 13. DATA STRUCTURES & ALGORITHMS (DSA) ───────────────────────────
    {
        "title": "Cấu trúc Dữ liệu & Giải thuật (DSA) cho Phỏng vấn Kỹ sư Phần mềm",
        "category_name": "Lập trình",
        "price_vnd": 349000,
        "level": "INTERMEDIATE",
        "language": "vi",
        "thumbnail_video": "RBSGKlAvoiM",
        "description": (
            "Hệ thống hóa toàn bộ Cấu trúc Dữ liệu & Giải thuật cốt lõi cho đồ án, thi lập trình và phỏng vấn kỹ thuật "
            "tại các công ty công nghệ: Big-O, Mảng/Danh sách liên kết, Stack/Queue, Cây nhị phân, Bảng băm, "
            "Thuật toán Đồ thị (BFS/DFS/Topological Sort DAG) và Quy hoạch động (Dynamic Programming)."
        ),
        "requirements": "Nắm vững ít nhất một ngôn ngữ lập trình (Python, Java, C++ hoặc JavaScript).",
        "learning_outcomes": [
            "Phân tích chính xác độ phức tạp thời gian và không gian bằng ký hiệu Big-O",
            "Lựa chọn và cài đặt thành thạo Array, Linked List, Stack, Queue, Hash Table, Heap và Tree",
            "Giải quyết bài toán Đồ thị (BFS, DFS, Topological Sort phát hiện chu trình DAG) và Quy hoạch động",
        ],
        "tags": ["DSA", "Algorithms", "Data Structures", "Graph", "Dynamic Programming"],
        "sections": [
            {
                "title": "Chương 1: Big-O & Cấu trúc Dữ liệu Tuyến tính, Cây, Bảng băm",
                "description": "Hiểu bản chất bộ nhớ và lựa chọn cấu trúc dữ liệu tối ưu cho từng bài toán.",
                "lessons": [
                    {
                        "title": "Bài 1: Phân tích Độ phức tạp Big-O, Tìm kiếm & Sắp xếp",
                        "description": "Khóa học Algorithms & Data Structures nền tảng (freeCodeCamp).",
                        "video_id": "8hly31xKli0",
                        "video_duration": 19200,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Đọc và so sánh tốc độ tăng trưởng: `O(1) < O(log n) < O(n) < O(n log n) < O(n^2) < O(2^n)`.
- Cài đặt Tìm kiếm nhị phân (Binary Search `O(log n)`) và Merge Sort (`O(n log n)`).

## Kiến thức cốt lõi
```python
def binary_search(nums: list[int], target: int) -> int:
    left, right = 0, len(nums) - 1
    while left <= right:
        mid = (left + right) // 2
        if nums[mid] == target:
            return mid
        if nums[mid] < target:
            left = mid + 1
        else:
            right = mid - 1
    return -1
```

*Nguồn bài giảng video: freeCodeCamp.org — Algorithms and Data Structures Tutorial (YouTube Embed).*""",
                        "mindmap": "# Bài 1: Big-O & Tìm kiếm\n## Độ phức tạp\n- O(1) vs O(log n)\n- O(n) vs O(n log n)\n- O(n^2) cần tối ưu\n## Thuật toán nền\n- Binary Search\n- Merge Sort / Quick Sort",
                    },
                    {
                        "title": "Bài 2: Cấu trúc Dữ liệu Từ Cơ bản đến Nâng cao (Kỹ sư Google)",
                        "description": "Khóa học Data Structures Easy to Advanced từ kỹ sư Google (freeCodeCamp).",
                        "video_id": "RBSGKlAvoiM",
                        "video_duration": 29000,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- So sánh đánh đổi giữa Dynamic Array, Doubly Linked List, Stack, Queue, Priority Queue (Binary Heap), Hash Table và Binary Search Tree.
- Hiểu cách B-Tree hoạt động đằng sau Index của cơ sở dữ liệu PostgreSQL.

*Nguồn bài giảng video: freeCodeCamp.org — Data Structures Easy to Advanced (YouTube Embed).*""",
                        "mindmap": "# Bài 2: Cấu trúc Dữ liệu\n## Tuyến tính\n- Array / Linked List\n- Stack (LIFO) & Queue (FIFO)\n## Phi tuyến & Băm\n- Hash Table O(1)\n- Heap / Priority Queue\n- BST & B-Tree",
                    },
                ],
            },
            {
                "title": "Chương 2: Thuật toán Đồ thị (DAG) & Quy hoạch động",
                "description": "Hai nhóm thuật toán quan trọng nhất trong phỏng vấn và hệ thống gợi ý lộ trình học.",
                "lessons": [
                    {
                        "title": "Bài 3: Thuật toán Đồ thị — BFS, DFS & Sắp xếp Topo (DAG Tiên quyết)",
                        "description": "Khóa học Graph Algorithms cho phỏng vấn kỹ thuật (freeCodeCamp).",
                        "video_id": "tWVWeAqZ0WU",
                        "video_duration": 7800,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Biểu diễn đồ thị bằng Danh sách kề (Adjacency List) và duyệt đồ thị bằng **BFS** (tìm đường ngắn nhất không trọng số) và **DFS**.
- Ứng dụng trực tiếp vào **SmartEdu**: dùng thuật toán **Kahn's Topological Sort** để kiểm tra đồ thị tiên quyết kỹ năng có chu trình hay không (DAG 0 chu trình) và sắp xếp thứ tự học từ nền tảng đến nâng cao!

*Nguồn bài giảng video: freeCodeCamp.org — Graph Algorithms for Technical Interviews (YouTube Embed).*""",
                        "mindmap": "# Bài 3: Thuật toán Đồ thị\n## Duyệt đồ thị\n- BFS (Queue - ngắn nhất)\n- DFS (Stack / Đệ quy)\n## Ứng dụng DAG\n- Topological Sort (Kahn)\n- Phát hiện chu trình tiên quyết",
                    },
                    {
                        "title": "Bài 4: Quy hoạch động (Dynamic Programming) — Memoization & Tabulation",
                        "description": "Khóa học Dynamic Programming thực chiến (freeCodeCamp) + Quiz cuối khóa.",
                        "video_id": "oBt53YbR9Kk",
                        "video_duration": 18600,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Nhận diện bài toán có **cấu trúc con gối nhau** (Overlapping Subproblems) và **tối ưu con** (Optimal Substructure).
- Chuyển từ đệ quy chậm `O(2^n)` sang Top-down Memoization và Bottom-up Tabulation `O(n*m)`.

*Nguồn bài giảng video: freeCodeCamp.org — Dynamic Programming Full Course (YouTube Embed).*""",
                        "mindmap": "# Bài 4: Quy hoạch động\n## Dấu hiệu\n- Bài toán con gối nhau\n- Cấu trúc tối ưu con\n## Hai kỹ thuật\n- Memoization (Top-down)\n- Tabulation (Bottom-up)",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra cuối khóa: Cấu trúc Dữ liệu & Giải thuật",
            "description": "Đánh giá kiến thức Big-O, cấu trúc dữ liệu, đồ thị DAG và Quy hoạch động (đạt >= 70%).",
            "questions": [
                ("Độ phức tạp thời gian trong trường hợp xấu nhất của thuật toán Tìm kiếm nhị phân (Binary Search) trên mảng đã sắp xếp kích thước `n` là gì?", ["O(1)", "O(log n)", "O(n)", "O(n log n)"], 1, "Mỗi bước Binary Search loại bỏ một nửa không gian tìm kiếm nên độ phức tạp là O(log n)."),
                ("Thuật toán nào được dùng để sắp xếp thứ tự học các kỹ năng tiên quyết và phát hiện chu trình trong đồ thị có hướng?", ["Bubble Sort", "Topological Sort (ví dụ thuật toán Kahn / DFS 3 màu)", "Binary Search", "Merge Sort"], 1, "Topological Sort chỉ tồn tại trên đồ thị có hướng phi chu trình (DAG); nếu còn nút chưa duyệt tức có chu trình."),
                ("Để tìm đường đi ngắn nhất (ít cạnh nhất) giữa hai đỉnh trên đồ thị KHÔNG trọng số, ta ưu tiên dùng thuật toán nào?", ["DFS", "BFS (duyệt theo chiều rộng)", "Quick Sort", "Heapify"], 1, "BFS mở rộng từng lớp theo khoảng cách nên lần đầu chạm đỉnh đích chắc chắn là đường ngắn nhất."),
                ("Cấu trúc dữ liệu nào phù hợp nhất để cài đặt hàng đợi công việc theo độ ưu tiên (lấy phần tử nhỏ/lớn nhất nhanh)?", ["Stack", "Priority Queue (Binary Heap)", "Singly Linked List", "Bitset"], 1, "Binary Heap hỗ trợ lấy min/max trong O(1) và chèn/xóa đỉnh trong O(log n)."),
                ("Kỹ thuật lưu lại kết quả các bài toán con đã tính trong Quy hoạch động Top-down gọi là gì?", ["Hashing", "Memoization", "Sharding", "Polling"], 1, "Memoization tránh tính đi tính lại cùng một trạng thái đệ quy, giảm độ phức tạp từ hàm mũ xuống đa thức."),
            ],
        },
        "assignment": {
            "title": "Dự án thực hành: Cài đặt Trình kiểm tra DAG Tiên quyết & Lộ trình Học tập",
            "description": "Cài đặt thuật toán Kahn's Topological Sort kiểm tra chu trình và sinh lộ trình học theo thứ tự tiên quyết.",
            "instructions": (
                "1. Đọc danh sách cạnh tiên quyết `(prereq -> skill)` từ JSON.\n"
                "2. Cài đặt thuật toán Kahn trả về thứ tự học hợp lệ hoặc báo lỗi nếu phát hiện chu trình.\n"
                "3. Viết tối thiểu 3 test case gồm 1 đồ thị hợp lệ và 1 đồ thị có chu trình."
            ),
        },
    },

    # ─── 14. SYSTEM DESIGN & KUBERNETES ───────────────────────────────────
    {
        "title": "Thiết kế Hệ thống (System Design) & Điều phối Kubernetes Production",
        "category_name": "Lập trình",
        "price_vnd": 499000,
        "level": "ADVANCED",
        "language": "vi",
        "thumbnail_video": "F2FmTdLtb_4",
        "description": (
            "Nâng tầm tư duy kiến trúc sư phần mềm: thiết kế hệ thống chịu tải lớn (Load Balancing, Caching Redis, "
            "Database Replication/Sharding, Message Queues, Rate Limiting) và triển khai, tự động mở rộng ứng dụng "
            "container trong môi trường Production với Kubernetes."
        ),
        "requirements": "Đã có kinh nghiệm xây dựng Web Backend, Database và Docker cơ bản.",
        "learning_outcomes": [
            "Phân tích yêu cầu phi chức năng (SLA, Latency P95, Throughput, Availability) và chọn kiến trúc phù hợp",
            "Thiết kế tầng Load Balancer, Redis Caching, Message Queue và tối ưu mở rộng CSDL",
            "Triển khai và quản lý Pod, Deployment, Service, ConfigMap và Ingress trên Kubernetes",
        ],
        "tags": ["System Design", "Kubernetes", "Microservices", "Redis", "Architecture"],
        "sections": [
            {
                "title": "Chương 1: Kiến trúc Hệ thống Phân tán & Chịu tải cao",
                "description": "Các mảnh ghép cốt lõi tạo nên hệ thống phục vụ hàng triệu người dùng.",
                "lessons": [
                    {
                        "title": "Bài 1: Nền tảng System Design — Scaling, Caching, CDN & Database",
                        "description": "Khóa học System Design Concepts đầy đủ từ freeCodeCamp.",
                        "video_id": "F2FmTdLtb_4",
                        "video_duration": 4200,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Phân biệt mở rộng dọc (Vertical Scaling) và mở rộng ngang (Horizontal Scaling).
- Chiến lược Caching (Cache-Aside với Redis, TTL, Cache Invalidation) giúp giảm tải DB và đưa độ trễ **P95** xuống thấp.
- Hiểu đánh đổi CAP Theorem (Consistency vs Availability khi xảy ra Partition).

*Nguồn bài giảng video: freeCodeCamp.org — System Design Concepts Course (YouTube Embed).*""",
                        "mindmap": "# Bài 1: Nền tảng System Design\n## Mở rộng\n- Vertical vs Horizontal Scaling\n- Stateless API Servers\n## Hiệu năng\n- Redis Cache-Aside\n- CDN & Read Replicas",
                    },
                    {
                        "title": "Bài 2: Load Balancer, Rate Limiting & Thiết kế Hệ thống Từng bước",
                        "description": "Cơ chế Load Balancer (IBM Technology) & Khung giải bài System Design.",
                        "video_id": "sCR3SAVdyCc",
                        "video_duration": 480,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- So sánh Load Balancer tầng L4 (TCP) và L7 (HTTP/HTTPS), thuật toán Round Robin, Least Connections và Health Checks.
- Áp dụng **Rate Limiting** (Token Bucket / Sliding Window trên Redis) để bảo vệ API đăng nhập và API AI khỏi quá tải hoặc tấn công brute-force.

*Nguồn bài giảng video: IBM Technology — What is a Load Balancer? (YouTube Embed).*""",
                        "mindmap": "# Bài 2: Load Balancer & Rate Limit\n## Load Balancing\n- L4 vs L7 Proxy\n- Health Checks\n## Bảo vệ hệ thống\n- Rate Limiting (Redis)\n- Circuit Breaker & Fallback",
                    },
                    {
                        "title": "Bài 3: Thực hành Giải bài Thiết kế Hệ thống Thực tế theo 4 Bước",
                        "description": "Hướng dẫn từng bước thiết kế hệ thống quy mô lớn (System Design Interview).",
                        "video_id": "bUHFg8CZFws",
                        "video_duration": 1800,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Quy trình 4 bước giải bài System Design: (1) Chốt yêu cầu chức năng & phi chức năng → (2) Ước lượng tải & lưu trữ → (3) Vẽ kiến trúc tổng thể & luồng dữ liệu → (4) Phân tích điểm nghẽn (Bottlenecks) và phương án dự phòng.

*Nguồn bài giảng video: System Design Interview — Step By Step Guide (YouTube Embed).*""",
                        "mindmap": "# Bài 3: Quy trình 4 Bước\n## 1. Yêu cầu\n- Functional & Non-functional\n## 2. Ước lượng & High-Level\n- QPS, Storage, Bandwidth\n## 3. Deep Dive\n- Bottlenecks & Trade-offs",
                    },
                ],
            },
            {
                "title": "Chương 2: Điều phối Container Production với Kubernetes",
                "description": "Chuyển từ Docker Compose trên một máy sang cụm Kubernetes tự phục hồi.",
                "lessons": [
                    {
                        "title": "Bài 4: Kubernetes Toàn tập — Pod, Deployment, Service, Ingress & Secrets",
                        "description": "Khóa học Kubernetes 4 giờ đầy đủ (TechWorld with Nana) + Quiz cuối khóa.",
                        "video_id": "X48VuDVv0do",
                        "video_duration": 14400,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Hiểu kiến trúc Control Plane (API Server, Scheduler, etcd) và Worker Nodes (kubelet, container runtime).
- Viết manifest YAML cho `Deployment` (tự phục hồi & Rolling Update không gián đoạn), `Service`, `ConfigMap`, `Secret` và `Ingress`.

*Nguồn bài giảng video: TechWorld with Nana — Kubernetes Tutorial for Beginners (YouTube Embed).*""",
                        "mindmap": "# Bài 4: Kubernetes Production\n## Tài nguyên cốt lõi\n- Pod & Deployment\n- Service & Ingress\n- ConfigMap & Secret\n## Vận hành\n- Self-healing & Auto-scaling\n- Zero-downtime Rolling Update",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra cuối khóa: System Design & Kubernetes",
            "description": "Đánh giá tư duy thiết kế hệ thống phân tán và Kubernetes (đạt >= 70%).",
            "questions": [
                ("Để có thể mở rộng ngang (Horizontal Scaling) nhiều bản sao Backend API sau Load Balancer, tầng API nên thiết kế theo nguyên tắc nào?", ["Lưu phiên đăng nhập trong biến RAM cục bộ của từng server", "Stateless (không giữ trạng thái phiên cục bộ; lưu session/cache tập trung ở Redis/DB)", "Chỉ chạy 1 luồng duy nhất", "Tắt toàn bộ cache"], 1, "Stateless cho phép Load Balancer điều phối request tới bất kỳ instance nào và thêm/bớt server linh hoạt."),
                ("Mô hình Cache-Aside với Redis hoạt động theo trình tự nào khi đọc dữ liệu?", ["Luôn đọc DB rồi xóa Redis", "Kiểm tra Redis trước → nếu miss thì đọc DB, lưu lại vào Redis kèm TTL rồi trả kết quả", "Chỉ ghi vào Redis không ghi DB", "Bỏ qua TTL"], 1, "Cache-Aside giúp phục vụ các truy vấn lặp cực nhanh từ RAM mà vẫn giữ DB làm nguồn chân lý."),
                ("Tại sao cần thiết lập Rate Limiting trên các endpoint như `/auth/login` hoặc `/ai/recommendations`?", ["Làm chậm người dùng bình thường", "Ngăn tấn công brute-force, chống spam tài nguyên đắt đỏ (LLM/CPU) và bảo vệ tính sẵn sàng hệ thống", "Thay thế HTTPS", "Tăng kích thước JSON"], 1, "Rate Limiting giới hạn tần suất gọi bất thường theo IP/tài khoản để hệ thống không bị sập."),
                ("Trong Kubernetes, đối tượng nào đảm bảo luôn duy trì đúng số lượng bản sao Pod mong muốn và hỗ trợ cập nhật không gián đoạn (Rolling Update)?", ["ConfigMap", "Deployment", "Secret", "Volume"], 1, "`Deployment` quản lý `ReplicaSet` để tự phục hồi Pod lỗi và thực hiện Rolling Update/Rollback."),
                ("Độ trễ `P95 <= 3 giây` trong SLA hiệu năng có nghĩa là gì?", ["Trung bình mọi request mất đúng 3 giây", "Ít nhất 95% tổng số request hoàn thành trong vòng 3 giây trở xuống", "Chỉ 5% request chạy thành công", "Hệ thống chạy 95 phút mỗi ngày"], 1, "Phân vị P95 phản ánh trải nghiệm thực tế tốt hơn giá trị trung bình vì không bị che lấp các đuôi trễ cao."),
            ],
        },
        "assignment": {
            "title": "Dự án thực hành: Viết Tài liệu Thiết kế Hệ thống (ADR) cho Nền tảng EdTech 100.000 người dùng",
            "description": "Vẽ sơ đồ kiến trúc hệ thống chịu tải cao, tính toán QPS/Cache và viết manifest Kubernetes Deployment.",
            "instructions": (
                "1. Vẽ sơ đồ kiến trúc (CDN, Load Balancer, API, AI Service, Redis, PostgreSQL Primary/Replica, Worker).\n"
                "2. Nêu rõ chiến lược Caching, Rate Limiting và xử lý khi AI Service gặp sự cố (Fallback).\n"
                "3. Viết 1 file YAML Kubernetes `Deployment` + `Service` cho Backend API kèm readinessProbe."
            ),
        },
    },

    # ─── 15. CYBERSECURITY & WEB SECURITY ─────────────────────────────────
    {
        "title": "An toàn Thông tin & Bảo mật Ứng dụng Web (OWASP & Ethical Hacking)",
        "category_name": "Lập trình",
        "price_vnd": 349000,
        "level": "INTERMEDIATE",
        "language": "vi",
        "thumbnail_video": "2_lswM1S264",
        "description": (
            "Hiểu cách kẻ tấn công khai thác lỗ hổng để tự tay xây dựng ứng dụng Web an toàn theo chuẩn OWASP Top 10. "
            "Học bảo mật xác thực (Password Hashing, JWT, Token Rotation), phòng chống SQL Injection, XSS, CSRF, "
            "IDOR / Broken Access Control và kỹ năng kiểm thử bảo mật hợp pháp."
        ),
        "requirements": "Biết nền tảng HTTP, Web cơ bản và SQL cơ bản.",
        "learning_outcomes": [
            "Nhận diện và vá triệt để các lỗ hổng OWASP Top 10: Broken Access Control, SQLi, XSS, CSRF, SSRF",
            "Thiết kế cơ chế xác thực an toàn: băm mật khẩu bcrypt/Argon2, HttpOnly Cookie, thu hồi phiên token_version",
            "Thực hiện rà soát bảo mật RBAC và nhật ký kiểm toán (Audit Logging) cho ứng dụng thực tế",
        ],
        "tags": ["Cybersecurity", "Web Security", "OWASP", "RBAC", "Ethical Hacking"],
        "sections": [
            {
                "title": "Chương 1: Nền tảng An toàn Thông tin & Mô hình Mối đe dọa",
                "description": "Nắm vững tam giác bảo mật CIA, mã hóa và kiểm soát truy cập.",
                "lessons": [
                    {
                        "title": "Bài 1: Tổng quan An toàn Thông tin — CIA Triad & Nguyên tắc Phòng thủ theo Chiều sâu",
                        "description": "Nhập môn Cybersecurity (Simplilearn & My CS).",
                        "video_id": "U_P23SqJaDc",
                        "video_duration": 18000,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Hiểu 3 trụ cột **CIA**: Tính bí mật (Confidentiality), Tính toàn vẹn (Integrity) và Tính sẵn sàng (Availability).
- Phân biệt rõ **Encoding** (Base64 — KHÔNG bảo mật), **Hashing một chiều** (bcrypt/Argon2/HMAC cho mật khẩu & ẩn danh PII) và **Encryption hai chiều** (AES/Fernet cho kho khóa AI Key Vault).

*Nguồn bài giảng video: My CS — Cyber Security Full Course for Beginners (YouTube Embed).*""",
                        "mindmap": "# Bài 1: Nền tảng Bảo mật\n## Tam giác CIA\n- Confidentiality\n- Integrity\n- Availability\n## Mật mã ứng dụng\n- Hashing (bcrypt / HMAC)\n- Encryption (AES / TLS)\n- Tuyệt đối không lưu plaintext password",
                    },
                ],
            },
            {
                "title": "Chương 2: Lỗ hổng Web OWASP Top 10 & Kiểm thử Xâm nhập Hợp pháp",
                "description": "Cách phòng vệ SQL Injection, XSS, IDOR và kiểm thử bảo mật ứng dụng Web.",
                "lessons": [
                    {
                        "title": "Bài 2: Kiểm thử Bảo mật Ứng dụng Web — SQLi, XSS, CSRF & IDOR",
                        "description": "Khóa học Ethical Hacking 101: Web App Penetration Testing (freeCodeCamp).",
                        "video_id": "2_lswM1S264",
                        "video_duration": 7200,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- **Chống SQL Injection:** Luôn dùng Parameterized Queries / ORM bind parameters, tuyệt đối không nối chuỗi biến người dùng vào câu SQL.
- **Chống XSS:** Escape HTML trước khi render, chỉ cho phép URL `http(s)://` và tuyệt đối chặn `javascript:`.
- **Chống Broken Access Control / IDOR:** Không bao giờ tin vai trò hay `user_id` gửi từ trình duyệt; luôn xác minh chủ sở hữu bản ghi ngay tại tầng Backend API!

*Nguồn bài giảng video: freeCodeCamp.org — Web App Penetration Testing (YouTube Embed).*""",
                        "mindmap": "# Bài 2: OWASP Top 10\n## Injection & XSS\n- Parameterized SQL\n- HTML Escaping & CSP\n## Access Control\n- RBAC tại Backend\n- Kiểm tra quyền sở hữu (chống IDOR)",
                    },
                    {
                        "title": "Bài 3: Bảo mật Mạng, TLS/HTTPS & Thu hồi Phiên Xác thực",
                        "description": "Khóa học Network Penetration Testing (freeCodeCamp) + Quiz cuối khóa.",
                        "video_id": "3Kq1MIfTWCE",
                        "video_duration": 52800,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Hiểu vai trò TLS/HTTPS, khóa bí mật `SECRET_KEY`, cookie cờ `HttpOnly; Secure; SameSite` và vô hiệu hóa JWT cũ ngay lập tức qua cột `token_version` khi đổi mật khẩu hoặc đổi vai trò.
- Lưu vết mọi hành động nhạy cảm vào `AuditLogs` sau khi đã lọc sạch mật khẩu và token.

*Nguồn bài giảng video: freeCodeCamp.org — Network Penetration Testing Course (YouTube Embed).*""",
                        "mindmap": "# Bài 3: Bảo mật Xác thực & Mạng\n## Session & JWT\n- HttpOnly & SameSite Cookie\n- token_version revocation\n## Giám sát\n- AuditLogs (đã lọc secret)\n- Nguyên tắc Least Privilege",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra cuối khóa: An toàn Thông tin & Bảo mật Web",
            "description": "Đánh giá khả năng nhận diện và phòng chống lỗ hổng OWASP Top 10 (đạt >= 70%).",
            "questions": [
                ("Biện pháp hiệu quả nhất để ngăn chặn lỗ hổng SQL Injection là gì?", ["Đổi tên bảng thành chữ hoa", "Sử dụng truy vấn tham số hóa (Parameterized Queries / ORM bind parameters)", "Ẩn nút tìm kiếm bằng CSS", "Dùng Base64"], 1, "Truy vấn tham số hóa tách biệt hoàn toàn dữ liệu người dùng khỏi cấu trúc lệnh SQL."),
                ("Lỗ hổng IDOR (Insecure Direct Object Reference) xảy ra khi nào?", ["Mật khẩu ngắn hơn 6 ký tự", "Backend không kiểm tra quyền sở hữu bản ghi, cho phép người dùng A đổi ID trên URL để xem/sửa dữ liệu của người dùng B", "Ảnh không tải được", "Server bị đầy ổ cứng"], 1, "Mọi endpoint đọc/sửa/xóa tài nguyên riêng tư đều phải kiểm tra `record.owner_id == current_user.id` (hoặc quyền Admin) ở Backend."),
                ("Tại sao khi lưu mật khẩu người dùng xuống cơ sở dữ liệu ta dùng bcrypt/Argon2 thay vì mã hóa AES hay MD5?", ["Vì bcrypt ngắn hơn", "Vì bcrypt/Argon2 là hàm băm một chiều chậm có muối (salt) riêng, chống dò bảng cầu vồng và brute-force", "Vì AES không chạy trên Python", "Vì MD5 không lưu được chữ hoa"], 1, "Mật khẩu phải băm một chiều với thuật toán chuyên dụng chậm và có salt ngẫu nhiên."),
                ("Cơ chế tăng `token_version` trong bảng `users` khi Admin đổi vai trò hoặc người dùng đổi mật khẩu có tác dụng gì?", ["Tăng dung lượng bộ nhớ", "Vô hiệu hóa ngay lập tức mọi JWT cũ đã phát hành trước đó mà không phải chờ hết hạn", "Tự động đăng ký tài khoản mới", "Bỏ qua đăng nhập"], 1, "Backend đối chiếu `token_version` trong JWT với DB giúp thu hồi phiên tức thì."),
                ("Khi ghi nhật ký `AuditLogs` cho thao tác quản trị, dữ liệu nào TUYỆT ĐỐI không được lưu vào log?", ["Thời điểm thực hiện", "Mật khẩu, JWT access/refresh token và API key thô", "Mã hành động (`course.approve`)", "ID đối tượng tác động"], 1, "Nhật ký phải được sanitize để không biến bảng log thành điểm rò rỉ thông tin xác thực."),
            ],
        },
        "assignment": {
            "title": "Dự án thực hành: Báo cáo Rà soát Bảo mật OWASP & Kiểm thử RBAC",
            "description": "Thực hiện kiểm thử phân quyền 401/403, kiểm tra chống IDOR và kiểm tra lọc secret cho một ứng dụng Web API.",
            "instructions": (
                "1. Lập bảng 6 kịch bản kiểm thử bảo mật (chưa đăng nhập, sinh viên gọi API admin, giảng viên sửa khóa người khác, XSS trong tên khóa, SQLi ở ô tìm kiếm, lộ secret trong log).\n"
                "2. Ghi rõ kết quả mong đợi, kết quả thực tế và biện pháp khắc phục tương ứng."
            ),
        },
    },

    # ─── 16. DIGITAL MARKETING & SEO ──────────────────────────────────────
    {
        "title": "Digital Marketing, SEO Thực chiến & Tăng trưởng Sản phẩm Số",
        "category_name": "Marketing",
        "price_vnd": 199000,
        "level": "BEGINNER",
        "language": "vi",
        "thumbnail_video": "xsVTqzratPs",
        "description": (
            "Khóa học Digital Marketing và SEO bài bản dựa trên giáo trình thực chiến của Ahrefs và Simplilearn. "
            "Học cách xây dựng phễu tiếp thị số, nghiên cứu từ khóa theo ý định tìm kiếm (Search Intent), "
            "tối ưu On-page/Technical SEO và đo lường tỷ lệ chuyển đổi (CTR, Conversion Rate) bằng dữ liệu."
        ),
        "requirements": "Không yêu cầu kinh nghiệm Marketing trước đó. Phù hợp sinh viên CNTT, HTTT, Kinh tế muốn tự đẩy tăng trưởng sản phẩm.",
        "learning_outcomes": [
            "Xây dựng chiến lược Digital Marketing đa kênh gắn với phễu nhận biết → cân nhắc → chuyển đổi",
            "Nghiên cứu từ khóa, phân tích Search Intent và tối ưu bài viết/trang sản phẩm chuẩn On-page SEO",
            "Đọc hiểu các chỉ số hiệu quả thực tế: CTR, Conversion Rate, CAC và LTV để tối ưu chiến dịch",
        ],
        "tags": ["Digital Marketing", "SEO", "Content Marketing", "Growth", "Analytics"],
        "sections": [
            {
                "title": "Chương 1: Tổng quan Digital Marketing & Phễu Chuyển đổi",
                "description": "Hiểu bức tranh toàn cảnh các kênh tiếp thị số và hành trình khách hàng.",
                "lessons": [
                    {
                        "title": "Bài 1: Digital Marketing là gì? Bản đồ Kênh & Phễu Chuyển đổi",
                        "description": "Khóa học Digital Marketing căn bản (Simplilearn).",
                        "video_id": "nU-IIXBWlS4",
                        "video_duration": 10800,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Phân biệt Owned Media (Website, Blog, Email), Earned Media (SEO tự nhiên, chia sẻ) và Paid Media (Google/Meta Ads).
- Thiết kế phễu chuyển đổi cho nền tảng khóa học: *Lượt xem trang khóa (Course View) → Làm Intake Test → Xem Gợi ý AI → Thêm giỏ hàng → Thanh toán thành công*.

*Nguồn bài giảng video: Simplilearn — Digital Marketing Course for Beginners (YouTube Embed).*""",
                        "mindmap": "# Bài 1: Digital Marketing\n## 3 nhóm kênh\n- Owned (Web/Email)\n- Earned (SEO/PR)\n- Paid (Ads)\n## Phễu AARRR\n- Acquisition -> Activation\n- Retention -> Revenue",
                    },
                ],
            },
            {
                "title": "Chương 2: SEO Thực chiến cùng Ahrefs — Từ khóa, On-page & Technical SEO",
                "description": "Đưa website và trang khóa học lên top tìm kiếm Google bền vững không tốn tiền quảng cáo.",
                "lessons": [
                    {
                        "title": "Bài 2: SEO cho Người mới — Cách Google Xếp hạng & Search Intent",
                        "description": "Hướng dẫn SEO nền tảng từ Ahrefs.",
                        "video_id": "DvwS7cV9GmQ",
                        "video_duration": 660,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Hiểu 3 bước của công cụ tìm kiếm: Crawling (thu thập) → Indexing (lập chỉ mục) → Ranking (xếp hạng).
- Phân loại 4 nhóm ý định tìm kiếm (**Search Intent**): Informational (tìm hiểu), Navigational, Commercial Investigation (so sánh) và Transactional (mua ngay).

*Nguồn bài giảng video: Ahrefs — SEO For Beginners (YouTube Embed).*""",
                        "mindmap": "# Bài 2: Cơ chế SEO\n## Công cụ tìm kiếm\n- Crawl -> Index -> Rank\n## Search Intent\n- Informational\n- Commercial\n- Transactional",
                    },
                    {
                        "title": "Bài 3: Khóa học SEO Toàn diện — Nghiên cứu Từ khóa, On-page & Link Building",
                        "description": "Khóa học Complete SEO Course từ Ahrefs + Quiz cuối khóa.",
                        "video_id": "xsVTqzratPs",
                        "video_duration": 7200,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Tối ưu On-page chuẩn mực: thẻ `<title>` rõ ràng, `meta description` thu hút click, cấu trúc duy nhất 1 thẻ `<h1>` và các `<h2>/<h3>` mạch lạc, URL gọn thân thiện và tốc độ tải trang Core Web Vitals.
- Theo dõi tỷ lệ nhấp (CTR) và tỷ lệ chuyển đổi 7 ngày để đánh giá hiệu quả nội dung thay vì chỉ đếm lượt xem ảo.

*Nguồn bài giảng video: Ahrefs — Complete SEO Course for Beginners (YouTube Embed).*""",
                        "mindmap": "# Bài 3: SEO Thực chiến\n## Nghiên cứu từ khóa\n- Volume vs Keyword Difficulty\n## On-page & Technical\n- Title, H1-H3, Semantic HTML\n- Tốc độ trang & Mobile-friendly",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra cuối khóa: Digital Marketing & SEO",
            "description": "Đánh giá kiến thức phễu tiếp thị, Search Intent và tối ưu SEO (đạt >= 70%).",
            "questions": [
                ("`Search Intent` (ý định tìm kiếm) trong SEO có ý nghĩa gì?", ["Tốc độ mạng của người dùng", "Mục đích thực sự đằng sau từ khóa người dùng gõ vào Google (tìm hiểu, so sánh hay muốn mua)", "Số lượng hình ảnh trên trang", "Ngân sách chạy quảng cáo"], 1, "Nội dung khớp đúng Search Intent mới có thể xếp hạng cao và chuyển đổi tốt."),
                ("Thứ tự 3 giai đoạn hoạt động của Google Search là gì?", ["Ranking → Crawling → Indexing", "Crawling → Indexing → Ranking", "Indexing → Ads → Crawling", "Design → Hosting → Ads"], 1, "Googlebot thu thập trang (Crawl), phân tích lưu vào chỉ mục (Index) rồi mới xếp hạng (Rank)."),
                ("Kỹ thuật SEO On-page nào dưới đây giúp cả người dùng lẫn công cụ tìm kiếm hiểu rõ cấu trúc trang khóa học?", ["Nhồi nhét từ khóa ẩn màu trắng trùng màu nền", "Dùng Semantic HTML, 1 thẻ `<h1>` rõ ràng, thẻ `<title>` hấp dẫn và tốc độ tải nhanh", "Đặt tất cả nội dung vào 1 ảnh lớn không có alt", "Chặn toàn bộ bot trong robots.txt"], 1, "Cấu trúc rõ ràng, nội dung hữu ích và tốc độ tốt là nền tảng SEO bền vững."),
                ("Chỉ số `CTR` (Click-Through Rate) được tính bằng công thức nào?", ["Số lần hiển thị / Số lượt click", "(Số lượt click / Số lần hiển thị) × 100%", "Doanh thu / Chi phí", "Số đơn hàng / Số trang"], 1, "CTR đo tỷ lệ người dùng thực sự nhấp vào kết quả sau khi nhìn thấy."),
                ("Chiến lược nào giúp tăng trưởng bền vững thay vì chỉ đốt tiền quảng cáo ngắn hạn?", ["Mua lượt click ảo", "Kết hợp Owned Media (nội dung chất lượng, SEO) với theo dõi phễu chuyển đổi và tỷ lệ quay lại", "Giảm giá 99% vĩnh viễn", "Không cần đo lường dữ liệu"], 1, "Tối ưu phễu chuyển đổi và nội dung hữu ích tạo nguồn khách hàng tự nhiên với chi phí thấp."),
            ],
        },
        "assignment": {
            "title": "Dự án thực hành: Kế hoạch SEO & Phễu Tăng trưởng cho 1 Khóa học CNTT",
            "description": "Lập bộ 10 từ khóa phân theo Search Intent và bản nháp On-page SEO cho trang giới thiệu khóa học.",
            "instructions": (
                "1. Chọn 1 khóa học CNTT và liệt kê 10 từ khóa mục tiêu phân loại theo Search Intent.\n"
                "2. Viết thẻ Title (< 60 ký tự), Meta Description (< 155 ký tự) và dàn ý H1–H3 cho trang đích.\n"
                "3. Đề xuất 3 KPI đo lường hiệu quả trong 30 ngày đầu."
            ),
        },
    },

    # ─── 17. PRODUCT MANAGEMENT & STARTUP (Y COMBINATOR) ──────────────────
    {
        "title": "Quản trị Sản phẩm & Khởi nghiệp Công nghệ (Y Combinator Startup School)",
        "category_name": "Kinh doanh",
        "price_vnd": 299000,
        "level": "INTERMEDIATE",
        "language": "vi",
        "thumbnail_video": "CBYhVcO4WgI",
        "description": (
            "Học tư duy xây dựng sản phẩm công nghệ từ các bài giảng kinh điển của Y Combinator (Sam Altman, "
            "Startup School) và TED. Từ cách kiểm chứng ý tưởng, phỏng vấn khách hàng, xây dựng MVP gọn nhẹ, "
            "đo lường Product-Market Fit đến gọi vốn khởi nghiệp."
        ),
        "requirements": "Phù hợp sinh viên CNTT, HTTT muốn làm Product Manager, Business Analyst hoặc phát triển đồ án thành sản phẩm thật.",
        "learning_outcomes": [
            "Đánh giá chất lượng ý tưởng sản phẩm qua nỗi đau thật (Hair-on-fire problem) và khảo sát người dùng",
            "Phân định phạm vi MVP (Minimum Viable Product) bằng ma trận ưu tiên tác động – khả thi",
            "Nắm vững chỉ số tăng trưởng cốt lõi (Retention, Cohort, Unit Economics) và nguyên lý gọi vốn Startup",
        ],
        "tags": ["Product Management", "Startup", "Business Model", "MVP", "Y Combinator"],
        "sections": [
            {
                "title": "Chương 1: Ý tưởng Sản phẩm, Khách hàng & Xây dựng MVP",
                "description": "Làm sao tạo ra thứ người dùng thực sự cần thay vì viết code rồi không ai dùng.",
                "lessons": [
                    {
                        "title": "Bài 1: 4 Yếu tố Quyết định Thành bại của Startup (Ý tưởng, Sản phẩm, Đội ngũ, Thực thi)",
                        "description": "Bài giảng kinh điển Stanford / Y Combinator Lecture 1 (Sam Altman & Dustin Moskovitz).",
                        "video_id": "CBYhVcO4WgI",
                        "video_duration": 2880,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Hiểu triết lý cốt lõi của Y Combinator: **"Make something people want"** — thà có 100 người yêu thích sản phẩm cuồng nhiệt còn hơn 10.000 người chỉ thấy "cũng bình thường".
- Nhận diện 4 trụ cột: Ý tưởng (Idea), Sản phẩm (Product), Đội ngũ (Team) và Thực thi (Execution).

*Nguồn bài giảng video: Y Combinator — How to Start a Startup Lecture 1 (YouTube Embed).*""",
                        "mindmap": "# Bài 1: Nền tảng Startup\n## 4 Trụ cột\n- Idea (Thị trường tăng trưởng)\n- Product (Người dùng yêu thích)\n- Team (Đồng sáng lập ăn ý)\n- Execution (Tốc độ lặp)",
                    },
                    {
                        "title": "Bài 2: Cách Tìm & Kiểm chứng Ý tưởng Sản phẩm (Tránh bẫy Tarpit Ideas)",
                        "description": "Y Combinator Startup School — How to Get and Evaluate Startup Ideas.",
                        "video_id": "Th8JoIan4dg",
                        "video_duration": 2100,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Bắt đầu từ **vấn đề thật** (như sinh viên CNTT chọn sai khóa học, học bỏ dở) thay vì ôm công nghệ đi tìm bài toán.
- Cách phỏng vấn người dùng không dẫn dụ (hỏi về hành vi quá khứ thực tế thay vì hỏi *"Bạn có muốn dùng app này không?"*).

*Nguồn bài giảng video: Y Combinator Startup School — Evaluating Startup Ideas (YouTube Embed).*""",
                        "mindmap": "# Bài 2: Kiểm chứng Ý tưởng\n## Vấn đề thật\n- Tần suất cao & Cấp thiết\n- Sẵn sàng trả tiền\n## Phỏng vấn khách hàng\n- Hỏi trải nghiệm quá khứ\n- Tránh câu hỏi giả định",
                    },
                ],
            },
            {
                "title": "Chương 2: Thời điểm Thị trường, Tăng trưởng & Gọi vốn",
                "description": "Phân tích yếu tố thành công thực nghiệm và cấu trúc tài chính khởi nghiệp.",
                "lessons": [
                    {
                        "title": "Bài 3: Yếu tố Quan trọng Nhất Quyết định Thành công Startup (Nghiên cứu 200 Công ty)",
                        "description": "Bài diễn thuyết TED của Bill Gross — The single biggest reason why start-ups succeed.",
                        "video_id": "bNpx7gpSqbY",
                        "video_duration": 400,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Phân tích 5 nhân tố từ nghiên cứu hơn 200 startup: **Timing (Thời điểm thị trường — 42%)**, Team/Execution (32%), Idea (28%), Business Model (24%) và Funding (14%).
- Biết cách đánh giá xem người dùng hiện tại đã sẵn sàng đón nhận giải pháp AI/BI của bạn hay chưa.

*Nguồn bài giảng video: TED — Bill Gross (YouTube Embed).*""",
                        "mindmap": "# Bài 3: 5 Nhân tố Thành công\n## Xếp hạng thực nghiệm\n- 1. Timing (42%)\n- 2. Team & Execution (32%)\n- 3. Idea (28%)\n- 4. Business Model (24%)",
                    },
                    {
                        "title": "Bài 4: Cơ chế Gọi vốn Khởi nghiệp, Định giá & Pitch Deck",
                        "description": "Y Combinator Startup School — How Startup Fundraising Works + Quiz cuối khóa.",
                        "video_id": "zBUhQPPS9AY",
                        "video_duration": 1800,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Phân biệt các vòng gọi vốn (Bootstrapping, Angel/Pre-seed, Seed, Series A) và cơ chế SAFE note.
- Trình bày bài Pitch ngắn gọn thuyết phục bằng **bằng chứng tăng trưởng thực tế** (Retention, Doanh thu, Cohort) thay vì chỉ hứa hẹn tương lai.

*Nguồn bài giảng video: Y Combinator Startup School — How Fundraising Works (YouTube Embed).*""",
                        "mindmap": "# Bài 4: Gọi vốn & Pitch\n## Các giai đoạn\n- Pre-seed / Seed / Series A\n- SAFE vs Equity\n## Pitch thuyết phục\n- Problem -> Solution -> Traction\n- Unit Economics & Team",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra cuối khóa: Quản trị Sản phẩm & Khởi nghiệp",
            "description": "Đánh giá tư duy sản phẩm, MVP, phỏng vấn người dùng và mô hình kinh doanh (đạt >= 70%).",
            "questions": [
                ("Mục tiêu cốt lõi của phiên bản MVP (Minimum Viable Product) là gì?", ["Làm đủ 100 tính năng hoàn hảo trong 2 năm rồi mới ra mắt", "Xây phiên bản gọn nhất giải quyết đúng nỗi đau lõi để đưa ra người dùng thật kiểm chứng nhanh và học hỏi", "Bỏ qua mọi kiểm thử và bảo mật", "Chỉ làm slide không cần sản phẩm"], 1, "MVP giúp kiểm chứng giả thuyết sản phẩm nhanh nhất với chi phí thấp nhất."),
                ("Khi phỏng vấn người dùng để kiểm chứng vấn đề, câu hỏi nào cho dữ liệu đáng tin cậy nhất?", ["'Nếu tôi làm app AI này bạn có mua không?'", "'Lần gần nhất bạn mua khóa học trực tuyến là khi nào, bạn chọn bằng cách nào và gặp khó khăn gì?'", "'Bạn thấy ý tưởng của tôi có hay không?'", "'Bạn thích màu tím hay màu xanh?'"], 1, "Hỏi về hành vi thực tế trong quá khứ tránh được lời khen xã giao sai lệch."),
                ("Theo nghiên cứu của Bill Gross trên hơn 200 startup, yếu tố nào có tỷ trọng ảnh hưởng lớn nhất tới thành bại?", ["Số tiền gọi vốn ban đầu", "Thời điểm thị trường (Timing)", "Văn phòng đẹp", "Số lượng logo"], 1, "Timing chiếm 42% — sản phẩm phải giải quyết nhu cầu vào đúng lúc thị trường đã sẵn sàng."),
                ("Dấu hiệu rõ ràng nhất cho thấy sản phẩm đạt Product-Market Fit là gì?", ["Chạy nhiều quảng cáo", "Người dùng quay lại sử dụng tự nhiên (Retention cao) và chủ động giới thiệu cho người khác", "Đội ngũ có nhiều chức danh", "Website có nhiều hiệu ứng động"], 1, "Tỷ lệ giữ chân (Retention) ổn định và truyền miệng tự nhiên là thước đo chân thực nhất của Product-Market Fit."),
                ("Chỉ số nào phản ánh tốt nhất chất lượng sản phẩm đào tạo trực tuyến bên cạnh doanh thu?", ["Số lần đổi logo", "Tỷ lệ hoàn thành khóa học (Cohort 30 ngày) và mức độ hài lòng của học viên", "Số màu sắc sử dụng", "Dung lượng mã nguồn"], 1, "Doanh thu cao nhưng hoàn thành thấp cho thấy sản phẩm có vấn đề về kỳ vọng hoặc chất lượng học liệu."),
            ],
        },
        "assignment": {
            "title": "Dự án thực hành: Viết Bản đặc tả Sản phẩm (PRD) & Ma trận Ưu tiên MVP",
            "description": "Lập tài liệu PRD 1 trang cho một tính năng mới kèm bảng chấm điểm ưu tiên Impact/Frequency/Feasibility.",
            "instructions": (
                "1. Mô tả rõ 1 vấn đề người dùng, đối tượng mục tiêu và tuyên bố giá trị.\n"
                "2. Liệt kê 5 tính năng đề xuất và chấm điểm ưu tiên `0.40*I + 0.35*F + 0.25*K` để chọn 2 tính năng làm trong MVP.\n"
                "3. Định nghĩa 3 chỉ số đo thành công (Success Metrics) sau khi ra mắt."
            ),
        },
    },

    # ─── 18. PERSONAL FINANCE & INVESTING ─────────────────────────────────
    {
        "title": "Tài chính Cá nhân, Kinh tế Vĩ mô & Tư duy Đầu tư Căn bản",
        "category_name": "Tài chính",
        "price_vnd": 149000,
        "level": "BEGINNER",
        "language": "vi",
        "thumbnail_video": "PHe0bXAIuk0",
        "description": (
            "Trang bị nền tảng tài chính thiết yếu cho sinh viên sắp ra trường và người mới đi làm: "
            "lập ngân sách 50/30/20, xây quỹ dự phòng, hiểu chu kỳ kinh tế vĩ mô (Ray Dalio), "
            "lãi kép, quản trị rủi ro và tư duy đầu tư dài hạn bài bản (Bill Ackman)."
        ),
        "requirements": "Không yêu cầu kiến thức tài chính hay kinh tế trước đó.",
        "learning_outcomes": [
            "Lập kế hoạch quản lý dòng tiền cá nhân theo quy tắc 50/30/20 và xây dựng quỹ dự phòng khẩn cấp",
            "Hiểu cơ chế vận hành của tín dụng, lạm phát, lãi suất và chu kỳ kinh tế vĩ mô",
            "Phân biệt các lớp tài sản, hiểu sức mạnh lãi kép và nguyên tắc đa dạng hóa quản trị rủi ro",
        ],
        "tags": ["Personal Finance", "Investing", "Budgeting", "Macroeconomics", "Risk Management"],
        "sections": [
            {
                "title": "Chương 1: Quản lý Dòng tiền Cá nhân & Quỹ Dự phòng",
                "description": "Kiểm soát thu chi, thoát bẫy nợ tiêu dùng và tạo nền móng an toàn tài chính.",
                "lessons": [
                    {
                        "title": "Bài 1: Quy tắc Quản lý Ngân sách 50/30/20 & Quỹ Dự phòng Khẩn cấp",
                        "description": "Hướng dẫn thực hành quản lý tiền cá nhân (WhiteBoard Finance).",
                        "video_id": "HQzoZfc3GwQ",
                        "video_duration": 780,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Phân bổ thu nhập ròng hàng tháng theo khung **50% Nhu cầu thiết yếu – 30% Mong muốn cá nhân – 20% Tiết kiệm & Đầu tư**.
- Xây dựng **Quỹ dự phòng khẩn cấp (Emergency Fund)** tương đương **3–6 tháng chi phí sinh hoạt** trước khi đầu tư vào các tài sản biến động cao.

*Nguồn bài giảng video: WhiteBoard Finance — How To Manage Your Money (50/30/20 Rule) (YouTube Embed).*""",
                        "mindmap": "# Bài 1: Ngân sách Cá nhân\n## Quy tắc 50/30/20\n- 50% Thiết yếu\n- 30% Mong muốn\n- 20% Tiết kiệm & Đầu tư\n## An toàn tài chính\n- Quỹ dự phòng 3-6 tháng\n- Tránh nợ lãi suất cao",
                    },
                    {
                        "title": "Bài 2: Kiến thức Tài chính Nền tảng — Tín dụng, Lãi kép & Lạm phát",
                        "description": "Khóa học Financial Literacy căn bản (izzitEDU).",
                        "video_id": "4j2emMn7UaI",
                        "video_duration": 1800,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Hiểu công thức **lãi kép** `A = P × (1 + r)^n` và quy tắc 72 ước tính thời gian nhân đôi tài sản.
- Hiểu tác động bào mòn sức mua của lạm phát khi giữ toàn bộ tiền mặt dài hạn không sinh lời.

*Nguồn bài giảng video: izzitEDU — Financial Literacy Full Video (YouTube Embed).*""",
                        "mindmap": "# Bài 2: Lãi kép & Lạm phát\n## Lãi kép\n- Thời gian là đòn bẩy lớn nhất\n- Quy tắc 72\n## Rủi ro sức mua\n- Lạm phát\n- Chi phí cơ hội",
                    },
                ],
            },
            {
                "title": "Chương 2: Kinh tế Vĩ mô & Tư duy Đầu tư Dài hạn",
                "description": "Nhìn rõ cỗ máy kinh tế và nguyên tắc đầu tư có kỷ luật.",
                "lessons": [
                    {
                        "title": "Bài 3: Cỗ máy Kinh tế Vận hành như thế nào? (Ray Dalio)",
                        "description": "Bài giảng trực quan nổi tiếng toàn cầu của Ray Dalio — How The Economic Machine Works.",
                        "video_id": "PHe0bXAIuk0",
                        "video_duration": 1860,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Hiểu 3 động lực chính chi phối nền kinh tế: Tăng trưởng năng suất dài hạn, Chu kỳ nợ ngắn hạn (5–8 năm) và Chu kỳ nợ dài hạn.
- Hiểu vai trò điều tiết lãi suất của Ngân hàng Trung ương trong kiểm soát lạm phát và suy thoái.

*Nguồn bài giảng video: Principles by Ray Dalio — How The Economic Machine Works (YouTube Embed).*""",
                        "mindmap": "# Bài 3: Cỗ máy Kinh tế\n## 3 Động lực\n- Tăng trưởng năng suất\n- Chu kỳ nợ ngắn hạn\n- Chu kỳ nợ dài hạn\n## Chính sách tiền tệ\n- Lãi suất & Lạm phát",
                    },
                    {
                        "title": "Bài 4: Tư duy Đầu tư, Định giá Doanh nghiệp & Quản trị Rủi ro (Bill Ackman)",
                        "description": "Bài giảng toàn diện về Tài chính & Đầu tư trong dưới 1 giờ (Big Think) + Quiz cuối khóa.",
                        "video_id": "WEDIj9JBTC8",
                        "video_duration": 2640,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Hiểu bản chất cổ phiếu là quyền sở hữu một phần doanh nghiệp thực sự, không phải tờ vé số.
- Nguyên tắc quản trị rủi ro: đa dạng hóa danh mục (ETF chỉ số, tiền gửi, cổ phiếu), không dùng đòn bẩy quá mức và đầu tư định kỳ dài hạn (DCA).

*Nguồn bài giảng video: Big Think — Bill Ackman on Finance and Investing (YouTube Embed).*""",
                        "mindmap": "# Bài 4: Tư duy Đầu tư\n## Bản chất tài sản\n- Dòng tiền & Giá trị nội tại\n## Quản trị rủi ro\n- Đa dạng hóa (ETF/Portfolio)\n- Kỷ luật dài hạn (DCA)",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra cuối khóa: Tài chính Cá nhân & Tư duy Đầu tư",
            "description": "Đánh giá kiến thức quản lý dòng tiền, lãi kép, vĩ mô và quản trị rủi ro (đạt >= 70%).",
            "questions": [
                ("Trong quy tắc quản lý ngân sách 50/30/20, tỷ lệ 20% được ưu tiên dành cho mục đích nào?", ["Mua sắm giải trí", "Tiết kiệm, xây quỹ dự phòng, trả nợ sớm và đầu tư tương lai", "Tiền thuê nhà", "Ăn uống hàng ngày"], 1, "20% dành cho mục tiêu tài chính dài hạn như tiết kiệm, quỹ dự phòng và đầu tư."),
                ("Quỹ dự phòng khẩn cấp (Emergency Fund) thường được khuyến nghị có quy mô bao nhiêu?", ["Bằng 1 tuần tiền ăn", "Tương đương 3 đến 6 tháng chi phí sinh hoạt thiết yếu", "Đầu tư 100% vào tiền mã hóa biến động mạnh", "Không cần quỹ dự phòng"], 1, "Quỹ 3–6 tháng chi phí thiết yếu giữ thanh khoản cao giúp bạn vượt qua biến cố mà không phải bán tháo tài sản."),
                ("Theo Quy tắc 72, nếu tỷ suất sinh lời kép trung bình là 8%/năm, tài sản sẽ xấp xỉ nhân đôi sau bao nhiêu năm?", ["4 năm", "9 năm (72 / 8)", "18 năm", "36 năm"], 1, "Quy tắc 72 ước tính thời gian nhân đôi tài sản ≈ `72 / lãi suất (%)` = 9 năm."),
                ("Đa dạng hóa danh mục đầu tư (Diversification) giúp giảm thiểu loại rủi ro nào?", ["Xóa bỏ hoàn toàn mọi biến động thị trường", "Giảm rủi ro phi hệ thống gắn với một doanh nghiệp hay một ngành đơn lẻ", "Đảm bảo lãi cố định 50%/tháng", "Miễn thuế hoàn toàn"], 1, "Phân bổ vốn vào nhiều tài sản/ngành giúp tổn thất ở một mã đơn lẻ không đánh sập toàn bộ danh mục."),
                ("Vì sao theo Ray Dalio, tăng trưởng năng suất lao động mới là yếu tố quyết định mức sống trong dài hạn?", ["Vì in tiền tạo ra của cải thật", "Vì chu kỳ nợ chỉ kéo chi tiêu từ tương lai về hiện tại, còn năng suất mới thực sự tạo thêm hàng hóa và giá trị mới", "Vì lãi suất luôn bằng 0", "Vì không ai vay tiền"], 1, "Tín dụng tạo chu kỳ dao động ngắn hạn, nhưng năng suất và đổi mới mới quyết định đường xu hướng tăng trưởng dài hạn."),
            ],
        },
        "assignment": {
            "title": "Dự án thực hành: Lập Bảng Ngân sách Cá nhân 12 Tháng & Mục tiêu Quỹ Dự phòng",
            "description": "Xây dựng bảng tính thu–chi cá nhân theo quy tắc 50/30/20 và kế hoạch tích lũy quỹ dự phòng 3 tháng.",
            "instructions": (
                "1. Phân loại các khoản chi hiện tại của bạn thành 3 nhóm: Thiết yếu, Mong muốn, Tiết kiệm/Học tập.\n"
                "2. Tính số tiền cần tích lũy cho quỹ dự phòng 3 tháng chi phí thiết yếu và số tháng đạt mục tiêu.\n"
                "3. Nêu 2 thói quen cụ thể giúp tối ưu chi phí mà vẫn đầu tư tốt cho học tập kỹ năng."
            ),
        },
    },

    # ─── 19. ACADEMIC & BUSINESS ENGLISH COMMUNICATION ────────────────────
    {
        "title": "Tiếng Anh Giao tiếp, Thuyết trình Học thuật & Công việc Toàn cầu",
        "category_name": "Ngôn ngữ",
        "price_vnd": 199000,
        "level": "BEGINNER",
        "language": "vi",
        "thumbnail_video": "HAnw168huqA",
        "description": (
            "Rèn luyện năng lực sử dụng tiếng Anh tự tin trong học tập đại học, đọc tài liệu kỹ thuật, phỏng vấn "
            "và thuyết trình bảo vệ đồ án/công việc quốc tế. Kết hợp bài giảng kinh điển từ Stanford GSB, MIT OpenCourseWare "
            "và TED Talks về nghệ thuật truyền đạt mạch lạc."
        ),
        "requirements": "Có trình độ tiếng Anh phổ thông cơ bản (A2 trở lên).",
        "learning_outcomes": [
            "Củng cố nền tảng giao tiếp tiếng Anh thực dụng trong học tập và công việc",
            "Áp dụng cấu trúc phản xạ nói rõ ràng trong phỏng vấn và họp nhóm (Stanford: What – So What – Now What)",
            "Thiết kế và trình bày bài thuyết trình kỹ thuật/bảo vệ đồ án thu hút theo phương pháp của MIT",
        ],
        "tags": ["English", "Communication", "Presentation", "Interview", "Soft Skills"],
        "sections": [
            {
                "title": "Chương 1: Nền tảng Giao tiếp & Lắng nghe Chủ động",
                "description": "Xây dựng phản xạ ngôn ngữ rõ ràng, phát âm dễ nghe và giọng điệu chuyên nghiệp.",
                "lessons": [
                    {
                        "title": "Bài 1: Củng cố Nền tảng Tiếng Anh Giao tiếp Cốt lõi",
                        "description": "Ôn tập cấu trúc câu và tình huống giao tiếp thiết yếu (EnglishClass101).",
                        "video_id": "juKd26qkNAw",
                        "video_duration": 1800,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Nắm chắc các mẫu câu chào hỏi, giới thiệu bản thân, trình bày tiến độ công việc (Daily Standup) và đặt câu hỏi làm rõ yêu cầu bằng tiếng Anh.
- Luyện phát âm trọng âm từ và ngắt nghỉ theo cụm ý (Chunking) thay vì đọc đều từng từ.

## Mẫu câu Standup cho sinh viên CNTT
- *"Yesterday I completed the user search API and fixed the pagination bug."*
- *"Today I'm working on integrating the Superset dashboard and writing unit tests."*
- *"No blockers right now."*

*Nguồn bài giảng video: EnglishClass101 — Learn English Basics (YouTube Embed).*""",
                        "mindmap": "# Bài 1: Nền tảng Giao tiếp\n## Thực dụng CNTT\n- Giới thiệu bản thân\n- Daily Standup & Status\n- Hỏi làm rõ yêu cầu\n## Phát âm rõ ràng\n- Trọng âm & Ngắt nghỉ cụm ý",
                    },
                    {
                        "title": "Bài 2: Nghệ thuật Nói để Người khác Muốn Lắng nghe (HAIL Framework)",
                        "description": "Bài diễn thuyết TED kinh điển của Julian Treasure.",
                        "video_id": "eIho2S0ZahI",
                        "video_duration": 600,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Tránh 7 thói quen xấu phá hỏng giao tiếp (phàn nàn, đổ lỗi, phóng đại, giáo điều...).
- Áp dụng 4 nền tảng **HAIL**: **H**onesty (chân thành, rõ ràng), **A**uthenticity (chân thực), **I**ntegrity (giữ lời) và **L**ove (thiện chí) kết hợp kiểm soát tốc độ nói và âm lượng.

*Nguồn bài giảng video: TED — Julian Treasure (YouTube Embed).*""",
                        "mindmap": "# Bài 2: Nói để được Lắng nghe\n## 4 nền tảng HAIL\n- Honesty & Authenticity\n- Integrity & Love\n## Kỹ thuật giọng nói\n- Tốc độ (Pace)\n- Điểm dừng (Silence)\n- Âm lượng & Nhấn nhá",
                    },
                ],
            },
            {
                "title": "Chương 2: Phản xạ Giao tiếp (Stanford) & Thuyết trình Kỹ thuật (MIT)",
                "description": "Tự tin trả lời phỏng vấn và bảo vệ đồ án trước hội đồng bằng tiếng Anh lẫn tiếng Việt.",
                "lessons": [
                    {
                        "title": "Bài 3: Nghĩ Nhanh, Nói Thông minh — Khung Trả lời Phỏng vấn (Stanford GSB)",
                        "description": "Bài giảng nổi tiếng Think Fast, Talk Smart của GS. Matt Abrahams (Stanford).",
                        "video_id": "HAnw168huqA",
                        "video_duration": 3480,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Kiểm soát lo âu khi bị hỏi bất ngờ trong phỏng vấn hoặc phản biện đồ án.
- Dùng cấu trúc **What – So What – Now What** (Vấn đề/Kết quả là gì? → Tại sao nó quan trọng? → Bước tiếp theo là gì?) để trả lời ngắn gọn, sắc bén và không bị lan man.

*Nguồn bài giảng video: Stanford Graduate School of Business — Think Fast, Talk Smart (YouTube Embed).*""",
                        "mindmap": "# Bài 3: Think Fast, Talk Smart\n## Quản lý lo âu\n- Coi là cuộc trò chuyện\n- Hít thở & Dừng 2 giây\n## Cấu trúc trả lời\n- What (Nội dung)\n- So What (Ý nghĩa)\n- Now What (Hành động)",
                    },
                    {
                        "title": "Bài 4: Nghệ thuật Thuyết trình Học thuật & Bảo vệ Đồ án (MIT OpenCourseWare)",
                        "description": "Bài giảng kinh điển How to Speak của GS. Patrick Winston (MIT) + Quiz cuối khóa.",
                        "video_id": "Unzc731iCUY",
                        "video_duration": 3800,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Mở đầu bằng **Lời hứa trao quyền (Empowerment Promise)**: cho khán giả biết ngay sau 10 phút nghe bạn nói, họ sẽ hiểu/làm được gì mới.
- Áp dụng **Slide tối giản** (ít chữ, hình/sơ đồ rõ, font lớn) và nguyên tắc lặp lại ý cốt lõi (Cycling) giúp hội đồng nhớ trọn đóng góp của đề tài.

*Nguồn bài giảng video: MIT OpenCourseWare — Patrick Winston: How to Speak (YouTube Embed).*""",
                        "mindmap": "# Bài 4: MIT How to Speak\n## Mở bài mạnh mẽ\n- Empowerment Promise\n## Trình bày hiệu quả\n- Slide ít chữ, giàu trực quan\n- Cycling (lặp ý chính)\n- Kết bài đọng lại đóng góp",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra cuối khóa: Tiếng Anh Giao tiếp & Thuyết trình",
            "description": "Đánh giá kỹ năng cấu trúc câu trả lời, giao tiếp công việc và thuyết trình chuẩn Stanford/MIT (đạt >= 70%).",
            "questions": [
                ("Cấu trúc **What – So What – Now What** của GS. Matt Abrahams (Stanford) dùng để làm gì?", ["Học thuộc lòng từ vựng", "Tổ chức câu trả lời ngắn gọn, mạch lạc ngay cả khi bị hỏi bất ngờ trong phỏng vấn hoặc phản biện", "Viết câu lệnh SQL", "Thiết kế màu slide"], 1, "Cấu trúc 3 phần giúp người nghe nắm ngay ý chính, tầm quan trọng và bước tiếp theo."),
                ("Theo GS. Patrick Winston (MIT), cách mở đầu bài thuyết trình/bảo vệ đồ án hiệu quả nhất là gì?", ["Đọc nguyên văn mục lục", "Đưa ra 'Empowerment Promise' — nêu rõ giá trị/kiến thức người nghe sẽ nhận được sau bài nói", "Xin lỗi vì chuẩn bị chưa kỹ", "Đọc 1 trang chữ nhỏ trên slide"], 1, "Mở đầu bằng lời hứa giá trị thu hút sự chú ý của hội đồng ngay trong 30 giây đầu."),
                ("Thiết kế slide thuyết trình kỹ thuật tốt nên tuân thủ nguyên tắc nào?", ["Dán nguyên đoạn báo cáo 200 chữ lên mỗi slide", "Ít chữ, ý cô đọng, ưu tiên sơ đồ/biểu đồ trực quan để người nghe tập trung vào lời giảng", "Dùng 6 loại font khác nhau", "Chữ màu vàng trên nền trắng"], 1, "Slide là công cụ hỗ trợ thị giác, không phải tài liệu đọc thay người thuyết trình."),
                ("Trong khung giao tiếp HAIL của Julian Treasure, chữ **H** đại diện cho điều gì?", ["Humor (Hài hước)", "Honesty (Trung thực, thẳng thắn và rõ ràng)", "Hurry (Nói thật nhanh)", "Habit (Thói quen)"], 1, "HAIL gồm Honesty, Authenticity, Integrity và Love."),
                ("Khi không hiểu rõ câu hỏi phản biện bằng tiếng Anh của nhà tuyển dụng, phản ứng chuyên nghiệp nhất là gì?", ["Im lặng hoàn toàn", "Lịch sự đề nghị làm rõ/diễn giải lại ý câu hỏi (`Could you clarify...?`) rồi trả lời đúng trọng tâm", "Đổi sang chủ đề khác", "Đoán bừa"], 1, "Xác nhận lại câu hỏi thể hiện sự chuyên nghiệp và tránh trả lời lạc đề."),
            ],
        },
        "assignment": {
            "title": "Dự án thực hành: Kịch bản Tự giới thiệu & Trình bày Dự án trong 3 Phút (Song ngữ)",
            "description": "Soạn kịch bản giới thiệu bản thân và trình bày kiến trúc dự án theo khung What – So What – Now What.",
            "instructions": (
                "1. Viết đoạn tự giới thiệu 60 giây bằng tiếng Anh cho vị trí Thực tập sinh CNTT.\n"
                "2. Soạn kịch bản 2 phút trình bày dự án SmartEdu áp dụng Empowerment Promise (MIT) và What–So What–Now What (Stanford).\n"
                "3. Nộp bản kịch bản kèm 3 câu hỏi phản biện giả định và câu trả lời."
            ),
        },
    },

    # ─── 20. LEARNING HOW TO LEARN & PRODUCTIVITY ─────────────────────────
    {
        "title": "Phương pháp Học tập Hiệu quả, Quản lý Thời gian & Tập trung Sâu",
        "category_name": "Kỹ năng mềm",
        "price_vnd": 0,
        "level": "BEGINNER",
        "language": "vi",
        "thumbnail_video": "O96fE1E-rf8",
        "description": (
            "Khóa học miễn phí trang bị kỹ năng 'học cách học' khoa học dựa trên khoa học thần kinh (GS. Barbara Oakley), "
            "kỹ thuật Study Less Study Smart (Marty Lobdell), quản lý sự tập trung (Chris Bailey) và vượt qua trì hoãn "
            "(Tim Urban) — giúp sinh viên duy trì đà học bền bỉ và không bỏ dở khóa học giữa chừng."
        ),
        "requirements": "Dành cho mọi sinh viên muốn cải thiện hiệu suất học tập và quản lý quỹ thời gian tự học.",
        "learning_outcomes": [
            "Áp dụng hai chế độ tư duy Focused & Diffuse cùng Active Recall và Spaced Repetition (Flashcards)",
            "Xây dựng lịch tự học bền vững bằng kỹ thuật Pomodoro và nguyên tắc tập trung sâu (Hyperfocus)",
            "Nhận diện cơ chế trì hoãn và thiết lập hệ thống thói quen hoàn thành mục tiêu học tập",
        ],
        "tags": ["Learning Skills", "Time Management", "Focus", "Productivity", "Soft Skills"],
        "sections": [
            {
                "title": "Chương 1: Khoa học về Cách Não bộ Học & Ghi nhớ Lâu",
                "description": "Thay đổi từ học vẹt thụ động sang học chủ động khoa học.",
                "lessons": [
                    {
                        "title": "Bài 1: Học Cách Học — Tư duy Tập trung (Focused) vs Phân tán (Diffuse)",
                        "description": "Bài giảng TEDx nổi tiếng của GS. Barbara Oakley — Learning how to learn.",
                        "video_id": "O96fE1E-rf8",
                        "video_duration": 1050,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Hiểu cách não bộ luân phiên giữa **Focused Mode** (tập trung giải quyết bài toán cụ thể) và **Diffuse Mode** (thư giãn, đi bộ để kết nối các ý tưởng lớn).
- Biết cách dùng kỹ thuật **Pomodoro (25 phút tập trung – 5 phút nghỉ)** để vượt qua cảm giác khó chịu lúc mới bắt đầu học.

*Nguồn bài giảng video: TEDx Talks — Barbara Oakley: Learning how to learn (YouTube Embed).*""",
                        "mindmap": "# Bài 1: Learning How to Learn\n## 2 Chế độ não bộ\n- Focused Mode (chi tiết)\n- Diffuse Mode (kết nối rộng)\n## Kỹ thuật cốt lõi\n- Pomodoro 25/5\n- Chia nhỏ khối kiến thức (Chunking)",
                    },
                    {
                        "title": "Bài 2: Học Ít hơn nhưng Thông minh hơn — Active Recall & Spaced Repetition",
                        "description": "Bài giảng kinh điển Study Less Study Smart của GS. Marty Lobdell.",
                        "video_id": "IlU-zDU6aQ0",
                        "video_duration": 3600,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Vì sao đọc đi đọc lại và gạch highlight nhiều màu chỉ tạo **ảo giác thành thạo** (Illusion of Competence).
- Áp dụng **Active Recall** (tự đóng sách và nhớ lại, tự làm Quiz/Flashcards trên SmartEdu, giảng lại bằng lời của mình — Feynman Technique) kết hợp **Spaced Repetition** (lặp lại ngắt quãng sau 1 ngày, 3 ngày, 7 ngày).

*Nguồn bài giảng video: Pierce College — Marty Lobdell: Study Less Study Smart (YouTube Embed).*""",
                        "mindmap": "# Bài 2: Study Smart\n## Tránh bẫy học thụ động\n- Ảo giác thành thạo\n## Học chủ động\n- Active Recall (Flashcards/Quiz)\n- Feynman Technique (giảng lại)\n- Spaced Repetition",
                    },
                ],
            },
            {
                "title": "Chương 2: Làm chủ Sự tập trung & Vượt qua Trì hoãn",
                "description": "Bảo vệ sự chú ý trong kỷ nguyên mạng xã hội và hoàn thành mục tiêu đúng hạn.",
                "lessons": [
                    {
                        "title": "Bài 3: Rèn luyện Não bộ Tập trung Sâu trong Thời đại Quá tải Thông tin",
                        "description": "Bài giảng TEDx của Chris Bailey — How to Get Your Brain to Focus.",
                        "video_id": "Hu4Yvq-g7_Y",
                        "video_duration": 960,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Giảm kích thích nhiễu (tắt thông báo điện thoại, gom việc kiểm tra tin nhắn theo khung giờ cố định) để não lấy lại khả năng tập trung liên tục.
- Dành khung giờ năng lượng cao nhất trong ngày cho bài học hoặc bài tập lập trình khó nhất.

*Nguồn bài giảng video: TEDx Talks — Chris Bailey: How to Get Your Brain to Focus (YouTube Embed).*""",
                        "mindmap": "# Bài 3: Tập trung Sâu\n## Quản lý chú ý\n- Giảm kích thích phân tán\n- Single-tasking\n## Năng lượng\n- Làm việc khó lúc tỉnh táo nhất",
                    },
                    {
                        "title": "Bài 4: Hiểu & Vượt qua Thói quen Trì hoãn (Procrastination)",
                        "description": "Bài diễn thuyết TED kinh điển của Tim Urban + Quiz cuối khóa.",
                        "video_id": "arj7oStGLkU",
                        "video_duration": 840,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Nhận diện sự khác biệt giữa việc có hạn chót rõ ràng (deadline đồ án) và mục tiêu dài hạn không có deadline (tự học kỹ năng, rèn tiếng Anh) — nơi sự trì hoãn âm thầm gây hại lớn nhất.
- Tự tạo các cột mốc nhỏ hàng tuần (VD: hoàn thành 2 bài học + 1 bài Quiz mỗi tuần) và duy trì chuỗi học tập (Learning Streak).

*Nguồn bài giảng video: TED — Tim Urban: Inside the Mind of a Master Procrastinator (YouTube Embed).*""",
                        "mindmap": "# Bài 4: Vượt qua Trì hoãn\n## Cơ chế trì hoãn\n- Instant Gratification\n- Mục tiêu không có deadline\n## Giải pháp\n- Chia nhỏ cột mốc hàng tuần\n- Duy trì Learning Streak",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra cuối khóa: Học tập Hiệu quả & Quản lý Thời gian",
            "description": "Đánh giá hiểu biết về Active Recall, Spaced Repetition, Pomodoro và chống trì hoãn (đạt >= 70%).",
            "questions": [
                ("Kỹ thuật nào giúp ghi nhớ lâu và chống lại 'ảo giác thành thạo' hiệu quả nhất?", ["Đọc lại slide 10 lần liên tiếp trong 1 đêm", "Chủ động gợi nhớ (Active Recall qua Flashcards/Quiz/tự giảng lại) kết hợp lặp lại ngắt quãng", "Chỉ tô màu dạ quang toàn bộ giáo trình", "Vừa học vừa mở 5 tab mạng xã hội"], 1, "Active Recall ép não truy xuất thông tin từ trí nhớ, củng cố kết nối thần kinh vượt trội so với đọc thụ động."),
                ("Kỹ thuật Pomodoro tiêu chuẩn chia thời gian học tập như thế nào?", ["Học liên tục 6 tiếng không nghỉ", "25 phút tập trung hoàn toàn không gián đoạn, sau đó nghỉ ngắn 5 phút", "5 phút học, 25 phút lướt mạng", "Chỉ học vào ngày cuối trước kỳ thi"], 1, "Chu kỳ ngắn 25/5 giúp hạ rào cản tâm lý khi bắt đầu và cho não thời gian chuyển sang Diffuse Mode."),
                ("Chế độ tư duy Phân tán (Diffuse Mode) trong mô hình của GS. Barbara Oakley hữu ích nhất khi nào?", ["Khi cần nhập liệu thật nhanh", "Khi bị bế tắc ở một bài toán khó và cần nghỉ ngơi/đi bộ để não kết nối góc nhìn tổng thể mới", "Khi đang thi trắc nghiệm còn 1 phút", "Không bao giờ có ích"], 1, "Tạm rời màn hình giúp Diffuse Mode tạo liên kết mới mà Focused Mode bị đóng khung không thấy."),
                ("Theo Tim Urban, dạng trì hoãn nào nguy hiểm và dễ bị bỏ qua nhất trong cuộc sống và học tập?", ["Trì hoãn việc có deadline gấp ngày mai", "Trì hoãn những mục tiêu quan trọng nhưng KHÔNG có deadline cứng (tự học kỹ năng, sức khỏe, chuẩn bị nghề nghiệp)", "Đi ngủ đúng giờ", "Lập danh sách việc cần làm"], 1, "Không có deadline cứng nghĩa là 'con quái vật hoảng loạn' không xuất hiện, khiến mục tiêu bị kéo dài vô thời hạn."),
                ("Hành động nào giúp bạn thực sự hoàn thành một khóa học trực tuyến thay vì bỏ dở sau 2 video đầu?", ["Mua cùng lúc 20 khóa đang giảm giá", "Đặt lịch cố định hàng tuần phù hợp quỹ thời gian, chia mốc hoàn thành từng chương và làm Quiz kiểm chứng", "Xem tốc độ 3x không ghi chú", "Chỉ lưu vào danh sách yêu thích"], 1, "Mục tiêu vừa sức theo tuần và phản hồi tiến độ rõ ràng giúp duy trì kỷ luật hoàn thành khóa học."),
            ],
        },
        "assignment": {
            "title": "Dự án thực hành: Thiết kế Lịch Tự học 4 Tuần & Bộ Flashcards Active Recall",
            "description": "Xây dựng kế hoạch học 1 kỹ năng CNTT trong 4 tuần (ghi rõ số giờ/tuần, phiên Pomodoro và cột mốc hoàn thành).",
            "instructions": (
                "1. Chọn 1 mục tiêu nghề nghiệp (Frontend / Backend / Data / AI / DevOps) và xác định quỹ giờ/tuần thực tế.\n"
                "2. Lập lịch học chi tiết 4 tuần có rõ các khối Pomodoro và lịch ôn Spaced Repetition.\n"
                "3. Tạo 10 câu hỏi Active Recall tự kiểm tra cho chủ đề bạn đang học."
            ),
        },
    },
]
