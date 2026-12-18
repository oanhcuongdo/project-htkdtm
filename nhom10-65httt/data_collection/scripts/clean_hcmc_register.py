"""
Tiền xử lý danh mục cơ sở lưu trú TP. Hồ Chí Minh - Trịnh Thị Vân (nhom10-65httt)

Nguồn:  ../src/backend/data/hcmc-lodging-register.json
        (Sở Du lịch TP.HCM qua Cổng dữ liệu mở TP.HCM, CC0, cập nhật 22/04/2025)

Ghi:    processed/hcmc_hotels_clean.csv      danh sách cơ sở sau làm sạch, mỗi tên một dòng
        processed/hcmc_duplicates.csv        các dòng bị gộp vì trùng tên
        processed/hcmc_cleaning_log.md       nhật ký xử lý, thống kê chất lượng dữ liệu

Chạy tại thư mục data_collection:
    python scripts/clean_hcmc_register.py
Chỉ cần thư viện chuẩn của Python (không cần cài thêm).
"""
from pathlib import Path
from collections import Counter, defaultdict
import csv
import json
import re
import unicodedata

BASE = Path(__file__).resolve().parent.parent
SOURCE = BASE.parent / "src" / "backend" / "data" / "hcmc-lodging-register.json"
OUT = BASE / "processed"
OUT.mkdir(exist_ok=True)

PREFIXES = ["khách sạn", "khach san", "hotel"]


def clean_text(value):
    """Chuẩn hóa Unicode NFC, bỏ khoảng trắng đầu/cuối và khoảng trắng kép."""
    if value is None:
        return ""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(value))).strip()


def name_key(name):
    """Khóa so khớp: chữ thường, giống cách import-hcmc-hotels.js loại trùng."""
    return clean_text(name).lower()


def brand_key(name):
    """Khóa so khớp mềm: bỏ tiền tố 'Khách sạn'/'Hotel' và dấu câu để phát hiện tên gần trùng."""
    key = name_key(name)
    for p in PREFIXES:
        if key.startswith(p + " "):
            key = key[len(p) + 1:]
    return re.sub(r"[^\w ]", "", key).strip()


def display_name(name):
    """Tên hiển thị: viết hoa chữ cái đầu mỗi từ thay cho chữ in hoa toàn bộ."""
    return " ".join(w if any(c.isdigit() for c in w) else w.capitalize() for w in clean_text(name).split(" "))


data = json.loads(SOURCE.read_text(encoding="utf-8"))
meta, records = data["metadata"], data["records"]
n_rows = len(records)

issues = Counter()
groups = defaultdict(list)
for i, r in enumerate(records, start=1):
    raw = r.get("tenCoSoLuuTruDuLich")
    if raw is None or clean_text(raw) == "":
        issues["Thiếu tên cơ sở"] += 1
        continue
    if raw != clean_text(raw):
        issues["Tên có khoảng trắng thừa"] += 1
    if not clean_text(r.get("trucThuoc")):
        issues["Thiếu đơn vị chủ quản (trucThuoc)"] += 1
    groups[name_key(raw)].append((i, r))

clean_rows, dup_rows = [], []
for key, items in groups.items():
    first_idx, first = items[0]
    name = clean_text(first["tenCoSoLuuTruDuLich"])
    clean_rows.append({
        "name": name,
        "display_name": display_name(name),
        "city": "TP. Hồ Chí Minh",
        "parent_company": clean_text(first.get("trucThuoc")),
        "type": clean_text(first.get("moTa")),
        "source_row": first_idx,
        "duplicate_count": len(items) - 1,
        "source_name": meta["source"],
        "source_updated_at": meta["source_updated_at"],
    })
    for idx, r in items[1:]:
        dup_rows.append({"source_row": idx, "name": clean_text(r["tenCoSoLuuTruDuLich"]),
                         "kept_row": first_idx, "reason": "Trùng tên (không phân biệt hoa thường)"})

# Gần trùng: khác khóa chính nhưng giống nhau sau khi bỏ tiền tố/dấu câu -> chỉ gắn cờ, không gộp
by_brand = defaultdict(list)
for row in clean_rows:
    by_brand[brand_key(row["name"])].append(row["name"])
near_dups = {k: v for k, v in by_brand.items() if len(v) > 1}
for row in clean_rows:
    row["near_duplicate_flag"] = int(brand_key(row["name"]) in near_dups)

clean_rows.sort(key=lambda r: r["name"])
fields = list(clean_rows[0].keys())
with open(OUT / "hcmc_hotels_clean.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(clean_rows)
with open(OUT / "hcmc_duplicates.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=["source_row", "name", "kept_row", "reason"])
    w.writeheader()
    w.writerows(dup_rows)

types = Counter(r["type"] for r in clean_rows)
with open(OUT / "hcmc_cleaning_log.md", "w", encoding="utf-8") as f:
    f.write("# Nhật ký tiền xử lý: danh mục cơ sở lưu trú TP.HCM\n\n")
    f.write(f"- Nguồn: {meta['source']}\n- Đường dẫn: {meta['source_catalog_url']}\n")
    f.write(f"- Ngày cập nhật nguồn: {meta['source_updated_at']}\n- Ngày lấy snapshot: {meta['retrieved_at']}\n")
    f.write(f"- Giấy phép: {meta['license']}\n\n")
    f.write("## Kết quả\n\n| Chỉ số | Giá trị |\n| :--- | :-: |\n")
    f.write(f"| Số dòng nguồn | {n_rows} |\n| Số cơ sở sau loại trùng | {len(clean_rows)} |\n")
    f.write(f"| Số dòng trùng đã gộp | {len(dup_rows)} |\n")
    f.write(f"| Nhóm tên gần trùng (gắn cờ, chưa gộp) | {len(near_dups)} |\n\n")
    f.write("## Vấn đề chất lượng phát hiện\n\n| Vấn đề | Số dòng |\n| :--- | :-: |\n")
    for k, v in issues.most_common() or [("Không phát hiện", 0)]:
        f.write(f"| {k} | {v} |\n")
    f.write("\n## Phân loại cơ sở\n\n| Loại (moTa) | Số cơ sở |\n| :--- | :-: |\n")
    for k, v in types.most_common():
        f.write(f"| {k} | {v} |\n")
    if near_dups:
        f.write("\n## Tên gần trùng cần kiểm tra thủ công\n\n")
        for names in near_dups.values():
            f.write(f"- {' / '.join(names)}\n")
    f.write("\n## Quy tắc xử lý\n\n")
    f.write("1. Chuẩn hóa Unicode NFC, bỏ khoảng trắng đầu/cuối và khoảng trắng kép trong tên.\n")
    f.write("2. Loại trùng theo tên không phân biệt hoa thường, giữ dòng xuất hiện đầu tiên "
            "(cùng quy tắc với `src/backend/import-hcmc-hotels.js`).\n")
    f.write("3. Tên chỉ khác tiền tố \"Khách sạn\"/\"Hotel\" hoặc dấu câu được gắn cờ `near_duplicate_flag`, "
            "không tự gộp vì có thể là hai cơ sở khác nhau.\n")
    f.write("4. Không suy ra địa chỉ, hạng sao, giá phòng, doanh thu hay công suất: nguồn không có các trường này.\n")

print(f"{n_rows} dòng nguồn -> {len(clean_rows)} cơ sở, {len(dup_rows)} dòng trùng, {len(near_dups)} nhóm gần trùng.")
