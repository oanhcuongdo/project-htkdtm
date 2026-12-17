"""Seed 10 complete, real IT courses with verified embeddable YouTube lectures,
detailed Vietnamese Markdown study guides, pre-built Mindmaps, graded Quizzes (passing >= 70),
and practical Assignments.

All video lectures are embedded directly from official open/educational YouTube channels
(Harvard CS50, freeCodeCamp.org, TechWorld with Nana, 3Blue1Brown, Andrej Karpathy,
Keith Galli, JSConf, Scalable Scripts, JavaScript Mastery) in compliance with YouTube Embed Terms.

Usage (inside Docker api container):
    python scripts/seed_real_courses.py --replace-stubs
"""

from __future__ import annotations

import argparse
import asyncio
import sys
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import delete, func, select

# Ensure app package is importable when executed as script
BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.database import async_session_factory  # noqa: E402
from app.models.category import Category  # noqa: E402
from app.models.course import Course  # noqa: E402
from app.models.course_content import Answer, Assignment, Lesson, Question, Quiz, Section  # noqa: E402
from app.models.enrollment import Enrollment  # noqa: E402
from app.models.user import User  # noqa: E402
from scripts.seed_real_courses_batch3 import BATCH3_REAL_COURSES  # noqa: E402
from scripts.seed_real_courses_extra import EXTRA_REAL_COURSES  # noqa: E402


def yt_embed(video_id: str) -> str:
    return f"https://www.youtube.com/embed/{video_id}?rel=0"


def yt_thumb(video_id: str) -> str:
    return f"https://img.youtube.com/vi/{video_id}/hqdefault.jpg"


