"""
Chuyển giá phòng thu thập thủ công sang định dạng nạp vào Supabase - Trịnh Thị Vân (nhom10-65httt)

Đọc:  raw/price_collection.xlsx   (các dòng đã điền giá thực tế)
Ghi:  processed/prices.json       đúng định dạng của src/backend/ingest-prices.js

Nạp vào Supabase (cần src/backend/.env có SUPABASE_SERVICE_ROLE_KEY, do nhóm trưởng giữ):
    cd ../src/backend
    npm run ingest -- ../../data_collection/processed/prices.json

Chạy tại thư mục data_collection:
    pip install openpyxl
    python scripts/xlsx_to_ingest_json.py
"""
from pathlib import Path
from datetime import datetime, date
import json
import re
import openpyxl

BASE = Path(__file__).resolve().parent.parent
SRC = BASE / "raw" / "price_collection.xlsx"
OUT = BASE / "processed" / "prices.json"


def money(v):
    if v is None:
        return None
    digits = re.sub(r"[^\d]", "", str(v).split(".")[0] if isinstance(v, float) else str(v))
    return int(digits) if digits else None


def iso_date(v):
    if v in (None, ""):
        return None
    if isinstance(v, (datetime, date)):
        return v.strftime("%Y-%m-%d")
    s = str(v).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except ValueError:
            pass
    return None


ws = openpyxl.load_workbook(SRC, data_only=True)["price_collection"]
header = [c.value for c in ws[1]]
rows, skipped = [], 0
for values in ws.iter_rows(min_row=2, values_only=True):
    r = dict(zip(header, values))
    price, tax = money(r.get("price")), money(r.get("taxFee")) or 0
    if not r.get("hotel") or not r.get("roomType") or not price:
        skipped += 1
        continue
    observed = iso_date(r.get("observedDate"))
    rows.append({
        "hotel_name": str(r["hotel"]).strip(),
        "room_type": str(r["roomType"]).strip(),
        "price": price + tax,                       # giá đã gồm thuế/phí để so sánh công bằng
        "currency": "VND",
        "stay_date": iso_date(r.get("stayDate")),
        "captured_at": f"{observed}T12:00:00+07:00" if observed else None,
        "source_name": str(r.get("channel") or "Thu thập thủ công").strip(),
        "source_url": (str(r["url"]).strip() if r.get("url") else None),
    })

OUT.parent.mkdir(exist_ok=True)
OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"{len(rows)} bản ghi giá -> {OUT.name}; bỏ qua {skipped} dòng chưa điền giá.")
