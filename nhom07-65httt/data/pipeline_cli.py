import argparse
import json
from pathlib import Path

from pipeline.baseline import analyze_csv, write_baseline_report
from pipeline.config import load_settings, resolve_path
from pipeline.console import configure_utf8_console
from pipeline.database_loader import load_release
from pipeline.raw_ingest import ingest_internal_seed, ingest_legacy_csv
from pipeline.release import create_release
from pipeline.robots_audit import audit_robots
from pipeline.skill_mapping import taxonomy_version
from pipeline.storage import display_path
from pipeline.transform import transform_batch
from pipeline.verification import create_sample, score_sheet


def _latest_batch(root: Path) -> Path:
    if not root.exists():
        raise FileNotFoundError(f"Không tìm thấy thư mục lô dữ liệu: {root}")
    batches = sorted(path for path in root.iterdir() if path.is_dir() and not path.name.startswith("."))
    if not batches:
        raise FileNotFoundError(f"Không có lô dữ liệu nào trong {root}")
    return batches[-1]


def main(argv=None):
    configure_utf8_console()
    parser = argparse.ArgumentParser(description="Pipeline xử lý dữ liệu khóa học SmartEdu chạy ngoại tuyến")
    parser.add_argument("--config", default="config.yaml")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("audit", help="Báo cáo baseline cho CSV hiện có, không truy cập mạng")
    robots = subparsers.add_parser("robots-audit", help="Kiểm toán bản chụp robots.txt đã lưu, không truy cập mạng")
    robots.add_argument("--snapshot", help="Đường dẫn bản chụp robots.txt (mặc định lấy từ config)")
    ingest = subparsers.add_parser("ingest", help="Tạo lô dữ liệu gốc bất biến")
    ingest.add_argument("--source", choices=["legacy", "internal"], default="legacy", help="legacy = CSV Udemy cũ, internal = bộ khóa học nội bộ")
    transform = subparsers.add_parser("transform", help="Chuẩn hóa, ánh xạ kỹ năng, khử trùng 2 tầng và gắn cờ chất lượng")
    transform.add_argument("--batch-id")
    release = subparsers.add_parser("release", help="Đóng gói dataset_version từ các bản ghi đã duyệt")
    release.add_argument("--batch-id", nargs="+", help="Một hoặc nhiều lô approved; bỏ trống = tất cả")
    release.add_argument("--version")
    db_load = subparsers.add_parser("db-load", help="Kiểm tra bản phát hành; thêm --write để nạp vào database")
    db_load.add_argument("--version", required=True)
    db_load.add_argument("--write", action="store_true", help="Nạp thật bằng adapter trong config (sqlite)")
    sample = subparsers.add_parser("verify-sample", help="Tạo phiếu kiểm chứng thủ công từ các lô staging")
    sample.add_argument("--batch-id", nargs="+", required=True)
    sample.add_argument("--size", type=int, default=30)
    sample.add_argument("--seed", type=int, default=20261217)
    sample.add_argument("--name", default="verification", help="Thư mục con trong reports/ chứa phiếu")
    score = subparsers.add_parser("verify-score", help="Chấm phiếu kiểm chứng thủ công đã điền")
    score.add_argument("--sheet", default="datasets/reports/verification/sheet.csv")
    score.add_argument("--allow-incomplete", action="store_true", help="Cho phép chấm khi còn dòng chưa điền (báo cáo tạm)")
    args = parser.parse_args(argv)

    settings, root = load_settings(args.config)
    paths = settings.get("paths", {})
    sources = settings.get("sources", {})
    legacy_csv = resolve_path(root, sources.get("legacy_csv"), "datasets/udemy_courses.csv")
    raw_root = resolve_path(root, paths.get("raw"), "datasets/raw")
    staging_root = resolve_path(root, paths.get("staging"), "datasets/staging")
    approved_root = resolve_path(root, paths.get("approved"), "datasets/approved")
    releases_root = resolve_path(root, paths.get("releases"), "datasets/releases")
    reports_root = resolve_path(root, paths.get("reports"), "datasets/reports")
    internal_seed = resolve_path(root, paths.get("internal_seed"), "datasets/internal/courses.json")
    taxonomy_path = resolve_path(root, paths.get("taxonomy"))

    if args.command == "audit":
        stats = analyze_csv(legacy_csv)
        output = reports_root / "baseline.md"
        write_baseline_report(stats, output)
        result = {"report": display_path(output), **{key: stats[key] for key in ("rows", "duplicate_urls", "duplicate_ids", "invalid_shapes")}}
    elif args.command == "robots-audit":
        snapshot = Path(args.snapshot) if args.snapshot else resolve_path(root, (sources.get("udemy") or {}).get("robots_snapshot"))
        if snapshot is None:
            raise ValueError("Chưa cấu hình sources.udemy.robots_snapshot và không truyền --snapshot")
        summary = audit_robots(snapshot, (settings.get("crawler") or {}).get("user_agent", "PublicCourseResearch/1.0"), reports_root / "robots.md")
        result = {"report": display_path(reports_root / "robots.md"), "results": summary["results"]}
    elif args.command == "ingest":
        if args.source == "internal":
            batch_id, batch_dir = ingest_internal_seed(internal_seed, raw_root)
        else:
            batch_id, batch_dir = ingest_legacy_csv(legacy_csv, raw_root)
        result = {"batch_id": batch_id, "raw_dir": display_path(batch_dir), "source_file_preserved": True}
    elif args.command == "transform":
        batch = raw_root / args.batch_id if args.batch_id else _latest_batch(raw_root)
        result = transform_batch(batch, staging_root, approved_root, reports_root, taxonomy_path)
    elif args.command == "release":
        version = args.version or settings.get("project", {}).get("dataset_version", "0.1.0")
        result = create_release(approved_root, releases_root, version, args.batch_id, settings.get("project", {}).get("reviewer"), taxonomy_version(taxonomy_path))
    elif args.command == "db-load":
        database = dict(settings.get("database", {}))
        result = load_release(releases_root / args.version, database, dry_run=not args.write, project_root=root)
        if args.write:
            (reports_root / f"db_load_{args.version}.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    elif args.command == "verify-sample":
        files = [staging_root / batch_id / "courses.jsonl" for batch_id in args.batch_id]
        result = create_sample(files, reports_root / args.name / "sheet.csv", args.size, args.seed)
    elif args.command == "verify-score":
        sheet = Path(args.sheet)
        if not sheet.is_absolute():
            sheet = root / sheet
        result = score_sheet(sheet, sheet.with_name("result.md"), args.allow_incomplete)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
