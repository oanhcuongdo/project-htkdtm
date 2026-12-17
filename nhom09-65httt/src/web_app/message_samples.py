"""Đọc mẫu nội dung từ dữ liệu dự án, không truy cập nguồn bên ngoài."""

import csv
from pathlib import Path


def load_collected_samples(src_dir: Path) -> dict[str, list[dict[str, str]]]:
    samples: dict[str, list[dict[str, str]]] = {"Tin nhắn ": [], "Bài báo ": []}
    sources = [
        ("Tin nhắn ", src_dir / "data/message/vietnamese_scam_messages_candidates.csv"),
        ("Bài báo ", src_dir / "data/nlp/news_articles_predicted.csv"),
    ]
    for category, path in sources:
        if not path.exists():
            continue
        seen: set[str] = set()
        with path.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                if category == "Tin nhắn ":
                    if row.get("source_type") in {"synthetic", "synthetic_train"}:
                        continue
                    if row.get("verification_status") not in {"verified", "source_labeled"}:
                        continue
                    content = (row.get("text") or "").strip()
                    sample_id = row.get("message_id", "")
                    origin = row.get("source_type", "")
                    source = "Tin trích từ báo chí" if origin == "news" else origin
                    if origin == "public_dataset":
                        source = "Bộ dữ liệu vietnamese_sms_dataset (nhãn do tác giả nguồn gán)"
                    title = " ".join(content.split())[:100]
                else:
                    if row.get("is_duplicate", "").lower() in {"true", "1"}:
                        continue
                    content = (row.get("clean_content") or "").strip()
                    sample_id = row.get("article_id", "")
                    source = row.get("publisher", "")
                    title = (row.get("title") or " ".join(content.split())[:100]).strip()
                fingerprint = " ".join(content.split()).casefold()
                if len(content) < 10 or fingerprint in seen:
                    continue
                seen.add(fingerprint)
                samples[category].append({
                    "id": sample_id,
                    "title": title,
                    "text": content,
                    "source": source,
                })
    return samples
