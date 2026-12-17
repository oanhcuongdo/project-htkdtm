"""Offline audit of a saved robots.txt snapshot against the URL patterns the crawler uses."""
import json
from pathlib import Path

from scraper.robots import RobotsGuard, evaluate

from .storage import display_path, sha256_file, utc_now


# (description, URL) pairs that represent every kind of request the crawler can make.
CRAWLER_URLS = (
    ("Sitemap gốc (chế độ sitemap)", "https://www.udemy.com/sitemap.xml"),
    ("Trang khóa học đã chuẩn hóa (không query)", "https://www.udemy.com/course/python-basics/"),
    ("Trang khóa học có tham số theo dõi", "https://www.udemy.com/course/python-basics/?ref=campaign"),
    ("Trang danh sách có phân trang (chế độ listing)", "https://www.udemy.com/courses/?p=2"),
    ("Trang danh sách có bộ lọc/sắp xếp", "https://www.udemy.com/courses/development/?sort=popularity"),
    ("API khóa học", "https://www.udemy.com/api-2.0/courses/"),
    ("Popup đánh giá khóa học", "https://www.udemy.com/course/reviews-popup/"),
    ("Bài giảng bên trong khóa học", "https://www.udemy.com/lecture/123/"),
)


def audit_robots(snapshot: Path, user_agent: str, output: Path) -> dict:
    if not snapshot.exists():
        raise FileNotFoundError(f"Không tìm thấy bản chụp robots.txt: {snapshot}")
    meta_path = snapshot.with_suffix(".meta.json")
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    guard = RobotsGuard("https://www.udemy.com/", user_agent)
    guard.load_text(snapshot.read_text(encoding="utf-8"))
    results = []
    for label, url in CRAWLER_URLS:
        allowed, rule = evaluate(guard.group, url)
        results.append({"label": label, "url": url, "allowed": allowed, "rule": rule})
    summary = {
        "snapshot": display_path(snapshot),
        "snapshot_sha256": sha256_file(snapshot),
        "fetched_at": meta.get("fetched_at"),
        "user_agent": user_agent,
        "sitemaps": guard.sitemaps,
        "crawl_delay": guard.crawl_delay,
        "results": results,
        "generated_at": utc_now(),
    }
    lines = [
        "# Kiểm toán robots.txt nguồn Udemy",
        "",
        f"Thời điểm tạo: {summary['generated_at']}",
        "",
        f"- Bản chụp: `{snapshot.name}` (tải lúc {summary['fetched_at'] or 'không rõ'})",
        f"- SHA-256: `{summary['snapshot_sha256']}`",
        f"- User-agent kiểm tra: `{user_agent}` (áp dụng nhóm `User-agent: *`)",
        f"- Sitemap khai báo: {', '.join(guard.sitemaps) or 'không có'}",
        f"- Crawl-delay cho nhóm này: {guard.crawl_delay if guard.crawl_delay is not None else 'không khai báo'} (crawler dùng tối thiểu `request_delay` trong cấu hình)",
        "",
        "## Kết quả theo loại URL crawler có thể gọi",
        "",
        "| Loại URL | URL ví dụ | Kết quả | Quy tắc khớp |",
        "|---|---|---|---|",
    ]
    for item in results:
        verdict = "Cho phép" if item["allowed"] else "**Chặn**"
        lines.append(f"| {item['label']} | `{item['url']}` | {verdict} | {('`' + item['rule'] + '`') if item['rule'] else 'Không có quy tắc khớp (mặc định cho phép)'} |")
    lines.extend([
        "",
        "## Kết luận",
        "",
        "- Crawler chỉ gửi URL khóa học đã bỏ query (`/course/<slug>/`) và sitemap; cả hai đều được robots cho phép.",
        "- URL có query bị chặn bởi `Disallow: /*?`, trừ phân trang `?p=` được mở bằng `Allow: /*?p=`. Bộ so khớp tự viết hỗ trợ ký tự đại diện theo RFC 9309; `urllib.robotparser` của Python không hỗ trợ nên không được dùng.",
        "- **Robots.txt chỉ là hướng dẫn kỹ thuật, không phải giấy phép.** Điều khoản sử dụng Udemy hạn chế truy cập tự động, nên crawler vẫn bị khóa (`source_authorized: false`) cho đến khi có văn bản cho phép hoặc API được phê duyệt. Xem `datasets/sources.md`.",
        "",
    ])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines), encoding="utf-8")
    return summary