REAL_COURSES: list[dict[str, Any]] = [
    # ─── 1. HARVARD CS50P PYTHON ──────────────────────────────────────────
    {
        "title": "Lập trình Python từ con số 0 đến thực chiến (Harvard CS50P)",
        "category_name": "Lập trình",
        "price_vnd": 0,
        "level": "BEGINNER",
        "language": "vi",
        "thumbnail_video": "JP7ITIXGpHk",
        "description": (
            "Khóa học nhập môn lập trình Python theo chuẩn giáo trình Harvard CS50P. "
            "Học viên nắm vững tư duy lập trình qua 5 bài giảng video chính thức từ ĐH Harvard kết hợp tài liệu "
            "hướng dẫn tiếng Việt chi tiết: Biến & Hàm, Xử lý ngoại lệ, Thư viện chuẩn, Unit Testing với pytest "
            "và Lập trình Hướng đối tượng (OOP). Hoàn thành khóa học với bài Quiz đánh giá và dự án thực hành."
        ),
        "requirements": "Không yêu cầu kiến thức lập trình trước. Chỉ cần máy tính có cài Python 3.10+ và VS Code.",
        "learning_outcomes": [
            "Viết chương trình Python sạch, tách hàm hợp lý và xử lý lỗi an toàn với try/except",
            "Sử dụng thành thạo thư viện chuẩn (sys, random, statistics, json) và quản lý gói bằng pip",
            "Viết kiểm thử đơn vị (Unit Test) tự động bằng pytest cho hàm và module",
            "Thiết kế lớp, thuộc tính, đóng gói và kế thừa theo tư duy Lập trình Hướng đối tượng (OOP)",
        ],
        "tags": ["Python", "Lập trình cơ bản", "OOP", "Pytest", "CS50P"],
        "sections": [
            {
                "title": "Chương 1: Nền tảng Python — Hàm, Biến & Xử lý Ngoại lệ",
                "description": "Làm quen cú pháp Python chuẩn mực, kiểu dữ liệu, hàm và cách viết code chịu lỗi.",
                "lessons": [
                    {
                        "title": "Bài 1: Hàm, Biến, Kiểu dữ liệu & Chuỗi trong Python",
                        "description": "Bài giảng Harvard CS50P Lecture 0 — Functions & Variables cùng hướng dẫn thực hành.",
                        "video_id": "JP7ITIXGpHk",
                        "video_duration": 6300,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Hiểu cách khai báo biến, nhận dữ liệu người dùng bằng `input()` và xuất dữ liệu bằng `print()` với f-string.
- Làm chủ các kiểu dữ liệu cơ bản: `str`, `int`, `float`, `bool` và chuyển đổi kiểu an toàn.
- Biết cách định nghĩa hàm `def` có tham số, giá trị mặc định và giá trị trả về `return`.

## Kiến thức cốt lõi
Trong Python, mọi dữ liệu đều là đối tượng có kiểu rõ ràng. Khi nhận dữ liệu từ bàn phím, `input()` luôn trả về chuỗi `str`, nên cần ép kiểu sang `int` hoặc `float` trước khi tính toán.

```python
def calculate_gpa(scores: list[float]) -> float:
    \"\"\"Tính điểm trung bình tích lũy làm tròn 2 chữ số.\"\"\"
    if not scores:
        return 0.0
    return round(sum(scores) / len(scores), 2)

name = input("Nhập họ tên sinh viên: ").strip().title()
gpa = calculate_gpa([8.5, 9.0, 7.8])
print(f"Xin chào {name}, GPA hiện tại của bạn là {gpa:.2f}")
```

## Lưu ý lỗi thường gặp
- Quên gọi `.strip()` khiến chuỗi đầu vào bị thừa khoảng trắng đầu/cuối.
- Cộng trực tiếp `str` với `int` gây `TypeError` thay vì dùng f-string hoặc ép kiểu.

## Thực hành nhanh
1. Viết hàm `vnd_to_usd(amount_vnd: int, rate: float = 25000.0) -> float` quy đổi tiền tệ.
2. Viết hàm `normalize_name(raw: str) -> str` loại khoảng trắng thừa và viết hoa chữ cái đầu mỗi từ.

*Nguồn bài giảng video: Harvard CS50 — CS50P Lecture 0 (CC BY-NC-SA 4.0 / YouTube Embed).*""",
                        "mindmap": "# Bài 1: Hàm & Biến Python\n## Kiểu dữ liệu\n- str (chuỗi, f-string)\n- int & float\n- bool\n## Hàm (def)\n- Tham số & mặc định\n- Giá trị trả về return\n- Phạm vi biến (Scope)\n## Thao tác chuỗi\n- strip()\n- title() / lower()\n- split()",
                    },
                    {
                        "title": "Bài 2: Kiểm soát luồng & Xử lý Ngoại lệ (Exceptions)",
                        "description": "Bài giảng Harvard CS50P Lecture 3 — Exceptions: try, except, else, raise.",
                        "video_id": "LW7g1169v7w",
                        "video_duration": 3600,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Phân biệt lỗi cú pháp (`SyntaxError`) với lỗi thực thi (`ValueError`, `ZeroDivisionError`, `KeyError`).
- Sử dụng khối `try / except / else / finally` để chương trình không bị sập khi người dùng nhập sai.
- Tự chủ động phát sinh ngoại lệ với `raise` khi kiểm tra ràng buộc nghiệp vụ.

## Kiến thức cốt lõi
Không bao giờ dùng `except:` trần (bare except) vì nó che giấu cả lỗi lập trình lẫn tín hiệu dừng `KeyboardInterrupt`. Luôn bắt đúng loại ngoại lệ cụ thể.

```python
def read_positive_int(prompt: str) -> int:
    while True:
        try:
            value = int(input(prompt))
            if value <= 0:
                raise ValueError("Giá trị phải lớn hơn 0")
        except ValueError as err:
            print(f"Dữ liệu không hợp lệ: {err}. Vui lòng nhập lại!")
        else:
            return value
```

## Thực hành nhanh
- Viết hàm chia hai số `safe_divide(a: float, b: float) -> float | None` bắt `ZeroDivisionError` và trả về `None` kèm thông báo rõ ràng.

*Nguồn bài giảng video: Harvard CS50 — CS50P Lecture 3 (CC BY-NC-SA 4.0 / YouTube Embed).*""",
                        "mindmap": "# Bài 2: Xử lý Ngoại lệ\n## Phân loại lỗi\n- SyntaxError\n- Runtime: ValueError, TypeError, ZeroDivisionError\n## Cấu trúc chuẩn\n- try (mã có thể lỗi)\n- except CụThể (xử lý)\n- else (chạy khi không lỗi)\n- finally (dọn dẹp tài nguyên)",
                    },
                ],
            },
            {
                "title": "Chương 2: Thư viện, Kiểm thử tự động (Pytest) & OOP",
                "description": "Tổ chức dự án thực tế bằng module, viết unit test và thiết kế lớp hướng đối tượng.",
                "lessons": [
                    {
                        "title": "Bài 3: Module, Thư viện chuẩn & Quản lý gói với pip",
                        "description": "Bài giảng Harvard CS50P Lecture 4 — Libraries, API calls & custom packages.",
                        "video_id": "MztLZWibctI",
                        "video_duration": 4900,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Biết cách `import` module chuẩn (`random`, `statistics`, `sys`, `json`) và cài đặt thư viện ngoài qua `pip`.
- Biết cách tách mã nguồn thành nhiều file `.py` và dùng `if __name__ == "__main__":`.
- Biết gọi REST API đơn giản bằng `requests` / `httpx` và phân tích JSON trả về.

## Kiến thức cốt lõi
```python
import statistics

scores = [75, 82, 90, 68, 88]
print("Điểm trung bình:", statistics.mean(scores))
print("Trung vị:", statistics.median(scores))
```

## Thực hành nhanh
- Tạo file `utils.py` chứa hàm `is_passing(score: float) -> bool` (ngưỡng >= 70) và import sang `main.py` để sử dụng.

*Nguồn bài giảng video: Harvard CS50 — CS50P Lecture 4 (CC BY-NC-SA 4.0 / YouTube Embed).*""",
                        "mindmap": "# Bài 3: Thư viện & Module\n## Standard Library\n- random, statistics\n- sys.argv\n- json, pathlib\n## Third-party (PyPI)\n- pip install\n- requirements.txt\n## Cấu trúc dự án\n- Tách module .py\n- if __name__ == '__main__'",
                    },
                    {
                        "title": "Bài 4: Viết Unit Test tự động với Pytest",
                        "description": "Bài giảng Harvard CS50P Lecture 5 — Unit Tests giúp phát hiện lỗi sớm trước khi deploy.",
                        "video_id": "tIrcxwLqzjQ",
                        "video_duration": 3900,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Hiểu vai trò của kiểm thử đơn vị (Unit Testing) trong quy trình phát triển phần mềm hiện đại và CI/CD.
- Viết hàm test với `assert`, `pytest.raises(...)` và tổ chức thư mục `tests/`.
- Biết kiểm thử cả trường hợp bình thường (happy path) lẫn giá trị biên (edge cases: 0, âm, rỗng).

## Kiến thức cốt lõi
```python
import pytest

def calc_discount(price: int, percent: int) -> int:
    if not (0 <= percent <= 100):
        raise ValueError("Phần trăm giảm giá phải từ 0 đến 100")
    return round(price * (100 - percent) / 100)

def test_calc_discount_valid():
    assert calc_discount(200_000, 10) == 180_000
    assert calc_discount(200_000, 0) == 200_000

def test_calc_discount_invalid():
    with pytest.raises(ValueError):
        calc_discount(200_000, 150)
```

*Nguồn bài giảng video: Harvard CS50 — CS50P Lecture 5 (CC BY-NC-SA 4.0 / YouTube Embed).*""",
                        "mindmap": "# Bài 4: Unit Test với Pytest\n## Nguyên tắc\n- Cô lập từng hàm\n- Happy path & Edge cases\n## Công cụ Pytest\n- assert kết quả\n- pytest.raises(Error)\n- Chạy tự động trong CI/CD",
                    },
                    {
                        "title": "Bài 5: Lập trình Hướng đối tượng (OOP) & Kiểm tra cuối khóa",
                        "description": "Bài giảng Harvard CS50P Lecture 8 — Classes, Properties, Inheritance & Final Assessment.",
                        "video_id": "e4fwY9ZsxPw",
                        "video_duration": 7800,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Thiết kế `class` với hàm khởi tạo `__init__`, phương thức biểu diễn `__str__` và `@property` kiểm tra hợp lệ dữ liệu.
- Hiểu đóng gói (Encapsulation), kế thừa (Inheritance) và nạp chồng toán tử (`__add__`).
- Hoàn thành bài Quiz cuối khóa (yêu cầu đạt từ **70/100** trở lên) và bài tập dự án nhỏ.

## Kiến thức cốt lõi
```python
class CourseItem:
    def __init__(self, title: str, price_vnd: int):
        self.title = title
        self.price_vnd = price_vnd

    @property
    def price_vnd(self) -> int:
        return self._price_vnd

    @price_vnd.setter
    def price_vnd(self, value: int) -> None:
        if value < 0:
            raise ValueError("Học phí không được âm")
        self._price_vnd = value

    def __str__(self) -> str:
        return f"{self.title} ({self.price_vnd:,}đ)"
```

*Nguồn bài giảng video: Harvard CS50 — CS50P Lecture 8 (CC BY-NC-SA 4.0 / YouTube Embed).*""",
                        "mindmap": "# Bài 5: OOP trong Python\n## Thành phần Class\n- __init__ & __str__\n- Instance vs Class method\n## Đóng gói & Ràng buộc\n- @property getter/setter\n## Kế thừa\n- super().__init__()\n- Đa hình (Polymorphism)",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra cuối khóa: Python Cơ bản đến OOP (CS50P)",
            "description": "Đánh giá kiến thức tổng hợp về hàm, ngoại lệ, thư viện, pytest và OOP. Đạt >= 70% để hoàn thành khóa.",
            "questions": [
                ("Hàm `input()` trong Python luôn trả về kiểu dữ liệu nào?", ["int", "str", "float", "bool"], 1, "`input()` luôn trả về chuỗi `str`, cần ép kiểu khi tính toán số."),
                ("Trong khối `try / except / else`, nhánh `else` được thực thi khi nào?", ["Luôn chạy bất kể có lỗi hay không", "Chỉ chạy khi khối `try` phát sinh lỗi", "Chỉ chạy khi khối `try` KHÔNG phát sinh lỗi", "Chỉ chạy khi có `raise`"], 2, "Nhánh `else` chạy khi `try` hoàn tất thành công không có ngoại lệ."),
                ("Để kiểm tra một hàm có ném ra `ValueError` trong pytest, ta dùng cú pháp nào?", ["assert ValueError", "with pytest.raises(ValueError):", "pytest.expect_error(ValueError)", "try ValueError"], 1, "`with pytest.raises(ValueError):` là cách chuẩn của pytest."),
                ("Mục đích chính của decorator `@property` kết hợp setter trong Python OOP là gì?", ["Tăng tốc độ CPU", "Kiểm soát xác thực dữ liệu khi đọc/ghi thuộc tính", "Tự động lưu xuống SQL", "Chuyển class thành dictionary"], 1, "`@property` giúp đóng gói và validate giá trị khi gán thuộc tính."),
                ("Đoạn `if __name__ == '__main__':` dùng để làm gì?", ["Khai báo hàm main bắt buộc như Java", "Chỉ chạy mã bên trong khi file được thực thi trực tiếp, không chạy khi bị import", "Tự động cài thư viện pip", "Tạo đa luồng"], 1, "Khi file bị import, `__name__` mang tên module thay vì `'__main__'`."),
            ],
        },
        "assignment": {
            "title": "Dự án thực hành: Quản lý danh sách Khóa học bằng Python OOP & Pytest",
            "description": "Xây dựng ứng dụng CLI nhỏ quản lý khóa học bằng Python OOP kèm tối thiểu 5 unit test pytest.",
            "instructions": (
                "1. Tạo class `Course` (title, level, price_vnd) có `@property` chặn giá âm.\n"
                "2. Tạo class `Catalog` hỗ trợ thêm khóa, lọc theo cấp độ và lưu/đọc JSON.\n"
                "3. Viết ít nhất 5 test case bằng `pytest` kiểm tra đủ happy path và edge case.\n"
                "4. Nộp link GitHub repo hoặc file `.py` kèm ảnh chụp kết quả `pytest` xanh."
            ),
        },
    },

    # ─── 2. HARVARD CS50 SQL & POSTGRESQL ─────────────────────────────────
    {
        "title": "Cơ sở dữ liệu Quan hệ & SQL Thực chiến với PostgreSQL (Harvard CS50 SQL)",
        "category_name": "Lập trình",
        "price_vnd": 249000,
        "level": "BEGINNER",
        "language": "vi",
        "thumbnail_video": "qw--VYLpxG4",
        "description": (
            "Khóa học SQL từ nền tảng đến PostgreSQL thực chiến dựa trên Harvard CS50 SQL và freeCodeCamp. "
            "Học viên thành thạo truy vấn SELECT/JOIN/GROUP BY, thiết kế lược đồ chuẩn hóa, Transaction an toàn, "
            "SQL Views phục vụ BI và kỹ thuật đánh chỉ mục (Index) trên PostgreSQL."
        ),
        "requirements": "Biết thao tác máy tính cơ bản. Không yêu cầu kinh nghiệm lập trình hay SQL trước đó.",
        "learning_outcomes": [
            "Viết thành thạo truy vấn SELECT, WHERE, JOIN, Subquery, CTE và Window Functions",
            "Thiết kế lược đồ CSDL quan hệ đúng chuẩn 3NF với khóa chính, khóa ngoại và ràng buộc toàn vẹn",
            "Sử dụng Transaction, Views và Index để bảo vệ dữ liệu và tăng tốc truy vấn trên PostgreSQL",
        ],
        "tags": ["SQL", "PostgreSQL", "Database Design", "CS50 SQL", "Data Analytics"],
        "sections": [
            {
                "title": "Chương 1: Truy vấn dữ liệu & Quan hệ giữa các bảng",
                "description": "Nắm chắc tư duy truy vấn tập hợp, lọc, gom nhóm và nối bảng chính xác.",
                "lessons": [
                    {
                        "title": "Bài 1: Nền tảng SQL — SELECT, Filtering, Aggregation & JOIN",
                        "description": "Tổng quan SQL đầy đủ cho người mới bắt đầu từ freeCodeCamp.",
                        "video_id": "HXV3zeQKqGY",
                        "video_duration": 15600,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Hiểu mô hình bảng quan hệ (Table, Row, Column, Primary Key).
- Phân biệt rõ thứ tự thực thi SQL: `FROM` → `WHERE` → `GROUP BY` → `HAVING` → `SELECT` → `ORDER BY` → `LIMIT`.
- Sử dụng thành thạo `COUNT`, `SUM`, `AVG`, `MIN`, `MAX` kèm `GROUP BY`.

## Kiến thức cốt lõi
```sql
SELECT
    c.level,
    COUNT(*) AS total_courses,
    ROUND(AVG(c.price_vnd), 0) AS avg_price
FROM courses c
WHERE c.status = 'published'
GROUP BY c.level
HAVING COUNT(*) >= 2
ORDER BY avg_price DESC;
```

## Lưu ý hay gặp
- Không dùng `= NULL` để kiểm tra giá trị rỗng; luôn dùng `IS NULL` hoặc `IS NOT NULL`.
- `WHERE` lọc **trước** khi gom nhóm, còn `HAVING` lọc **sau** khi đã `GROUP BY`.

*Nguồn bài giảng video: freeCodeCamp.org — SQL Full Database Course (YouTube Embed).*""",
                        "mindmap": "# Bài 1: Nền tảng SQL\n## Thứ tự thực thi\n- FROM / JOIN\n- WHERE (lọc dòng)\n- GROUP BY / HAVING\n- SELECT / ORDER BY / LIMIT\n## Hàm tổng hợp\n- COUNT, SUM, AVG\n- MIN, MAX",
                    },
                    {
                        "title": "Bài 2: Liên kết đa bảng — Foreign Keys, JOIN & Subqueries",
                        "description": "Bài giảng Harvard CS50 SQL Lecture 1 — Relating.",
                        "video_id": "_2t18Hy9Z0Y",
                        "video_duration": 6200,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Hiểu rõ quan hệ 1–1, 1–N và N–N (thông qua bảng trung gian / junction table).
- Phân biệt `INNER JOIN`, `LEFT JOIN` và tránh lỗi nhân đôi bản ghi (fan-trap) khi nối nhiều bảng 1–N.
- Biết sử dụng `IN`, `EXISTS` và Subquery tương quan.

## Kiến thức cốt lõi
```sql
SELECT u.full_name, COUNT(e.id) AS enrolled_courses
FROM users u
LEFT JOIN enrollments e ON e.user_id = u.id AND e.status = 'active'
WHERE u.role = 'student'
GROUP BY u.id, u.full_name
ORDER BY enrolled_courses DESC;
```

*Nguồn bài giảng video: Harvard CS50 — CS50 SQL Lecture 1 (CC BY-NC-SA 4.0 / YouTube Embed).*""",
                        "mindmap": "# Bài 2: Liên kết đa bảng\n## Quan hệ\n- 1-1, 1-N, N-N\n## Phép nối JOIN\n- INNER JOIN\n- LEFT JOIN\n- Tránh Fan-trap\n## Subquery\n- IN / NOT IN\n- EXISTS",
                    },
                ],
            },
            {
                "title": "Chương 2: Thiết kế Schema, Views & PostgreSQL Thực chiến",
                "description": "Thiết kế CSDL thực tế, tạo Views phân tích BI và tối ưu hiệu năng PostgreSQL.",
                "lessons": [
                    {
                        "title": "Bài 3: Thiết kế Lược đồ (Schema Design), Ràng buộc & Chuẩn hóa",
                        "description": "Bài giảng Harvard CS50 SQL Lecture 2 — Designing.",
                        "video_id": "QzRW6bfv3Fo",
                        "video_duration": 5900,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Thiết kế bảng từ sơ đồ thực thể liên kết (ERD) sang lệnh `CREATE TABLE`.
- Áp dụng ràng buộc `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `CHECK`, `NOT NULL` để giữ toàn vẹn dữ liệu ngay ở tầng DB.

## Kiến thức cốt lõi
```sql
CREATE TABLE enrollments (
    id UUID PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    course_id UUID NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    status VARCHAR(32) NOT NULL CHECK (status IN ('pending', 'active', 'cancelled')),
    UNIQUE (user_id, course_id)
);
```

*Nguồn bài giảng video: Harvard CS50 — CS50 SQL Lecture 2 (CC BY-NC-SA 4.0 / YouTube Embed).*""",
                        "mindmap": "# Bài 3: Thiết kế Schema\n## Ràng buộc toàn vẹn\n- PRIMARY KEY & FOREIGN KEY\n- UNIQUE & CHECK\n- NOT NULL\n## Chuẩn hóa\n- 1NF, 2NF, 3NF\n- Giảm dư thừa dữ liệu",
                    },
                    {
                        "title": "Bài 4: Ghi dữ liệu an toàn (Transactions) & SQL Views cho BI",
                        "description": "Bài giảng Harvard CS50 SQL Lecture 3 & 4 — Writing & Viewing.",
                        "video_id": "jZwGVuA8PMI",
                        "video_duration": 5400,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Hiểu tính chất ACID của Transaction (`BEGIN`, `COMMIT`, `ROLLBACK`) khi xử lý đơn hàng thanh toán.
- Tạo `VIEW` để đóng gói logic tính KPI (doanh thu ròng, tỷ lệ hoàn thành) và cấp quyền chỉ đọc (`SELECT`) cho công cụ BI như Apache Superset.

## Kiến thức cốt lõi
```sql
CREATE OR REPLACE VIEW analytics.v_course_revenue AS
SELECT
    course_key,
    SUM(CASE WHEN tx_type = 'payment' THEN amount_minor ELSE 0 END) AS gross_vnd,
    SUM(CASE WHEN tx_type = 'refund' THEN amount_minor ELSE 0 END) AS refund_vnd,
    SUM(CASE WHEN tx_type = 'payment' THEN amount_minor ELSE -amount_minor END) AS net_vnd
FROM analytics.fact_cash_transaction
GROUP BY course_key;
```

*Nguồn bài giảng video: Harvard CS50 — CS50 SQL Lecture 4 (CC BY-NC-SA 4.0 / YouTube Embed).*""",
                        "mindmap": "# Bài 4: Transactions & Views\n## ACID Transaction\n- BEGIN / COMMIT / ROLLBACK\n- SELECT ... FOR UPDATE\n## SQL Views\n- Trừu tượng hóa KPI\n- Bảo mật quyền chỉ đọc BI",
                    },
                    {
                        "title": "Bài 5: PostgreSQL Thực chiến — CTE, Window Functions & Index",
                        "description": "Khóa thực hành PostgreSQL từ freeCodeCamp + Kiểm tra cuối khóa.",
                        "video_id": "qw--VYLpxG4",
                        "video_duration": 15400,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Viết truy vấn phân tích phức tạp bằng Common Table Expressions (`WITH ... AS`) và Window Functions (`ROW_NUMBER()`, `RANK()`, `SUM() OVER`).
- Phân tích kế hoạch thực thi bằng `EXPLAIN ANALYZE` và tạo `B-Tree Index` hợp lý.

## Kiến thức cốt lõi
```sql
WITH ranked_courses AS (
    SELECT
        category_id,
        title,
        price_vnd,
        ROW_NUMBER() OVER (PARTITION BY category_id ORDER BY price_vnd DESC) AS rn
    FROM courses
)
SELECT * FROM ranked_courses WHERE rn <= 3;
```

*Nguồn bài giảng video: freeCodeCamp.org — Learn PostgreSQL Full Course (YouTube Embed).*""",
                        "mindmap": "# Bài 5: PostgreSQL Thực chiến\n## CTE (WITH)\n- Tách nhỏ truy vấn\n## Window Functions\n- ROW_NUMBER(), RANK()\n- PARTITION BY\n## Tối ưu hóa\n- EXPLAIN ANALYZE\n- B-Tree Index",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra cuối khóa: SQL & PostgreSQL",
            "description": "Kiểm tra khả năng viết truy vấn, JOIN, thiết kế bảng, Views và tối ưu PostgreSQL (đạt >= 70%).",
            "questions": [
                ("Mệnh đề nào dùng để lọc kết quả SAU KHI đã thực hiện `GROUP BY`?", ["WHERE", "HAVING", "ORDER BY", "DISTINCT"], 1, "`HAVING` lọc trên các nhóm đã được tổng hợp bởi `GROUP BY`."),
                ("Để lấy TẤT CẢ học viên kể cả người chưa ghi danh khóa nào, ta dùng loại JOIN nào?", ["INNER JOIN", "LEFT JOIN", "CROSS JOIN", "NATURAL JOIN"], 1, "`LEFT JOIN` giữ nguyên mọi dòng từ bảng bên trái (`users`) ngay cả khi bảng phải không có bản ghi khớp."),
                ("Ràng buộc `UNIQUE (user_id, course_id)` trên bảng `enrollments` giúp ngăn chặn lỗi nào?", ["Mật khẩu yếu", "Một học viên bị ghi danh trùng 2 lần vào cùng một khóa học", "Khóa học không có tên", "Tốc độ đọc chậm"], 1, "Unique constraint đảm bảo tính duy nhất của cặp `(user_id, course_id)` ở tầng CSDL."),
                ("Ưu điểm lớn nhất của SQL View đối với hệ thống BI (Superset) là gì?", ["Thay thế hoàn toàn bảng Fact", "Đóng gói sẵn công thức KPI và giới hạn quyền chỉ đọc tách khỏi PII", "Tự động tăng RAM server", "Không cần SQL nữa"], 1, "View giúp chuẩn hóa định nghĩa KPI và phân quyền `SELECT` an toàn cho công cụ BI."),
                ("Khác biệt cốt lõi giữa `ROW_NUMBER() OVER (PARTITION BY ...)` và `GROUP BY` là gì?", ["Window function không gộp làm mất số dòng gốc", "Window function chỉ chạy trên SQLite", "GROUP BY không dùng được với SUM", "Không có khác biệt"], 0, "Window function tính giá trị xếp hạng/tổng lũy kế trong từng phân vùng mà vẫn giữ nguyên từng dòng chi tiết."),
            ],
        },
        "assignment": {
            "title": "Bài tập thực hành: Thiết kế CSDL & Viết 5 Truy vấn Phân tích trên PostgreSQL",
            "description": "Thiết kế lược đồ bán khóa học gồm 4 bảng và viết 5 truy vấn phân tích doanh thu + tỷ lệ hoàn thành.",
            "instructions": (
                "1. Viết DDL tạo 4 bảng `users`, `courses`, `orders`, `order_items` có đủ khóa ngoại và `CHECK`.\n"
                "2. Nạp tối thiểu 10 dòng dữ liệu mẫu.\n"
                "3. Viết truy vấn tính Top 3 khóa học doanh thu cao nhất mỗi danh mục bằng `ROW_NUMBER()`.\n"
                "4. Tạo 1 SQL View tổng hợp doanh thu theo tháng và kiểm tra bằng `EXPLAIN ANALYZE`."
            ),
        },
    },

    # ─── 3. FRONTEND HTML5, CSS3 & JAVASCRIPT ─────────────────────────────
    {
        "title": "Lập trình Web Frontend Căn bản: HTML5, CSS3, Tailwind & JavaScript",
        "category_name": "Lập trình",
        "price_vnd": 199000,
        "level": "BEGINNER",
        "language": "vi",
        "thumbnail_video": "jS4aFq5-91M",
        "description": (
            "Lộ trình nền tảng toàn diện dành cho người mới muốn trở thành Frontend Developer. "
            "Học trọn bộ từ Semantic HTML5, CSS3 Flexbox/Grid, Tailwind CSS đến JavaScript ES6+, DOM Manipulation "
            "và cơ chế Event Loop bất đồng bộ thông qua các bài giảng thực chiến hàng đầu thế giới."
        ),
        "requirements": "Chưa cần biết lập trình. Cài sẵn trình duyệt Chrome và VS Code.",
        "learning_outcomes": [
            "Xây dựng cấu trúc trang web chuẩn Semantic HTML5, SEO và Accessibility",
            "Làm chủ bố cục Responsive với CSS Flexbox, CSS Grid và Tailwind CSS",
            "Viết JavaScript hiện đại (ES6+, Array methods, Fetch API, Async/Await) và xử lý sự kiện DOM",
        ],
        "tags": ["HTML", "CSS", "Tailwind CSS", "JavaScript", "Frontend"],
        "sections": [
            {
                "title": "Chương 1: HTML5 Chuẩn Semantic, CSS3 & Tailwind CSS",
                "description": "Xây dựng giao diện đẹp, tương thích đa màn hình (Mobile, Tablet, Desktop).",
                "lessons": [
                    {
                        "title": "Bài 1: Semantic HTML5 & Xây dựng Biểu mẫu (Forms) Chuẩn A11y",
                        "description": "Khóa học HTML5 đầy đủ cho người mới từ freeCodeCamp.",
                        "video_id": "kUMe1FH4CHE",
                        "video_duration": 14400,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Sử dụng đúng các thẻ ngữ nghĩa (`<header>`, `<nav>`, `<main>`, `<article>`, `<section>`, `<footer>`) thay vì lạm dụng `<div>`.
- Thiết kế biểu mẫu `<form>` có `<label for="...">` gắn chặt với `id` của input để hỗ trợ bàn phím và trình đọc màn hình.

## Kiến thức cốt lõi
```html
<main>
  <article>
    <h1>Lộ trình Frontend 2026</h1>
    <form aria-label="Đăng ký nhận tài liệu">
      <label for="email">Email sinh viên</label>
      <input id="email" name="email" type="email" required />
      <button type="submit">Đăng ký</button>
    </form>
  </article>
</main>
```

*Nguồn bài giảng video: freeCodeCamp.org — Learn HTML Full Tutorial (YouTube Embed).*""",
                        "mindmap": "# Bài 1: Semantic HTML5\n## Cấu trúc trang\n- header / nav / main\n- section / article / footer\n## Accessibility\n- label for + id\n- alt cho ảnh\n- Thứ tự h1 -> h3",
                    },
                    {
                        "title": "Bài 2: CSS3 Box Model, Flexbox, Grid & Responsive Design",
                        "description": "Khóa CSS toàn diện từ cơ bản đến Responsive Layout (freeCodeCamp).",
                        "video_id": "OXGznpKZ_sA",
                        "video_duration": 39600,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Hiểu rõ `box-sizing: border-box` giúp tính kích thước phần tử chính xác bao gồm padding và border.
- Khi nào dùng **Flexbox** (bố cục 1 chiều: thanh nav, căn giữa nút) và khi nào dùng **CSS Grid** (lưới thẻ khóa học 2 chiều).
- Sử dụng `@media` query theo tư duy Mobile-First.

## Kiến thức cốt lõi
```css
.course-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 1.5rem;
}
```

*Nguồn bài giảng video: freeCodeCamp.org — CSS Full Course (YouTube Embed).*""",
                        "mindmap": "# Bài 2: CSS3 & Responsive\n## Box Model\n- box-sizing: border-box\n## Layout hiện đại\n- Flexbox (1 chiều)\n- CSS Grid (2 chiều)\n## Responsive\n- Mobile-First\n- @media breakpoints",
                    },
                    {
                        "title": "Bài 3: Thiết kế UI tốc độ cao với Tailwind CSS",
                        "description": "Khóa học Tailwind CSS thực chiến từ freeCodeCamp.",
                        "video_id": "ft30zcMlFao",
                        "video_duration": 12600,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Hiểu triết lý Utility-First của Tailwind CSS và cách xây dựng hệ thống màu/spacing nhất quán.
- Áp dụng responsive prefix (`sm:`, `md:`, `lg:`), trạng thái (`hover:`, `focus-visible:`) và chế độ tối (`dark:`).

## Kiến thức cốt lõi
```html
<button class="rounded-xl bg-fuchsia-600 px-4 py-2 text-sm font-semibold text-white hover:bg-fuchsia-700 focus-visible:ring-2">
  Bắt đầu học ngay
</button>
```

*Nguồn bài giảng video: freeCodeCamp.org — Learn Tailwind CSS (YouTube Embed).*""",
                        "mindmap": "# Bài 3: Tailwind CSS\n## Utility-First\n- Spacing & Typography\n- Flex & Grid classes\n## Responsive & State\n- sm / md / lg\n- hover / focus-visible / dark",
                    },
                ],
            },
            {
                "title": "Chương 2: JavaScript ES6+, DOM & Cơ chế Bất đồng bộ",
                "description": "Biến trang web tĩnh thành ứng dụng tương tác và gọi API dữ liệu thực.",
                "lessons": [
                    {
                        "title": "Bài 4: JavaScript Hiện đại — ES6+, Array Methods & DOM",
                        "description": "Khóa học JavaScript lập trình thực chiến (freeCodeCamp).",
                        "video_id": "jS4aFq5-91M",
                        "video_duration": 27000,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Phân biệt `const` và `let`, hiểu Arrow Functions, Destructuring và Spread Operator.
- Thành thạo `map`, `filter`, `reduce` để xử lý danh sách khóa học từ JSON API.
- Thao tác DOM và lắng nghe sự kiện (`addEventListener`) an toàn.

## Kiến thức cốt lõi
```javascript
const courses = [
  { title: 'Python CS50P', price: 0 },
  { title: 'SQL PostgreSQL', price: 249000 },
  { title: 'Next.js Fullstack', price: 399000 },
];

const affordable = courses
  .filter((c) => c.price <= 300000)
  .map((c) => `${c.title}: ${c.price.toLocaleString('vi-VN')}đ`);
```

*Nguồn bài giảng video: freeCodeCamp.org — JavaScript Programming Full Course (YouTube Embed).*""",
                        "mindmap": "# Bài 4: JavaScript ES6+\n## Cú pháp hiện đại\n- const / let\n- Arrow functions & Destructuring\n## Xử lý mảng\n- map / filter / reduce\n## DOM & Events\n- querySelector\n- addEventListener",
                    },
                    {
                        "title": "Bài 5: Cơ chế Event Loop, Promise & Async/Await trong JavaScript",
                        "description": "Bài diễn thuyết kinh điển về Event Loop (Philip Roberts - JSConf EU) + Quiz cuối khóa.",
                        "video_id": "8aGhZQkoFbQ",
                        "video_duration": 1612,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Hiểu cách JavaScript đơn luồng (single-threaded) xử lý bất đồng bộ thông qua Call Stack, Web APIs, Callback Queue và Microtask Queue.
- Gọi API bằng `fetch()` kết hợp `async / await` và bắt lỗi mạng bằng `try / catch`.

## Kiến thức cốt lõi
```javascript
async function fetchCatalog() {
  try {
    const res = await fetch('/api/v1/courses');
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    return data.items;
  } catch (err) {
    console.error('Không thể tải danh mục khóa học:', err);
    return [];
  }
}
```

*Nguồn bài giảng video: JSConf — What the heck is the event loop anyway? (YouTube Embed).*""",
                        "mindmap": "# Bài 5: Bất đồng bộ JS\n## Event Loop\n- Call Stack\n- Web APIs\n- Microtask vs Macrotask Queue\n## Gọi API\n- Promise\n- async / await + try/catch",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra cuối khóa: HTML5, CSS3 & JavaScript",
            "description": "Đánh giá năng lực Frontend căn bản (ngưỡng đạt >= 70%).",
            "questions": [
                ("Thuộc tính CSS `box-sizing: border-box;` có tác dụng gì?", ["Ẩn viền phần tử", "Tính `width`/`height` đã bao gồm cả `padding` và `border`", "Tự động căn giữa văn bản", "Chuyển sang Flexbox"], 1, "`border-box` giúp kích thước phần tử không bị phình to khi thêm padding hoặc border."),
                ("Thẻ HTML nào đại diện đúng ngữ nghĩa cho phần nội dung chính duy nhất của trang?", ["<div>", "<main>", "<span>", "<aside>"], 1, "`<main>` đánh dấu nội dung cốt lõi cho cả trình duyệt và công cụ hỗ trợ tiếp cận."),
                ("Phương thức mảng JavaScript nào tạo ra mảng mới chỉ giữ lại các phần tử thỏa điều kiện?", ["forEach", "filter", "push", "sort"], 1, "`Array.prototype.filter()` trả về mảng mới gồm các phần tử có callback trả về `true`."),
                ("Trong JavaScript Event Loop, Promise `.then()` được đưa vào hàng đợi nào?", ["Call Stack", "Microtask Queue (ưu tiên chạy trước Macrotask như setTimeout)", "DOM Tree", "LocalStorage"], 1, "Microtask Queue luôn được xả hết trước khi Event Loop lấy tác vụ tiếp theo từ Macrotask Queue."),
                ("Khi gọi `fetch()` gặp mã HTTP 404 hoặc 500, `fetch()` có tự reject Promise không?", ["Có, luôn reject", "Không, `fetch()` chỉ reject khi lỗi mạng; cần tự kiểm tra `res.ok`", "Chỉ reject với 404", "Chỉ reject khi dùng POST"], 1, "`fetch()` vẫn resolve bình thường với HTTP 4xx/5xx nên luôn phải kiểm tra `if (!res.ok)`."),
            ],
        },
        "assignment": {
            "title": "Dự án thực hành: Trang Danh mục Khóa học Responsive với Filter & Search",
            "description": "Xây dựng trang web hiển thị danh sách khóa học từ JSON có tìm kiếm realtime và lọc theo cấp độ.",
            "instructions": (
                "1. Dựng layout Semantic HTML5 + CSS Grid/Tailwind tương thích mobile và desktop.\n"
                "2. Render tối thiểu 6 thẻ khóa học từ mảng JSON bằng JavaScript.\n"
                "3. Cài đặt ô tìm kiếm theo tiêu đề và bộ lọc theo giá/cấp độ không cần reload trang."
            ),
        },
    },

    # ─── 4. REACT, TYPESCRIPT & NEXT.JS FULLSTACK ─────────────────────────
    {
        "title": "React, TypeScript & Next.js Fullstack Hiện đại",
        "category_name": "Lập trình",
        "price_vnd": 399000,
        "level": "INTERMEDIATE",
        "language": "vi",
        "thumbnail_video": "KjY94sAKLlw",
        "description": (
            "Làm chủ bộ ba công nghệ Frontend được tuyển dụng nhiều nhất hiện nay: TypeScript, React 19 và Next.js App Router. "
            "Học từ hệ thống kiểu dữ liệu chặt chẽ, React Hooks, kiến trúc Component đến Server/Client Components và deploy ứng dụng Fullstack."
        ),
        "requirements": "Đã nắm vững HTML5, CSS3 và JavaScript ES6+ (tương đương Khóa 3).",
        "learning_outcomes": [
            "Viết mã TypeScript an toàn kiểu dữ liệu với Interfaces, Generics và Utility Types",
            "Xây dựng ứng dụng React chuẩn mực với Custom Hooks, State Management và hiệu năng cao",
            "Phát triển và triển khai ứng dụng web Fullstack bằng Next.js App Router",
        ],
        "tags": ["React", "TypeScript", "Next.js", "Frontend", "Fullstack"],
        "sections": [
            {
                "title": "Chương 1: TypeScript & React Component Architecture",
                "description": "Kết hợp TypeScript với React để loại bỏ lỗi runtime và mở rộng dự án dễ dàng.",
                "lessons": [
                    {
                        "title": "Bài 1: TypeScript Cốt lõi — Types, Interfaces, Union & Generics",
                        "description": "Khóa học TypeScript đầy đủ từ freeCodeCamp.",
                        "video_id": "30LWjhZzg50",
                        "video_duration": 19800,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Khai báo `interface`, `type`, Union Types (`'draft' | 'published'`) và Optional properties.
- Áp dụng Generics (`ApiResponse<T>`) để định kiểu nhất quán cho toàn bộ API client.

## Kiến thức cốt lõi
```typescript
export interface CourseDTO {
  id: string;
  title: string;
  price_vnd: number;
  level: 'BEGINNER' | 'INTERMEDIATE' | 'ADVANCED';
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
}
```

*Nguồn bài giảng video: freeCodeCamp.org — Learn TypeScript Full Tutorial (YouTube Embed).*""",
                        "mindmap": "# Bài 1: TypeScript Cốt lõi\n## Hệ thống kiểu\n- Interface & Type Alias\n- Union & Literal Types\n- Type Narrowing\n## Nâng cao\n- Generics <T>\n- Utility Types (Partial, Pick, Omit)",
                    },
                    {
                        "title": "Bài 2: React Hiện đại — Components, Props, useState & useEffect",
                        "description": "Khóa học React JS toàn diện kèm bài tập dự án thực tế (freeCodeCamp).",
                        "video_id": "x4rFhThSX04",
                        "video_duration": 54000,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Chia nhỏ giao diện thành các Component tái sử dụng có Props rõ ràng.
- Quản lý trạng thái bằng `useState`, đồng bộ dữ liệu bất đồng bộ bằng `useEffect` kèm cleanup chống race condition.

## Kiến thức cốt lõi
```tsx
useEffect(() => {
  let cancelled = false;
  fetchCourses().then((items) => {
    if (!cancelled) setCourses(items);
  });
  return () => { cancelled = true; };
}, []);
```

*Nguồn bài giảng video: freeCodeCamp.org — Learn React JS Full Tutorial (YouTube Embed).*""",
                        "mindmap": "# Bài 2: React Hiện đại\n## Kiến trúc\n- Component & Props\n- Rendering & Key\n## Hooks cốt lõi\n- useState\n- useEffect + cleanup\n- useMemo & useCallback",
                    },
                    {
                        "title": "Bài 3: Thực chiến React + TypeScript — Xây dựng Ứng dụng Quiz",
                        "description": "Thực hành xây dựng ứng dụng Quiz tương tác với React và TypeScript (freeCodeCamp).",
                        "video_id": "F2JCjVSZlG0",
                        "video_duration": 4200,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Kết hợp TypeScript định kiểu cho câu hỏi, đáp án, trạng thái làm bài và điểm số.
- Tách logic chấm điểm khỏi tầng giao diện để dễ viết unit test bằng Vitest.

*Nguồn bài giảng video: freeCodeCamp.org — React / TypeScript Quiz App (YouTube Embed).*""",
                        "mindmap": "# Bài 3: React + TypeScript App\n## Định kiểu Props & Events\n- React.FormEvent\n- Typed State\n## Tách tầng logic\n- Pure scoring function\n- Unit test với Vitest",
                    },
                ],
            },
            {
                "title": "Chương 2: Next.js App Router & Triển khai Fullstack",
                "description": "Xây dựng ứng dụng web tối ưu SEO, tốc độ tải trang và bảo mật tuyến đường.",
                "lessons": [
                    {
                        "title": "Bài 4: Next.js Fullstack — App Router, SSR, Client vs Server Components",
                        "description": "Khóa học Next.js Fullstack hoàn chỉnh từ freeCodeCamp + Quiz cuối khóa.",
                        "video_id": "KjY94sAKLlw",
                        "video_duration": 29400,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Phân biệt Server Component (mặc định trong App Router) và Client Component (`'use client'`).
- Tổ chức route phân cấp (`layout.tsx`, `page.tsx`, dynamic `[id]/page.tsx`) và bảo vệ tuyến đường theo vai trò RBAC.
- Tối ưu build `output: 'standalone'` để đóng gói Docker nhẹ và nhanh.

*Nguồn bài giảng video: freeCodeCamp.org — Next.js Full Stack App Course (YouTube Embed).*""",
                        "mindmap": "# Bài 4: Next.js App Router\n## Kiến trúc\n- Server vs Client Components\n- Nested Layouts & Dynamic Routes\n## Production\n- Standalone Docker build\n- Route Guard & RBAC",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra cuối khóa: React, TypeScript & Next.js",
            "description": "Đánh giá kỹ năng xây dựng ứng dụng React/Next.js với TypeScript (đạt >= 70%).",
            "questions": [
                ("Lợi ích chính của `key` duy nhất khi render danh sách trong React là gì?", ["Đặt tên class CSS", "Giúp React nhận diện chính xác phần tử nào thay đổi/thêm/xóa khi reconcile DOM", "Tự động sắp xếp mảng", "Mã hóa dữ liệu"], 1, "`key` ổn định giúp React đối chiếu Virtual DOM chính xác và tránh lỗi giữ nhầm state."),
                ("Trong Next.js App Router, khi nào cần thêm `'use client'` ở đầu file?", ["Khi file có chứa HTML", "Khi component sử dụng React hooks (`useState`, `useEffect`) hoặc sự kiện trình duyệt (`onClick`)", "Mọi file đều bắt buộc", "Chỉ dùng cho API route"], 1, "Mặc định mọi component trong App Router là Server Component; cần `'use client'` khi dùng hooks/browser API."),
                ("Tại sao cần biến cờ `cancelled` hoặc `AbortController` trong `useEffect` gọi API?", ["Để tăng tốc mạng", "Tránh cập nhật state sau khi component unmount hoặc gặp race condition khi tham số đổi nhanh", "Để bypass CORS", "Để cache localStorage"], 1, "Cleanup ngăn kết quả request cũ ghi đè lên request mới hơn."),
                ("Generics `<T>` trong TypeScript giúp giải quyết bài toán nào?", ["Biến mọi kiểu thành `any`", "Tái sử dụng cấu trúc/hàm cho nhiều kiểu dữ liệu mà vẫn giữ an toàn kiểm tra kiểu tĩnh", "Tắt kiểm tra null", "Chạy mã TypeScript không cần biên dịch"], 1, "Generics giữ nguyên thông tin kiểu đầu vào–đầu ra thay vì mất an toàn kiểu như `any`."),
                ("Cấu hình `output: 'standalone'` trong `next.config.ts` mang lại lợi ích gì khi đóng gói Docker?", ["Tắt TypeScript", "Chỉ đóng gói các file và dependency tối thiểu cần thiết để chạy production, giảm mạnh dung lượng image", "Tự động tạo database", "Chuyển sang SPA thuần"], 1, "Standalone output loại bỏ hàng trăm MB `node_modules` thừa trong Docker image production."),
            ],
        },
        "assignment": {
            "title": "Dự án thực hành: Xây dựng Dashboard Khóa học bằng Next.js + TypeScript",
            "description": "Tạo ứng dụng Next.js hiển thị danh sách khóa học, trang chi tiết động `/courses/[id]` và giỏ hàng.",
            "instructions": (
                "1. Định nghĩa TypeScript interfaces cho `Course` và `CartItem`.\n"
                "2. Xây dựng trang danh sách + lọc theo cấp độ và trang chi tiết `/courses/[id]`.\n"
                "3. Đảm bảo `npm run build` và `tsc --noEmit` không có lỗi."
            ),
        },
    },

    # ─── 5. FASTAPI & PYTHON BACKEND ──────────────────────────────────────
    {
        "title": "Xây dựng Backend REST API chuẩn Production với FastAPI & Python",
        "category_name": "Lập trình",
        "price_vnd": 349000,
        "level": "INTERMEDIATE",
        "language": "vi",
        "thumbnail_video": "0sOvCWFmrtA",
        "description": (
            "Học cách thiết kế và xây dựng Backend API hiệu năng cao với FastAPI, Pydantic v2, SQLAlchemy 2.0 Async, "
            "PostgreSQL, xác thực JWT, phân quyền RBAC 3 vai trò, chống lặp giao dịch (Idempotency) và kiểm thử tự động."
        ),
        "requirements": "Đã nắm vững Python cơ bản (hàm, OOP) và SQL cơ bản.",
        "learning_outcomes": [
            "Thiết kế RESTful API chuẩn OpenAPI/Swagger với FastAPI và Pydantic v2",
            "Tích hợp PostgreSQL bất đồng bộ bằng SQLAlchemy 2.0 và quản lý lược đồ với Alembic",
            "Triển khai xác thực JWT, RBAC theo vai trò, Redis cache và kiến trúc Event-Driven",
        ],
        "tags": ["FastAPI", "Python", "Backend", "REST API", "PostgreSQL", "RBAC"],
        "sections": [
            {
                "title": "Chương 1: FastAPI Core, Pydantic v2 & SQLAlchemy PostgreSQL",
                "description": "Xây dựng nền tảng API sạch theo mô hình Router → Service → Repository.",
                "lessons": [
                    {
                        "title": "Bài 1: FastAPI Toàn tập — Routing, Dependency Injection & Pydantic",
                        "description": "Khóa học Python API Development đầy đủ từ freeCodeCamp.",
                        "video_id": "0sOvCWFmrtA",
                        "video_duration": 68400,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Xây dựng CRUD API chuẩn REST (GET, POST, PUT, DELETE) kèm mã trạng thái HTTP chuẩn (`200`, `201`, `204`, `401`, `403`, `404`, `409`).
- Dùng Pydantic v2 xác thực dữ liệu đầu vào tự động và sinh tài liệu Swagger `/docs`.
- Áp dụng `Depends(...)` để tiêm `AsyncSession` và `current_user` (RBAC).

## Kiến thức cốt lõi
```python
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

class CourseCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    price_vnd: int = Field(ge=0)

@router.post("/courses", status_code=status.HTTP_201_CREATED)
async def create_course(payload: CourseCreate, user=Depends(require_lecturer)):
    return {"created_by": str(user.id), "title": payload.title}
```

*Nguồn bài giảng video: freeCodeCamp.org — Python API Development Comprehensive Course (YouTube Embed).*""",
                        "mindmap": "# Bài 1: FastAPI Core\n## Kiến trúc phân lớp\n- Router (HTTP)\n- Schema (Pydantic v2)\n- Service & Repository\n## Dependency Injection\n- get_db()\n- require_roles()",
                    },
                    {
                        "title": "Bài 2: Quản lý CSDL PostgreSQL & Migration với Alembic",
                        "description": "Tích hợp PostgreSQL bền vững và kiểm soát phiên bản lược đồ DB.",
                        "video_id": "qw--VYLpxG4",
                        "video_duration": 15400,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Kết nối FastAPI với PostgreSQL bằng `asyncpg` + `SQLAlchemy 2.0`.
- Quản lý thay đổi schema bằng Alembic (`alembic revision`, `alembic upgrade head`) thay vì sửa tay trên DB.
- Sử dụng khóa bi quan `SELECT ... FOR UPDATE` khi xác nhận webhook thanh toán chống cấp quyền trùng.

*Nguồn bài giảng video: freeCodeCamp.org — Learn PostgreSQL Tutorial (YouTube Embed).*""",
                        "mindmap": "# Bài 2: PostgreSQL & Alembic\n## ORM Async\n- SQLAlchemy 2.0\n- asyncpg pool\n## Migration\n- alembic upgrade head\n- Giao dịch an toàn FOR UPDATE",
                    },
                ],
            },
            {
                "title": "Chương 2: Kiến trúc Event-Driven, Redis & Kiểm thử API",
                "description": "Mở rộng backend với tác vụ nền bất đồng bộ và bộ kiểm thử pytest tự động.",
                "lessons": [
                    {
                        "title": "Bài 3: Kiến trúc Hướng sự kiện (Event-Driven) với FastAPI & Redis",
                        "description": "Xây dựng hệ thống hướng sự kiện với FastAPI, Redis và React (Scalable Scripts).",
                        "video_id": "VkPUBx_WtK8",
                        "video_duration": 5400,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Hiểu khi nào cần tách tác vụ nặng (xử lý PDF, chạy Batch ETL, gọi LLM) sang hàng đợi bất đồng bộ (Redis + Celery Worker).
- Thiết kế cơ chế `idempotency_key` để gửi lặp sự kiện/webhook không làm nhân đôi đơn hàng hay bản ghi danh.

*Nguồn bài giảng video: Scalable Scripts — Event-Driven System with FastAPI & React (YouTube Embed).*""",
                        "mindmap": "# Bài 3: Event-Driven FastAPI\n## Tác vụ nền\n- Redis Broker\n- Celery Worker & Beat\n## Độ tin cậy\n- idempotency_key\n- Retry & AuditLog",
                    },
                    {
                        "title": "Bài 4: Kiểm thử Tự động Backend API & RBAC với Pytest",
                        "description": "Chiến lược viết test tự động bảo vệ phân quyền 401/403 và bất biến nghiệp vụ.",
                        "video_id": "tIrcxwLqzjQ",
                        "video_duration": 3900,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Kiểm thử mọi tuyến đường bảo mật: chưa đăng nhập trả `401`, sai vai trò trả `403`.
- Kiểm thử các bất biến giao dịch: không thể mua khóa `EXTERNAL_REFERENCE`, đổi giá khóa không làm đổi giá `OrderItems` cũ.

*Nguồn bài giảng video: Harvard CS50 — Unit Testing with Pytest (YouTube Embed).*""",
                        "mindmap": "# Bài 4: Kiểm thử Backend\n## Test RBAC\n- 401 Unauthenticated\n- 403 Forbidden\n## Test Bất biến\n- Snapshot giá OrderItems\n- Webhook idempotency",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra cuối khóa: FastAPI & Backend Production",
            "description": "Đánh giá kiến thức thiết kế API, bảo mật RBAC và toàn vẹn giao dịch (đạt >= 70%).",
            "questions": [
                ("Khi tài khoản Sinh viên cố gọi endpoint dành riêng cho Admin (`/api/v1/admin/users`), Backend phải trả mã HTTP nào?", ["200 OK", "401 Unauthorized", "403 Forbidden", "500 Internal Server Error"], 2, "Người dùng đã đăng nhập hợp lệ nhưng thiếu quyền vai trò nên phải trả `403 Forbidden`."),
                ("Vì sao phải lưu `unit_price` vào bảng `order_items` ngay lúc tạo đơn hàng?", ["Để giảm dung lượng DB", "Để khi giảng viên đổi giá khóa học sau này, giá trị đơn hàng lịch sử không bị thay đổi sai lệch", "Vì PostgreSQL không hỗ trợ JOIN", "Để hiển thị màu đẹp hơn"], 1, "Snapshot giá trên dòng đơn đảm bảo tính bất biến tài chính và đối soát kế toán chính xác."),
                ("Mục đích của `idempotency_key` kết hợp `SELECT ... FOR UPDATE` trong webhook thanh toán là gì?", ["Tăng tốc frontend", "Đảm bảo nếu cổng thanh toán gửi lặp cùng một callback nhiều lần thì chỉ ghi nhận đúng 1 giao dịch và 1 ghi danh", "Bỏ qua xác thực chữ ký", "Cho phép thanh toán âm"], 1, "Idempotency và khóa dòng DB loại bỏ hoàn toàn race condition và cấp quyền trùng."),
                ("Vì sao không nên bắt `HTTPException` rồi log như lỗi Database trong `get_db()`?", ["Làm chậm Python", "Vì 401/403/404 là phản hồi nghiệp vụ hợp lệ, không phải sự cố cơ sở dữ liệu; log thành ERROR sẽ gây nhiễu giám sát", "FastAPI cấm dùng try/except", "Sẽ làm mất bảng"], 1, "Chỉ các ngoại lệ ngoài ý muốn mới nên ghi mức ERROR để đội vận hành bắt đúng sự cố thật."),
                ("Tác vụ nặng như nhúng vector tài liệu PDF vào Qdrant hoặc chạy Batch ETL nên xử lý ở đâu?", ["Chặn trực tiếp trong request HTTP của FastAPI", "Đẩy vào hàng đợi bất đồng bộ (Celery Worker + Redis)", "Chạy trong trình duyệt của người dùng", "Lưu trong cookie"], 1, "Xử lý bất đồng bộ qua Celery Worker giữ độ trễ API thấp và hỗ trợ tự thử lại khi lỗi."),
            ],
        },
        "assignment": {
            "title": "Dự án thực hành: Xây dựng Mini API Đặt khóa học có RBAC & Idempotency",
            "description": "Thiết kế 3 endpoint FastAPI có kiểm tra phân quyền và khóa chống trùng giao dịch.",
            "instructions": (
                "1. Tạo endpoint `POST /orders` kiểm tra khóa đã duyệt và lưu chốt giá.\n"
                "2. Tạo endpoint `POST /payments/webhook` dùng `idempotency_key` đảm bảo gọi 2 lần chỉ cấp 1 quyền học.\n"
                "3. Viết tối thiểu 4 pytest kiểm tra 401, 403 và chống lặp webhook."
            ),
        },
    },

    # ─── 6. NODE.JS & EXPRESS BACKEND ─────────────────────────────────────
    {
        "title": "Backend JavaScript Thực chiến với Node.js, Express & Full-Stack Apps",
        "category_name": "Lập trình",
        "price_vnd": 299000,
        "level": "INTERMEDIATE",
        "language": "vi",
        "thumbnail_video": "Oe421EPjeBE",
        "description": (
            "Xây dựng dịch vụ Backend bằng JavaScript/Node.js & Express.js. "
            "Học kiến trúc Middleware, REST API, kết nối cơ sở dữ liệu, xây dựng dự án Full-Stack hoàn chỉnh "
            "và phối hợp mã nguồn nhóm chuyên nghiệp với Git/GitHub."
        ),
        "requirements": "Đã nắm vững JavaScript ES6+ và lập trình bất đồng bộ (Async/Await).",
        "learning_outcomes": [
            "Xây dựng REST API rõ ràng với Express Router, Controller và Error-Handling Middleware",
            "Kết nối Backend với Frontend thành ứng dụng Full-Stack hoàn chỉnh",
            "Áp dụng quy trình Git Branching, Pull Request và Review mã nguồn trong dự án nhóm",
        ],
        "tags": ["Node.js", "Express", "JavaScript", "Backend", "Fullstack"],
        "sections": [
            {
                "title": "Chương 1: Kiến trúc Node.js & Express REST API",
                "description": "Từ vòng lặp sự kiện phía server đến tổ chức Middleware chuẩn chỉnh.",
                "lessons": [
                    {
                        "title": "Bài 1: Node.js & Express.js Toàn tập — Routing & Middleware",
                        "description": "Khóa học Node.js và Express đầy đủ từ freeCodeCamp.",
                        "video_id": "Oe421EPjeBE",
                        "video_duration": 29400,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Hiểu mô hình Non-blocking I/O của Node.js và hệ sinh thái npm.
- Viết Express Middleware cho xác thực JWT, ghi log request và xử lý lỗi tập trung.

## Kiến thức cốt lõi
```javascript
import express from 'express';
const app = express();
app.use(express.json());

app.get('/api/health', (_req, res) => {
  res.json({ status: 'healthy', service: 'node-api' });
});
```

*Nguồn bài giảng video: freeCodeCamp.org — Node.js and Express.js Full Course (YouTube Embed).*""",
                        "mindmap": "# Bài 1: Node.js & Express\n## Runtime\n- Non-blocking I/O\n- Modules & npm\n## Express\n- Router & Controllers\n- Middleware pipeline\n- Error handler tập trung",
                    },
                    {
                        "title": "Bài 2: Kết nối Full-Stack Web App (Frontend ↔ Backend ↔ Database)",
                        "description": "Khóa học Full Stack Web Development cho người mới (freeCodeCamp).",
                        "video_id": "nu_pCVPKzTk",
                        "video_duration": 27000,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Nắm trọn luồng dữ liệu từ giao diện trình duyệt qua HTTP API đến cơ sở dữ liệu và ngược lại.
- Cấu hình CORS an toàn, biến môi trường `.env` và tách cấu hình dev/production.

*Nguồn bài giảng video: freeCodeCamp.org — Full Stack Web Development (YouTube Embed).*""",
                        "mindmap": "# Bài 2: Full-Stack Integration\n## Giao tiếp\n- REST JSON Contract\n- CORS & Auth Headers\n## Môi trường\n- .env secrets\n- Dev vs Production",
                    },
                ],
            },
            {
                "title": "Chương 2: Xây dựng Dự án Full-Stack & Làm việc nhóm GitHub",
                "description": "Tổng hợp kiến trúc dự án thực tế và chuẩn cộng tác Git chuyên nghiệp.",
                "lessons": [
                    {
                        "title": "Bài 3: Thiết kế & Xây dựng Ứng dụng Full-Stack Thực tế",
                        "description": "Hướng dẫn kiến trúc và xây dựng ứng dụng Full-Stack thực chiến (JavaScript Mastery).",
                        "video_id": "8vIDZO_w7lY",
                        "video_duration": 28800,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Biết cách chia tính năng thành các module độc lập, tái sử dụng component và xử lý trạng thái loading/error mạch lạc.
- Đọc hiểu cấu trúc dự án production có nhiều dịch vụ phối hợp.

*Nguồn bài giảng video: JavaScript Mastery — Build Complete Full-Stack Web Apps (YouTube Embed).*""",
                        "mindmap": "# Bài 3: Dự án Full-Stack\n## Kiến trúc thư mục\n- Feature-based modules\n- Shared API layer\n## Trải nghiệm người dùng\n- Loading Skeleton\n- Error Boundary",
                    },
                    {
                        "title": "Bài 4: Quy trình Git & GitHub Cộng tác Nhóm (Branch, PR, Code Review)",
                        "description": "Khóa học Git & GitHub Crash Course (freeCodeCamp) + Quiz cuối khóa.",
                        "video_id": "RGOj5yH7evk",
                        "video_duration": 3900,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Thành thạo mô hình phân nhánh (`main`, `dev`, `feature/*`, `fix/*`) và Conventional Commits.
- Tạo Pull Request rõ ràng, giải quyết merge conflict an toàn và không bao giờ commit file `.env` hay secret lên Git.

*Nguồn bài giảng video: freeCodeCamp.org — Git and GitHub Crash Course (YouTube Embed).*""",
                        "mindmap": "# Bài 4: Git & GitHub\n## Phân nhánh\n- main / dev / feature/*\n- Pull Request & Review\n## An toàn\n- .gitignore (.env)\n- Conventional Commits",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra cuối khóa: Node.js, Express & Full-Stack",
            "description": "Đánh giá kiến thức Express middleware, CORS, Full-Stack và Git (đạt >= 70%).",
            "questions": [
                ("Trong Express.js, hàm middleware cần gọi gì để chuyển luồng xử lý sang middleware kế tiếp?", ["return true", "next()", "res.continue()", "break"], 1, "Gọi `next()` chuyển điều khiển sang middleware hoặc route handler tiếp theo."),
                ("Hàm Error-Handling Middleware chuẩn của Express có mấy tham số?", ["2 `(req, res)`", "3 `(req, res, next)`", "4 `(err, req, res, next)`", "1 `(err)`"], 2, "Express nhận diện middleware xử lý lỗi nhờ chữ ký đúng 4 tham số `(err, req, res, next)`."),
                ("Tại sao tuyệt đối không được commit file `.env` chứa mật khẩu và API key lên GitHub?", ["File quá nặng", "Gây lộ bí mật hệ thống trong lịch sử Git công khai/nhóm và rủi ro bị chiếm quyền truy cập", "Node.js không đọc được `.env` nếu có trên Git", "Gây lỗi cú pháp JSON"], 1, "Bí mật phải được đưa vào `.gitignore` và chỉ chia sẻ file mẫu `.env.example`."),
                ("Mục đích của cấu hình CORS trên Backend API là gì?", ["Nén ảnh", "Kiểm soát các origin (domain/port) nào của trình duyệt được phép gọi API", "Tạo database", "Thay thế JWT"], 1, "CORS quy định rõ origin hợp lệ để bảo vệ người dùng khỏi các trang web độc hại gọi API chéo miền."),
                ("Lệnh Git nào giúp đồng bộ nhánh hiện tại với remote mà giữ lịch sử tuyến tính sạch hơn?", ["git reset --hard", "git pull --rebase origin dev", "git rm -rf", "git init"], 1, "`git pull --rebase` đặt commit cục bộ lên trên commit mới nhất của nhánh remote."),
            ],
        },
        "assignment": {
            "title": "Dự án thực hành: Express REST API Quản lý Ghi chú Học tập",
            "description": "Viết Express API CRUD có middleware kiểm tra đầu vào, xử lý lỗi tập trung và file `.env.example`.",
            "instructions": (
                "1. Tạo đủ 4 route GET/POST/PUT/DELETE cho tài nguyên `/api/notes`.\n"
                "2. Viết Error Middleware chuẩn 4 tham số trả JSON thống nhất.\n"
                "3. Đẩy lên nhánh `feature/notes-api` và tạo Pull Request mô tả chi tiết."
            ),
        },
    },

    # ─── 7. DEVOPS: LINUX, DOCKER & CI/CD ─────────────────────────────────
    {
        "title": "DevOps Thực chiến: Linux, Git, Docker Compose & CI/CD GitHub Actions",
        "category_name": "Lập trình",
        "price_vnd": 349000,
        "level": "INTERMEDIATE",
        "language": "vi",
        "thumbnail_video": "fqMOX6JJhGo",
        "description": (
            "Trang bị trọn bộ kỹ năng DevOps thiết yếu cho sinh viên CNTT khi triển khai đồ án và đi thực tập: "
            "làm chủ dòng lệnh Linux, Git/GitHub, đóng gói đa dịch vụ với Dockerfile & Docker Compose "
            "và tự động hóa kiểm thử/triển khai bằng GitHub Actions CI/CD."
        ),
        "requirements": "Đã từng viết ứng dụng web nhỏ (Python hoặc JavaScript).",
        "learning_outcomes": [
            "Thao tác thành thạo hệ thống tệp, tiến trình, quyền truy cập và mạng trên Linux CLI",
            "Viết Dockerfile multi-stage tối ưu và điều phối cụm nhiều container bằng Docker Compose",
            "Thiết lập Pipeline CI/CD tự động chạy lint, unit test và kiểm tra build trên GitHub Actions",
        ],
        "tags": ["Docker", "Linux", "Git", "CI/CD", "GitHub Actions", "DevOps"],
        "sections": [
            {
                "title": "Chương 1: Nền tảng Linux CLI & Quản trị Mã nguồn Git",
                "description": "Làm chủ môi trường máy chủ Linux và quản trị phiên bản chuyên nghiệp.",
                "lessons": [
                    {
                        "title": "Bài 1: Hệ điều hành Linux & Dòng lệnh cho Lập trình viên",
                        "description": "Khóa học Introduction to Linux toàn diện (freeCodeCamp).",
                        "video_id": "sWbUDq4S6Y8",
                        "video_duration": 21600,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Làm chủ hệ thống thư mục Linux (`/etc`, `/var/log`, `/opt`), quyền file (`chmod`, `chown`) và biến môi trường.
- Theo dõi tiến trình, cổng mạng và đọc log dịch vụ (`ps`, `ss`, `grep`, `tail -f`).

## Kiến thức cốt lõi
```bash
# Kiểm tra quyền tệp và phân quyền chỉ thực thi an toàn cho script bootstrap
chmod 0555 superset-bootstrap.sh
# Theo dõi log lỗi của dịch vụ
docker compose logs -f --tail=100 api
```

*Nguồn bài giảng video: freeCodeCamp.org — Introduction to Linux Full Course (YouTube Embed).*""",
                        "mindmap": "# Bài 1: Linux cho Dev\n## Hệ thống tệp\n- Quyền chmod / chown\n- Đường dẫn chuẩn\n## Giám sát & Debug\n- Tiến trình & cổng mạng\n- Đọc & lọc log",
                    },
                    {
                        "title": "Bài 2: Git Workflow & Bảo vệ Nhánh trên GitHub",
                        "description": "Thực hành Git nhánh tính năng, CODEOWNERS và review PR.",
                        "video_id": "RGOj5yH7evk",
                        "video_duration": 3900,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Thiết lập quy trình không push trực tiếp lên `main`, yêu cầu CI xanh trước khi merge.
- Sử dụng `git diff`, `git log --oneline`, `git revert` để truy vết và khôi phục sự cố an toàn.

*Nguồn bài giảng video: freeCodeCamp.org — Git and GitHub Crash Course (YouTube Embed).*""",
                        "mindmap": "# Bài 2: Git Workflow\n## Branch Protection\n- Pull Request bắt buộc\n- CI checks xanh\n## Khôi phục an toàn\n- git revert (không viết lại lịch sử chung)",
                    },
                ],
            },
            {
                "title": "Chương 2: Container hóa Docker Compose & Pipeline CI/CD",
                "description": "Đóng gói hệ thống chạy đồng nhất mọi máy và tự động hóa kiểm thử liên tục.",
                "lessons": [
                    {
                        "title": "Bài 3: Docker & Docker Compose — Multi-stage Build & Healthcheck",
                        "description": "Khóa học Docker DevOps đầy đủ (freeCodeCamp).",
                        "video_id": "fqMOX6JJhGo",
                        "video_duration": 7800,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Phân biệt Image, Container, Volume (lưu trữ bền vững cho PostgreSQL/MinIO) và Network nội bộ.
- Viết Multi-stage Dockerfile chạy bằng non-root user (`USER appuser`) để tăng bảo mật và giảm kích thước image.
- Cấu hình `healthcheck` và `depends_on: condition: service_healthy` trong `compose.yaml`.

## Kiến thức cốt lõi
```yaml
services:
  api:
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/ready')"]
      interval: 30s
      retries: 5
```

*Nguồn bài giảng video: freeCodeCamp.org — Docker Tutorial for Beginners (YouTube Embed).*""",
                        "mindmap": "# Bài 3: Docker & Compose\n## Dockerfile chuẩn\n- Multi-stage build\n- Non-root user\n- Layer caching\n## Docker Compose\n- Volumes bền vững\n- Healthcheck & depends_on",
                    },
                    {
                        "title": "Bài 4: Thiết lập Pipeline CI/CD Tự động với GitHub Actions",
                        "description": "Hướng dẫn thực chiến GitHub Actions + Docker CI/CD (TechWorld with Nana) + Quiz cuối khóa.",
                        "video_id": "R8_veQiYBjI",
                        "video_duration": 2700,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Viết workflow `.github/workflows/ci.yml` kích hoạt tự động trên `push` và `pull_request`.
- Chạy song song nhiều jobs (Backend pytest, Frontend TypeScript/ESLint/Vitest, Docker Compose validate, BI SQL reconciliation).

*Nguồn bài giảng video: TechWorld with Nana — GitHub Actions CI/CD Tutorial (YouTube Embed).*""",
                        "mindmap": "# Bài 4: GitHub Actions CI/CD\n## Cấu trúc Workflow\n- Triggers (on: push / pull_request)\n- Jobs & Steps song song\n## Quality Gates\n- Lint & Typecheck\n- Unit Test & Reconciliation",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra cuối khóa: Linux, Docker & CI/CD",
            "description": "Kiểm tra kiến thức vận hành container, bảo mật Dockerfile và CI/CD (đạt >= 70%).",
            "questions": [
                ("Lợi ích chính của Multi-stage Build trong Dockerfile là gì?", ["Chạy nhiều database trong 1 container", "Tách giai đoạn build khỏi image chạy thật để giảm dung lượng và loại bỏ công cụ biên dịch thừa", "Tự động mở cổng 80", "Bỏ qua cần `.dockerignore`"], 1, "Multi-stage build giúp image production nhỏ gọn và ít bề mặt tấn công hơn."),
                ("Tại sao cần khai báo Docker Volume cho container PostgreSQL?", ["Để chạy nhanh hơn gấp 100 lần", "Để dữ liệu không bị mất khi container bị xóa hoặc build lại", "Để chia sẻ mật khẩu", "Để thay thế Backup"], 1, "Filesystem bên trong container là tạm thời; Volume giữ dữ liệu bền vững qua các lần recreate."),
                ("Cấu hình `depends_on` kèm `condition: service_healthy` giúp giải quyết vấn đề gì?", ["Tự động cập nhật Docker", "Đảm bảo dịch vụ phụ thuộc (như API) chỉ khởi chạy sau khi DB/Redis thực sự sẵn sàng nhận kết nối", "Giảm RAM container", "Ẩn log lỗi"], 1, "`service_started` chỉ báo tiến trình đã bật, còn `service_healthy` xác nhận healthcheck đã đạt."),
                ("Chạy tiến trình trong container bằng non-root user (`USER appuser`) nhằm mục đích gì?", ["Giúp container cài thêm apt nhanh hơn", "Giảm thiểu rủi ro leo thang đặc quyền nếu ứng dụng trong container bị khai thác lỗ hổng", "Bắt buộc để chạy Python", "Tăng băng thông mạng"], 1, "Nguyên tắc đặc quyền tối thiểu (Least Privilege) là chuẩn bảo mật cốt lõi cho container."),
                ("Trong GitHub Actions, một CI pipeline tiêu chuẩn cho dự án web nên kiểm tra tối thiểu điều gì trên mỗi Pull Request?", ["Chỉ kiểm tra tên tác giả", "Lint, Typecheck, Unit Tests và kiểm tra cấu hình build/compose", "Xóa toàn bộ database", "Tự động merge không cần review"], 1, "CI tự động bắt lỗi cú pháp, kiểu dữ liệu, hồi quy logic và lỗi cấu hình trước khi merge."),
            ],
        },
        "assignment": {
            "title": "Dự án thực hành: Đóng gói Ứng dụng Web + DB bằng Docker Compose & GitHub Actions",
            "description": "Viết Dockerfile multi-stage, file `compose.yaml` có healthcheck và workflow CI kiểm thử tự động.",
            "instructions": (
                "1. Viết `Dockerfile` multi-stage chạy bằng non-root user.\n"
                "2. Viết `compose.yaml` gồm dịch vụ `web`, `api`, `db` có Volume và `healthcheck`.\n"
                "3. Tạo `.github/workflows/ci.yml` chạy `docker compose config` và bộ test tự động."
            ),
        },
    },

    # ─── 8. DATA ANALYSIS & BUSINESS INTELLIGENCE ─────────────────────────
    {
        "title": "Phân tích Dữ liệu & Business Intelligence với Python, Pandas & Star Schema",
        "category_name": "Trí tuệ nhân tạo",
        "price_vnd": 399000,
        "level": "INTERMEDIATE",
        "language": "vi",
        "thumbnail_video": "r-uOLxNrNk8",
        "description": (
            "Khóa học chuyên sâu về Phân tích Dữ liệu và Hệ thống Kinh doanh Thông minh (BI). "
            "Học viên nắm vững quy trình làm sạch dữ liệu với Python/Pandas, thiết kế Kho dữ liệu Star Schema tách grain, "
            "xây dựng từ điển KPI, viết SQL Views đối soát và trực quan hóa dữ liệu hỗ trợ ra quyết định."
        ),
        "requirements": "Đã biết Python cơ bản và SQL cơ bản.",
        "learning_outcomes": [
            "Làm sạch, biến đổi và phân tích khám phá dữ liệu (EDA) bằng NumPy và Pandas",
            "Thiết kế Kho dữ liệu đa chiều Star Schema (Fact/Dimension) tránh lỗi nhân đôi doanh thu (Fan-trap)",
            "Định nghĩa chuẩn KPI (Net Revenue, Cohort 30 ngày, Conversion 7 ngày) và đối soát SQL 100%",
        ],
        "tags": ["Data Analysis", "Pandas", "BI", "Star Schema", "SQL", "Python"],
        "sections": [
            {
                "title": "Chương 1: Phân tích Khám phá & Làm sạch Dữ liệu với Python Pandas",
                "description": "Biến dữ liệu thô nhiều thiếu sót thành bảng phân tích sạch, chính xác.",
                "lessons": [
                    {
                        "title": "Bài 1: Phân tích Dữ liệu toàn tập — NumPy, Pandas & Data Cleaning",
                        "description": "Khóa học Data Analysis with Python đầy đủ (freeCodeCamp).",
                        "video_id": "r-uOLxNrNk8",
                        "video_duration": 15800,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Hiểu quy trình Data Pipeline: Thu thập (Raw) → Làm sạch (Staging) → Chuẩn hóa & Kiểm định chất lượng (DQ).
- Xử lý giá trị thiếu (`NaN`/`None`) đúng nguyên tắc: tuyệt đối **không** tự ý điền `0` cho giá bán hoặc thời lượng bị thiếu vì sẽ làm sai lệch trung bình thống kê.

## Kiến thức cốt lõi
```python
import pandas as pd

df = pd.read_csv("udemy_courses.csv")
print("Tỷ lệ thiếu theo cột (%):")
print((df.isna().mean() * 100).round(2))
# Khử trùng theo mã khóa nguồn
df_clean = df.drop_duplicates(subset=["course_id"])
```

*Nguồn bài giảng video: freeCodeCamp.org — Data Analysis with Python Full Course (YouTube Embed).*""",
                        "mindmap": "# Bài 1: Data Analysis Python\n## Làm sạch dữ liệu\n- Giữ NULL thay vì gán 0\n- Khử trùng Exact & Near-dup\n## Công cụ\n- NumPy arrays\n- Pandas DataFrame",
                    },
                    {
                        "title": "Bài 2: Thao tác Bảng chuyên sâu với Pandas — GroupBy, Merge & Pivot",
                        "description": "Thực hành chuyên sâu Pandas Data Science (Keith Galli).",
                        "video_id": "vmEHCJofslg",
                        "video_duration": 3600,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Gom nhóm đa chiều bằng `groupby().agg(...)`, tính tỷ lệ chuyển đổi và phân tích theo từng phân khúc.
- Kết hợp nhiều nguồn bảng (`merge`) và phát hiện ngoại lệ dữ liệu.

*Nguồn bài giảng video: Keith Galli — Complete Python Pandas Data Science Tutorial (YouTube Embed).*""",
                        "mindmap": "# Bài 2: Pandas Chuyên sâu\n## Tổng hợp\n- groupby & agg\n- pivot_table\n## Ghép nối\n- merge (inner / left)\n- Kiểm tra lệch dòng",
                    },
                ],
            },
            {
                "title": "Chương 2: Kho dữ liệu Star Schema, SQL Views & Trực quan hóa BI",
                "description": "Tổ chức tầng OLAP tách biệt OLTP và dựng Dashboard hỗ trợ ra quyết định.",
                "lessons": [
                    {
                        "title": "Bài 3: Thiết kế Star Schema, Ẩn danh PII & SQL Views cho BI",
                        "description": "Bài giảng thiết kế SQL Views (Harvard CS50 SQL) kết hợp kiến trúc Star Schema.",
                        "video_id": "jZwGVuA8PMI",
                        "video_duration": 5400,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Hiểu sự khác biệt giữa CSDL nghiệp vụ (OLTP) và Kho dữ liệu phân tích (OLAP Star Schema).
- Tách bảng sự kiện theo đúng hạt dữ liệu (Grain): `fact_cash_transaction` tách biệt với `fact_enrollment` và `fact_learning_daily` để **không bao giờ nhân đôi doanh thu**.
- Băm ẩn danh thông tin cá nhân (PII) học viên bằng HMAC trước khi đưa vào `dim_student`.
- Xử lý chia cho 0 bằng `NULLIF(..., 0)` hiển thị `"Chưa đủ dữ liệu"` thay vì giả mạo `0%`.

*Nguồn bài giảng video: Harvard CS50 — SQL Views (YouTube Embed).*""",
                        "mindmap": "# Bài 3: Star Schema & BI\n## Mô hình đa chiều\n- Dimensions (Date, Course, Student HMAC)\n- Facts tách Grain\n## Chống sai số\n- Không join trực tiếp 2 Fact\n- NULLIF tránh chia 0",
                    },
                    {
                        "title": "Bài 4: Trực quan hóa Dữ liệu & Đọc hiểu Dashboard ra Quyết định",
                        "description": "Khóa học trực quan hóa dữ liệu Python & BI (freeCodeCamp) + Quiz cuối khóa.",
                        "video_id": "GPVsHOlRBBI",
                        "video_duration": 36000,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Chọn đúng loại biểu đồ cho từng câu hỏi kinh doanh (xu hướng theo thời gian, so sánh danh mục, phễu chuyển đổi, bảng đối soát).
- Phát hiện nhóm khóa học *"bán tốt nhưng tỷ lệ hoàn thành 30 ngày thấp"* bằng cách đối chiếu KPI kinh doanh và KPI đào tạo trên cùng bộ lọc thời gian.

*Nguồn bài giảng video: freeCodeCamp.org — Data Analysis & Visualization Course (YouTube Embed).*""",
                        "mindmap": "# Bài 4: Trực quan hóa BI\n## Chọn biểu đồ\n- Line (xu hướng)\n- Bar (so sánh)\n- Funnel (chuyển đổi)\n## Ra quyết định\n- Đối chiếu Doanh thu vs Hoàn thành\n- Đối soát SQL độc lập",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra cuối khóa: Phân tích Dữ liệu & Business Intelligence",
            "description": "Đánh giá năng lực làm sạch dữ liệu, Star Schema và định nghĩa KPI BI (đạt >= 70%).",
            "questions": [
                ("Khi dữ liệu khóa học crawl về bị thiếu trường giá bán (`price`), cách xử lý đúng chuẩn Data Quality là gì?", ["Tự động điền bằng 0 để tính trung bình", "Giữ nguyên giá trị `NULL` và gắn cờ chất lượng (`quality_flags`)", "Điền ngẫu nhiên 100.000đ", "Xóa toàn bộ database"], 1, "Điền `0` sẽ biến khóa học thiếu giá thành khóa miễn phí, làm sai lệch hoàn toàn biểu đồ và AI."),
                ("Tại sao trong Star Schema không được JOIN trực tiếp `fact_cash_transaction` với `fact_learning_daily`?", ["Vì PostgreSQL không cho phép", "Vì hai bảng khác hạt dữ liệu (grain), JOIN trực tiếp sẽ gây nhân đôi doanh thu (Chasm-trap / Fan-trap)", "Vì thiếu màu sắc biểu đồ", "Vì khác kiểu ngày tháng"], 1, "Mỗi bảng Fact phải được tổng hợp theo đúng grain riêng rồi mới đối chiếu qua các Dimension chung."),
                ("Công thức tính Tiền thu ròng (Net Receipts) chuẩn trong hệ thống thương mại là gì?", ["Tổng lượt xem × giá khóa", "Tổng thanh toán hợp lệ trừ đi tổng hoàn tiền (Refunds)", "Tổng giá trị giỏ hàng chưa thanh toán", "Số lượng tài khoản đăng ký"], 1, "Doanh thu ròng phải trừ các giao dịch hoàn tiền hợp lệ và loại bỏ giao dịch lỗi/pending."),
                ("Khi mẫu số của tỷ lệ chuyển đổi (ví dụ `eligible_view_count = 0`) bằng 0, công thức SQL chuẩn cần trả về gì?", ["Trả về 0%", "Trả về 100%", "Dùng `NULLIF(..., 0)` trả về `NULL` và hiển thị 'Chưa đủ dữ liệu'", "Để query tự báo lỗi DivisionByZero"], 2, "Trả `NULL` giúp phân biệt rõ 'chưa có dữ liệu' với tỷ lệ thực tế bằng 0%."),
                ("Tại sao bảng `dim_student` trong schema `analytics` cần băm HMAC mã định danh thay vì lưu email/họ tên thật?", ["Để tên ngắn hơn", "Bảo vệ quyền riêng tư và ẩn danh dữ liệu cá nhân (PII) khi chia sẻ báo cáo BI", "Để tăng tốc độ internet", "Vì Superset không đọc được chữ tiếng Việt"], 1, "Tách biệt và ẩn danh PII là nguyên tắc quản trị dữ liệu cốt lõi khi cấp quyền phân tích BI."),
            ],
        },
        "assignment": {
            "title": "Dự án thực hành: Phân tích Tập Khóa học & Đối soát 5 KPI BI",
            "description": "Dùng Pandas làm sạch dữ liệu khóa học và viết truy vấn SQL đối soát 5 KPI trên Star Schema.",
            "instructions": (
                "1. Dùng Pandas thống kê tỷ lệ thiếu trường và loại trùng trên `udemy_courses.csv`.\n"
                "2. Viết truy vấn SQL tính: số khóa duyệt, tiền thu ròng, tỷ lệ hoàn thành 30 ngày, điểm quiz TB và CTR gợi ý.\n"
                "3. Chứng minh xử lý an toàn trường hợp mẫu số bằng 0."
            ),
        },
    },

    # ─── 9. MACHINE LEARNING & DEEP LEARNING ──────────────────────────────
    {
        "title": "Machine Learning & Deep Learning Căn bản từ Trực quan đến Code",
        "category_name": "Trí tuệ nhân tạo",
        "price_vnd": 449000,
        "level": "INTERMEDIATE",
        "language": "vi",
        "thumbnail_video": "i_LwzRVP7bg",
        "description": (
            "Hiểu bản chất toán học trực quan lẫn thực hành lập trình Machine Learning và Deep Learning. "
            "Kết hợp khóa học thực hành Machine Learning (freeCodeCamp) với loạt bài giảng trực quan kinh điển nhất thế giới "
            "của 3Blue1Brown về Mạng Nơ-ron, Gradient Descent và Backpropagation."
        ),
        "requirements": "Nắm vững Python cơ bản và kiến thức toán đại cương (đạo hàm, ma trận cơ bản).",
        "learning_outcomes": [
            "Phân biệt Supervised vs Unsupervised Learning và chia tập Train/Validation/Test chống rò rỉ dữ liệu",
            "Đánh giá mô hình bằng Precision, Recall, F1-Score, RMSE và chỉ số xếp hạng NDCG@K",
            "Hiểu sâu bản chất trực quan của Neural Network, Gradient Descent và Backpropagation",
        ],
        "tags": ["Machine Learning", "Deep Learning", "AI", "Python", "Neural Networks"],
        "sections": [
            {
                "title": "Chương 1: Nền tảng Machine Learning & Đánh giá Mô hình",
                "description": "Từ chuẩn bị đặc trưng (Feature Engineering) đến huấn luyện và đánh giá công bằng.",
                "lessons": [
                    {
                        "title": "Bài 1: Machine Learning Toàn tập — Hồi quy, Phân loại & Đánh giá",
                        "description": "Khóa học Machine Learning for Everybody (freeCodeCamp).",
                        "video_id": "i_LwzRVP7bg",
                        "video_duration": 14100,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Phân biệt bài toán Phân loại (Classification), Hồi quy (Regression), Phân cụm (Clustering) và Xếp hạng (Ranking).
- Hiểu vì sao phải tách tập `train / dev / test` theo nhóm người học (tránh **Data Leakage**) và không bao giờ tinh chỉnh siêu tham số trên tập `test`.
- Áp dụng **Ablation Study** (thí nghiệm bỏ từng thành phần đặc trưng) để chứng minh đóng góp thực sự của mô hình.

## Kiến thức cốt lõi
```python
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

vec = TfidfVectorizer()
matrix = vec.fit_transform(["python sql data analysis", "react typescript nextjs"])
sim = cosine_similarity(matrix[0:1], matrix)[0]
```

*Nguồn bài giảng video: freeCodeCamp.org — Machine Learning for Everybody (YouTube Embed).*""",
                        "mindmap": "# Bài 1: Machine Learning Cơ bản\n## Nhóm bài toán\n- Supervised (Classification, Regression)\n- Unsupervised (Clustering)\n- Ranking (NDCG@5, Precision@5)\n## Đánh giá chuẩn\n- Tránh Data Leakage\n- Baseline & Ablation Study",
                    },
                ],
            },
            {
                "title": "Chương 2: Mạng Nơ-ron Nhân tạo Trực quan (3Blue1Brown)",
                "description": "Hiểu tận gốc cách mạng nơ-ron biểu diễn tri thức và tự học từ sai số.",
                "lessons": [
                    {
                        "title": "Bài 2: Mạng Nơ-ron (Neural Network) là gì? Kiến trúc Layer & Trọng số",
                        "description": "3Blue1Brown Deep Learning Chapter 1 — But what is a neural network?",
                        "video_id": "aircAruvnKk",
                        "video_duration": 1153,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Hình dung rõ cấu trúc Input Layer, Hidden Layers, Output Layer, Trọng số (Weights), Độ lệch (Bias) và hàm kích hoạt phi tuyến (ReLU / Sigmoid).
- Hiểu cách mỗi tầng ẩn trích xuất đặc trưng từ đơn giản đến trừu tượng.

*Nguồn bài giảng video: 3Blue1Brown — Deep Learning Chapter 1 (YouTube Embed).*""",
                        "mindmap": "# Bài 2: Kiến trúc Neural Network\n## Thành phần\n- Neurons & Weights\n- Bias\n- Activation (ReLU / Sigmoid)\n## Cơ chế\n- Biểu diễn đặc trưng phân tầng",
                    },
                    {
                        "title": "Bài 3: Hàm mất mát (Cost Function) & Thuật toán Gradient Descent",
                        "description": "3Blue1Brown Deep Learning Chapter 2 — Gradient descent, how neural networks learn.",
                        "video_id": "IHZwWFHWa-w",
                        "video_duration": 1261,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Hiểu bản chất của hàm mất mát đo sai số giữa dự đoán và nhãn thật (Ground Truth).
- Hiểu trực quan vector Gradient chỉ hướng tăng dốc nhất — nên đi ngược hướng Gradient giúp giảm dần sai số về cực tiểu.

*Nguồn bài giảng video: 3Blue1Brown — Deep Learning Chapter 2 (YouTube Embed).*""",
                        "mindmap": "# Bài 3: Gradient Descent\n## Mục tiêu tối ưu\n- Giảm thiểu Cost Function\n## Bước cập nhật\n- Tính Gradient\n- Learning Rate\n- Stochastic / Mini-batch GD",
                    },
                    {
                        "title": "Bài 4: Lan truyền ngược (Backpropagation) & Kiểm tra cuối khóa",
                        "description": "3Blue1Brown Deep Learning Chapter 3 — Backpropagation, intuitively + Quiz cuối khóa.",
                        "video_id": "Ilg3gGewQ5U",
                        "video_duration": 834,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Hiểu trực quan quy tắc dây chuyền (Chain Rule) giúp phân bổ trách nhiệm sai số ngược từ tầng đầu ra về từng trọng số ở các tầng ẩn.
- Nắm lý do dữ liệu gán nhãn sạch (Ground Truth) quyết định trần chất lượng của mô hình AI.

*Nguồn bài giảng video: 3Blue1Brown — Deep Learning Chapter 3 (YouTube Embed).*""",
                        "mindmap": "# Bài 4: Backpropagation\n## Cơ chế\n- Forward Pass -> Tính Loss\n- Backward Pass (Chain Rule)\n- Cập nhật trọng số",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra cuối khóa: Machine Learning & Deep Learning",
            "description": "Đánh giá hiểu biết về đánh giá mô hình, Neural Network, Gradient Descent và Backpropagation (đạt >= 70%).",
            "questions": [
                ("Tại sao tuyệt đối không được dùng tập `test` để chọn trọng số mô hình (như chọn trọng số S/G/L)?", ["Vì tập test có ít cột", "Gây rò rỉ dữ liệu đánh giá (Data Leakage), làm chỉ số đo bị lạc quan giả tạo và không phản ánh khả năng tổng quát", "Vì Python không hỗ trợ", "Tốn ổ cứng"], 1, "Siêu tham số và trọng số chỉ được chọn trên tập `dev`/`validation`; tập `test` chỉ dùng để chấm điểm cuối cùng."),
                ("Chỉ số `NDCG@5` trong hệ thống gợi ý đo lường điều gì?", ["Tốc độ mạng 5 giây", "Chất lượng xếp hạng Top-5 kết quả, thưởng điểm cao hơn khi khóa phù hợp nằm ở thứ hạng đầu", "Số lượng người dùng online", "Dung lượng vector"], 1, "NDCG@5 vừa đo mức độ liên quan (nhãn 0-1-2) vừa xét trọng số vị trí ưu tiên kết quả đứng đầu."),
                ("Mục đích của thí nghiệm bỏ thành phần (Ablation Study) là gì?", ["Xóa mô hình cũ", "Đo mức suy giảm chất lượng khi lược bỏ từng thành phần để chứng minh mỗi thành phần thực sự có ích", "Tăng tốc độ gõ phím", "Nén dữ liệu"], 1, "Ablation Study chứng minh một cách khoa học đóng góp của từng đặc trưng trong mô hình Hybrid."),
                ("Trong Gradient Descent, bước cập nhật trọng số đi theo hướng nào của vector Gradient hàm mất mát?", ["Cùng chiều Gradient", "Ngược chiều Gradient (giảm hàm mất mát)", "Ngẫu nhiên hoàn toàn", "Vuông góc với trục X"], 1, "Gradient chỉ hướng tăng nhanh nhất, do đó cần trừ đi `learning_rate * gradient` để đi xuống cực tiểu."),
                ("Thuật toán Backpropagation sử dụng quy tắc toán học cốt lõi nào để tính đạo hàm qua nhiều tầng mạng?", ["Định lý Pitago", "Quy tắc đạo hàm hàm hợp (Chain Rule)", "Phép chia lấy dư", "Chuỗi Fibonacci"], 1, "Chain Rule cho phép lan truyền gradient hiệu quả từ tầng đầu ra ngược về toàn bộ các trọng số trước đó."),
            ],
        },
        "assignment": {
            "title": "Dự án thực hành: Xây dựng & So sánh Mô hình Gợi ý TF-IDF (M0) vs Hybrid",
            "description": "Cài đặt mô hình gợi ý đơn giản trên tập khóa học và tính chỉ số Precision@5, NDCG@5.",
            "instructions": (
                "1. Dùng `TfidfVectorizer` + `cosine_similarity` gợi ý Top-5 khóa học cho 5 hồ sơ sinh viên.\n"
                "2. Bổ sung điểm khớp kỹ năng thiếu và tính lại bảng xếp hạng.\n"
                "3. So sánh `NDCG@5` giữa hai phiên bản và viết nhận xét ngắn."
            ),
        },
    },

    # ─── 10. AI, LLM & RAG THỰC CHIẾN ─────────────────────────────────────
    {
        "title": "Xây dựng Ứng dụng AI, Large Language Models (LLM) & Hệ thống RAG Thực chiến",
        "category_name": "Trí tuệ nhân tạo",
        "price_vnd": 499000,
        "level": "ADVANCED",
        "language": "vi",
        "thumbnail_video": "sVcwVQRHIc8",
        "description": (
            "Khóa học chuyên sâu dành cho sinh viên muốn xây dựng sản phẩm AI thực tế như Trợ giảng thông minh. "
            "Học từ bản chất LLM (Andrej Karpathy), cơ chế Transformer & Attention (3Blue1Brown), tự code mô hình GPT từ đầu "
            "đến xây dựng hệ thống Retrieval-Augmented Generation (RAG) có trích dẫn nguồn, Vector DB và chống bịa thông tin."
        ),
        "requirements": "Đã nắm vững Python, REST API và kiến thức cơ bản về Machine Learning / Deep Learning.",
        "learning_outcomes": [
            "Hiểu sâu cách huấn luyện, suy luận và giới hạn của Large Language Models (LLM)",
            "Nắm vững kiến trúc Transformer, Self-Attention và Embeddings đa ngôn ngữ",
            "Thiết kế và triển khai hoàn chỉnh pipeline RAG (Chunking, Embedding, Qdrant Vector DB, Retrieval, Grounded Citation)",
        ],
        "tags": ["AI", "LLM", "RAG", "Transformers", "Vector DB", "Python"],
        "sections": [
            {
                "title": "Chương 1: Bản chất Large Language Models & Kiến trúc Transformer",
                "description": "Hiểu sâu bên trong cách LLM hoạt động để thiết kế ứng dụng AI tin cậy.",
                "lessons": [
                    {
                        "title": "Bài 1: Toàn cảnh Large Language Models (LLM) — Pretraining, Fine-tuning & An toàn",
                        "description": "Bài giảng kinh điển của Andrej Karpathy — Intro to Large Language Models.",
                        "video_id": "zjkBMFhNj_g",
                        "video_duration": 3590,
                        "is_preview": True,
                        "content": """## Mục tiêu bài học
- Hiểu 3 giai đoạn tạo nên một LLM hiện đại: Pretraining (dự đoán token tiếp theo), Supervised Fine-Tuning (Assistant) và RLHF.
- Nhận diện các rủi ro bảo mật quan trọng: **Hallucination** (bịa thông tin) và **Prompt Injection** — cùng giải pháp phòng vệ khi triển khai sản phẩm thật.

*Nguồn bài giảng video: Andrej Karpathy — Intro to Large Language Models (YouTube Embed).*""",
                        "mindmap": "# Bài 1: Toàn cảnh LLM\n## Vòng đời huấn luyện\n- Pretraining (Base model)\n- SFT (Instruction tuning)\n- RLHF / Alignment\n## Rủi ro & An toàn\n- Hallucination -> Dùng RAG\n- Prompt Injection -> Sanitize",
                    },
                    {
                        "title": "Bài 2: Kiến trúc Transformer & Cơ chế Self-Attention Trực quan",
                        "description": "3Blue1Brown Deep Learning Chapter 5 & 6 — Transformers & Attention.",
                        "video_id": "wjZofJX0v4M",
                        "video_duration": 1633,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Hiểu cách văn bản được tách thành Token và ánh xạ thành Vector ngữ nghĩa (Embeddings).
- Hiểu trực quan cơ chế **Attention** (Query, Key, Value) giúp mô hình nắm bắt ngữ cảnh xa trong câu văn.

*Nguồn bài giảng video: 3Blue1Brown — Transformers, the tech behind LLMs (YouTube Embed).*""",
                        "mindmap": "# Bài 2: Transformer & Attention\n## Biểu diễn văn bản\n- Tokenization\n- Vector Embeddings\n## Attention\n- Query / Key / Value\n- Context-aware representation",
                    },
                    {
                        "title": "Bài 3: Tự Code mô hình GPT từ đầu bằng Python & PyTorch",
                        "description": "Thực hành code GPT từ số 0 cùng Andrej Karpathy.",
                        "video_id": "kCc8FmEb1nY",
                        "video_duration": 6980,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Đọc hiểu và tự cài đặt từng khối cốt lõi của mô hình ngôn ngữ: Self-Attention Head, Multi-Head Attention, Feed-Forward, Residual Connection và LayerNorm.
- Hiểu vai trò của `temperature` và `top-p` khi sinh câu trả lời.

*Nguồn bài giảng video: Andrej Karpathy — Let's build GPT from scratch (YouTube Embed).*""",
                        "mindmap": "# Bài 3: Build GPT from Scratch\n## Kiến trúc Decoder\n- Multi-Head Attention\n- Feed-Forward & Residual\n- LayerNorm\n## Suy luận\n- Autoregressive decoding\n- Temperature",
                    },
                ],
            },
            {
                "title": "Chương 2: Xây dựng Hệ thống RAG Production (Vector DB & Trích dẫn nguồn)",
                "description": "Kết nối LLM với tri thức riêng của khóa học để trả lời chính xác, có dẫn chứng.",
                "lessons": [
                    {
                        "title": "Bài 4: Xây dựng RAG từ con số 0 — Chunking, Vector Search & Grounded Generation",
                        "description": "Khóa học Learn RAG From Scratch (freeCodeCamp / LangChain) + Quiz cuối khóa.",
                        "video_id": "sVcwVQRHIc8",
                        "video_duration": 9000,
                        "is_preview": False,
                        "content": """## Mục tiêu bài học
- Xây dựng trọn vẹn 2 luồng của RAG:
  1. **Ingestion Pipeline:** Tải PDF/Slide từ MinIO → trích xuất văn bản → chia đoạn (Chunking có overlap) → tạo Embedding đa ngôn ngữ (`paraphrase-multilingual-MiniLM-L12-v2`) → lưu vào **Qdrant Vector DB**.
  2. **Retrieval & Generation:** Tìm Top-K đoạn liên quan nhất theo Cosine Similarity → ghép vào ngữ cảnh prompt → yêu cầu LLM trả lời bám sát tài liệu và **trích dẫn nguồn rõ ràng**.
- Đánh giá độ trung thực (Faithfulness) và phòng chống bịa thông tin khi tài liệu không có câu trả lời.

## Kiến thức cốt lõi
```python
# Nguyên tắc sinh câu trả lời bám sát nguồn (Grounded RAG)
SYSTEM_PROMPT = (
    "Chỉ trả lời dựa trên các đoạn tài liệu được cung cấp bên dưới. "
    "Luôn trích dẫn tên tài liệu/trang nguồn. Nếu không đủ thông tin, hãy nói rõ chưa tìm thấy trong học liệu."
)
```

*Nguồn bài giảng video: freeCodeCamp.org — Learn RAG From Scratch (YouTube Embed).*""",
                        "mindmap": "# Bài 4: Hệ thống RAG Production\n## Ingestion Pipeline\n- MinIO -> Extract -> Chunking\n- Embedding -> Qdrant Vector DB\n## Retrieval & Generation\n- Semantic / Hybrid Search\n- Grounded Prompt + Citation\n- Chống Hallucination",
                    },
                ],
            },
        ],
        "quiz": {
            "title": "Bài kiểm tra cuối khóa: LLM, Transformers & Hệ thống RAG",
            "description": "Đánh giá năng lực xây dựng ứng dụng AI/RAG tin cậy (đạt >= 70%).",
            "questions": [
                ("Lý do chính cần dùng kiến trúc RAG (Retrieval-Augmented Generation) thay vì chỉ hỏi thẳng LLM là gì?", ["Để không cần internet", "Cung cấp tri thức riêng/mới nhất từ tài liệu khóa học, giảm thiểu bịa thông tin (Hallucination) và hỗ trợ trích dẫn nguồn", "Để mô hình chạy không cần GPU", "Để thay thế hoàn toàn cơ sở dữ liệu quan hệ"], 1, "RAG neo câu trả lời của LLM vào các đoạn tài liệu thực tế được truy xuất từ Vector DB."),
                ("Trong pipeline RAG, bước chia đoạn tài liệu (Chunking) có kèm `overlap` nhằm mục đích gì?", ["Làm tăng dung lượng ổ cứng", "Tránh cắt đứt ngữ cảnh quan trọng nằm ở ranh giới giữa hai đoạn liên tiếp", "Mã hóa tài liệu", "Tăng số lượng API call"], 1, "Overlap giữ lại một phần ngữ cảnh giao thoa giúp truy xuất không bị mất ý ở đầu/cuối đoạn."),
                ("Mô hình `paraphrase-multilingual-MiniLM-L12-v2` phù hợp với dự án SmartEdu vì lý do nào?", ["Chỉ hỗ trợ tiếng Anh", "Hỗ trợ đa ngôn ngữ (bao gồm tiếng Việt và tiếng Anh) để so khớp ngữ nghĩa hiệu quả", "Là một cơ sở dữ liệu SQL", "Chỉ dùng để vẽ biểu đồ"], 1, "Học liệu và truy vấn sinh viên CNTT pha trộn Việt–Anh nên cần embedding đa ngôn ngữ."),
                ("Cơ chế Self-Attention trong kiến trúc Transformer cho phép mô hình làm điều gì?", ["Chỉ đọc từ cuối câu", "Cân nhắc mức độ liên quan giữa mọi token với nhau trong ngữ cảnh để hiểu nghĩa chính xác của từ", "Bỏ qua thứ tự từ mà không cần Positional Encoding", "Lưu mật khẩu người dùng"], 1, "Self-Attention giúp mỗi token tổng hợp ngữ cảnh từ các token liên quan khác trong toàn bộ chuỗi."),
                ("Nếu tài liệu truy xuất từ Qdrant KHÔNG chứa thông tin về câu hỏi của học viên, Trợ giảng AI chuẩn mực phải xử lý thế nào?", ["Tự đoán một câu trả lời nghe có vẻ hợp lý", "Nêu rõ không tìm thấy thông tin trong học liệu hiện có thay vì bịa đặt", "Trả về lỗi 500", "Xóa phiên chat"], 1, "Thừa nhận thiếu thông tin là nguyên tắc đạo đức và độ tin cậy quan trọng nhất của AI giáo dục."),
            ],
        },
        "assignment": {
            "title": "Dự án thực hành: Thiết kế Mini Pipeline RAG cho Tài liệu Môn học",
            "description": "Xây dựng script nạp 1 file tài liệu Markdown/PDF vào Vector DB và trả lời 3 câu hỏi kèm trích dẫn nguồn.",
            "instructions": (
                "1. Chia nhỏ tài liệu thành các chunk (chunk_size=500, overlap=80).\n"
                "2. Tạo vector embedding và tìm Top-3 đoạn gần nhất theo Cosine Similarity.\n"
                "3. Sinh câu trả lời kèm danh sách nguồn trích dẫn và kiểm thử 1 câu hỏi ngoài tài liệu để đảm bảo AI không bịa."
            ),
        },
    },
]


async def seed_real_courses(replace_stubs: bool = False) -> None:
    all_courses = [*REAL_COURSES, *EXTRA_REAL_COURSES, *BATCH3_REAL_COURSES]
    now = datetime.utcnow()
    async with async_session_factory() as db:
        # 1. Resolve lecturer (prefer e2e_lecturer@test.com, fallback to any lecturer/admin)
        lecturer = (
            await db.execute(select(User).where(User.email == "e2e_lecturer@test.com"))
        ).scalar_one_or_none()
        if not lecturer:
            lecturer = (
                await db.execute(select(User).where(User.role == "lecturer").limit(1))
            ).scalar_one_or_none()
        if not lecturer:
            lecturer = (
                await db.execute(select(User).where(User.role == "admin").limit(1))
            ).scalar_one_or_none()
        if not lecturer:
            raise RuntimeError("No lecturer or admin user found in database.")

        # 2. Load category map by name
        categories = (await db.execute(select(Category))).scalars().all()
        cat_by_name = {c.name.strip().lower(): c for c in categories}
        fallback_cat = cat_by_name.get("lập trình") or (categories[0] if categories else None)

        # 3. Optionally clean out empty/stub INTERNAL courses (0 videos AND 0 quizzes)
        removed_count = 0
        if replace_stubs:
            real_titles = {spec["title"] for spec in all_courses}
            existing_courses = (
                await db.execute(select(Course).where(Course.offer_type == "INTERNAL"))
            ).scalars().all()
            for course in existing_courses:
                if course.title in real_titles:
                    continue
                vid_count = (
                    await db.execute(
                        select(func.count(Lesson.id))
                        .join(Section, Lesson.section_id == Section.id)
                        .where(
                            Section.course_id == course.id,
                            Lesson.video_url.is_not(None),
                            Lesson.video_url != "",
                        )
                    )
                ).scalar() or 0
                quiz_count = (
                    await db.execute(
                        select(func.count(Quiz.id))
                        .join(Lesson, Quiz.lesson_id == Lesson.id)
                        .join(Section, Lesson.section_id == Section.id)
                        .where(Section.course_id == course.id)
                    )
                ).scalar() or 0
                if vid_count == 0 and quiz_count == 0:
                    await db.delete(course)
                    removed_count += 1
            await db.flush()

        # 4. Upsert all complete real courses
        created_or_updated = 0
        first_course_id: uuid.UUID | None = None
        for idx, spec in enumerate(all_courses):
            cat = cat_by_name.get(spec["category_name"].strip().lower()) or fallback_cat
            existing = (
                await db.execute(select(Course).where(Course.title == spec["title"]))
            ).scalar_one_or_none()

            if existing:
                # Production-safe idempotency: skip if this real course already has videos & quizzes
                existing_vids = (
                    await db.execute(
                        select(func.count(Lesson.id))
                        .join(Section, Lesson.section_id == Section.id)
                        .where(
                            Section.course_id == existing.id,
                            Lesson.video_url.is_not(None),
                            Lesson.video_url != "",
                        )
                    )
                ).scalar() or 0
                existing_quizzes = (
                    await db.execute(
                        select(func.count(Quiz.id))
                        .join(Lesson, Quiz.lesson_id == Lesson.id)
                        .join(Section, Lesson.section_id == Section.id)
                        .where(Section.course_id == existing.id)
                    )
                ).scalar() or 0
                if existing_vids > 0 and existing_quizzes > 0:
                    if first_course_id is None:
                        first_course_id = existing.id
                    continue
                await db.execute(delete(Section).where(Section.course_id == existing.id))
                course = existing
            else:
                course = Course(
                    id=uuid.uuid4(),
                    lecturer_id=lecturer.id,
                    created_at=now - timedelta(days=max(1, len(all_courses) - idx)),
                )
                db.add(course)

            course.lecturer_id = lecturer.id
            course.category_id = cat.id if cat else None
            course.title = spec["title"]
            course.description = spec["description"]
            course.thumbnail_url = yt_thumb(spec["thumbnail_video"])
            course.price_vnd = spec["price_vnd"]
            course.status = "published"
            course.level = spec["level"]
            course.language = spec["language"]
            course.requirements = spec["requirements"]
            course.learning_outcomes = "\n".join(spec["learning_outcomes"])
            course.tags = ", ".join(spec["tags"])
            course.offer_type = "INTERNAL"
            course.approval_status = "approved"
            course.source_url = None
            course.rating_avg = 5
            course.rating_count = 12 + idx * 3
            course.view_count = 120 + idx * 25
            course.updated_at = now
            await db.flush()

            if first_course_id is None:
                first_course_id = course.id

            last_lesson: Lesson | None = None
            for s_idx, sec_spec in enumerate(spec["sections"]):
                section = Section(
                    id=uuid.uuid4(),
                    course_id=course.id,
                    title=sec_spec["title"],
                    description=sec_spec["description"],
                    order_index=s_idx,
                    created_at=now,
                    updated_at=now,
                )
                db.add(section)
                await db.flush()

                for l_idx, les_spec in enumerate(sec_spec["lessons"]):
                    lesson = Lesson(
                        id=uuid.uuid4(),
                        section_id=section.id,
                        title=les_spec["title"],
                        description=les_spec["description"],
                        type="VIDEO",
                        video_url=yt_embed(les_spec["video_id"]),
                        video_duration=les_spec["video_duration"],
                        content=les_spec["content"],
                        mindmap_markdown=les_spec["mindmap"],
                        order_index=l_idx,
                        is_preview=bool(les_spec.get("is_preview", False)),
                        is_active=True,
                        created_at=now,
                        updated_at=now,
                    )
                    db.add(lesson)
                    last_lesson = lesson

            await db.flush()

            # Attach graded Quiz & Assignment to the final lesson of each course
            if last_lesson is not None:
                q_spec = spec["quiz"]
                quiz = Quiz(
                    id=uuid.uuid4(),
                    lesson_id=last_lesson.id,
                    title=q_spec["title"],
                    description=q_spec["description"],
                    passing_score=70,
                    duration_mins=15,
                    max_attempts=5,
                    is_active=True,
                    created_at=now,
                    updated_at=now,
                )
                db.add(quiz)
                await db.flush()

                for q_idx, (q_text, options, correct_idx, explanation) in enumerate(q_spec["questions"]):
                    question = Question(
                        id=uuid.uuid4(),
                        quiz_id=quiz.id,
                        question_text=q_text,
                        type="MULTIPLE_CHOICE",
                        points=20,
                        explanation=explanation,
                        order_index=q_idx,
                        created_at=now,
                    )
                    db.add(question)
                    await db.flush()

                    for a_idx, opt_text in enumerate(options):
                        db.add(
                            Answer(
                                id=uuid.uuid4(),
                                question_id=question.id,
                                answer_text=opt_text,
                                is_correct=(a_idx == correct_idx),
                                order_index=a_idx,
                                created_at=now,
                            )
                        )

                a_spec = spec["assignment"]
                db.add(
                    Assignment(
                        id=uuid.uuid4(),
                        lesson_id=last_lesson.id,
                        title=a_spec["title"],
                        description=a_spec["description"],
                        instructions=a_spec["instructions"],
                        deadline=now + timedelta(days=30),
                        max_score=100,
                        allow_resubmit=True,
                        max_resubmits=3,
                        created_at=now,
                        updated_at=now,
                    )
                )

            created_or_updated += 1

        # 5. Ensure e2e_student@test.com is enrolled in Course #1 (free CS50P Python)
        student = (
            await db.execute(select(User).where(User.email == "e2e_student@test.com"))
        ).scalar_one_or_none()
        if student and first_course_id:
            existing_enr = (
                await db.execute(
                    select(Enrollment).where(
                        Enrollment.student_id == student.id,
                        Enrollment.course_id == first_course_id,
                    )
                )
            ).scalar_one_or_none()
            if not existing_enr:
                db.add(
                    Enrollment(
                        id=uuid.uuid4(),
                        student_id=student.id,
                        course_id=first_course_id,
                        payment_amount_vnd=0,
                        payment_status="completed",
                        status="active",
                        enrolled_at=now,
                    )
                )

        await db.commit()
        print(
            f"Seeded {created_or_updated} complete real courses "
            f"(removed {removed_count} empty stub courses)."
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed 10 complete real courses with verified YouTube lectures.")
    parser.add_argument(
        "--replace-stubs",
        action="store_true",
        help="Remove existing INTERNAL courses that have 0 videos and 0 quizzes.",
    )
    args = parser.parse_args()
    asyncio.run(seed_real_courses(replace_stubs=args.replace_stubs))


if __name__ == "__main__":
    main()
