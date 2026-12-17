import copy
from contextlib import closing
import csv
import json
import sqlite3
import unittest
from pathlib import Path

from pipeline.cleaner import clean_text, normalize_plain_text
from pipeline.database_loader import load_into_sqlite, load_release
from pipeline.normalize import duration_to_minutes, normalize_course, normalize_language
from pipeline.quality_check import check_quality
from pipeline.raw_ingest import ingest_internal_seed
from pipeline.release import create_release, validate_approved
from pipeline.robots_audit import audit_robots
from pipeline.skill_mapping import load_taxonomy, map_skills
from pipeline.storage import read_jsonl
from pipeline.transform import transform_batch
from pipeline.verification import create_sample, score_sheet
from scraper.robots import RobotsGuard, evaluate, parse_robots, select_group
from test_pipeline import raw_record, workspace_tempdir


DATA_ROOT = Path(__file__).parents[1]
SEED = DATA_ROOT / "datasets" / "internal" / "courses.json"
TAXONOMY = DATA_ROOT.parent / "taxonomy" / "skills.json"
ROBOTS_SNAPSHOT = DATA_ROOT / "datasets" / "sources" / "udemy" / "robots_2026-12-17.txt"


def internal_course(**overrides):
    course = copy.deepcopy(json.loads(SEED.read_text(encoding="utf-8"))["courses"][0])
    course.update(overrides)
    return {"source_name": "smartedu_internal", "raw_payload": course, "ingestion_kind": "internal_seed"}


def checked_internal(**overrides):
    record = map_skills(normalize_course(internal_course(**overrides)), load_taxonomy(TAXONOMY))
    return check_quality(record)


class NormalizationExtrasTests(unittest.TestCase):
    def test_iso_duration_and_language_tags(self):
        self.assertEqual(duration_to_minutes("PT60H34M"), 3634)
        self.assertEqual(duration_to_minutes("PT45M"), 45)
        self.assertIsNone(duration_to_minutes("P"))
        self.assertEqual(normalize_language("en-US"), "en")
        self.assertEqual(normalize_language("English"), "en")
        self.assertIsNone(normalize_language("Klingon"))

    def test_plain_text_keeps_angle_brackets_that_clean_text_strips(self):
        self.assertIsNone(clean_text("<main>"))
        self.assertEqual(normalize_plain_text("  <main>  element "), "<main> element")
        self.assertEqual(normalize_plain_text("Cà phê"), "Cà phê")

    def test_internal_quiz_options_survive_normalization(self):
        quiz = [{"question": "Which element marks navigation?", "options": ["<nav>", "<b>", "<i>", "<u>"], "answer_index": 0, "explanation": "nav is a landmark."}]
        record = normalize_course(internal_course(quiz=quiz))
        self.assertEqual(record["quiz"][0]["options"], ["<nav>", "<b>", "<i>", "<u>"])
        self.assertEqual(record["offer_type"], "INTERNAL")
        self.assertIsNone(record["canonical_url"])


class TaxonomyTests(unittest.TestCase):
    def test_shared_taxonomy_maps_every_internal_skill_to_a_skill_id(self):
        taxonomy = load_taxonomy(TAXONOMY)
        for course in json.loads(SEED.read_text(encoding="utf-8"))["courses"]:
            record = map_skills(normalize_course({"raw_payload": course, "ingestion_kind": "internal_seed"}), taxonomy)
            self.assertIsNone(record["unmapped_skills"], course["course_id"])
            self.assertEqual(len(record["skill_ids"]), len(record["skills"]), course["course_id"])

    def test_inference_matches_whole_words_and_skips_short_aliases(self):
        taxonomy = [{"skill_id": "ai", "name": "AI literacy", "aliases": ["AI"], "keywords": ["AI"]},
                    {"skill_id": "python-programming", "name": "Python", "aliases": ["Py"], "keywords": ["Python", "Py"]}]
        record = map_skills(normalize_course(raw_record(skills="", title="Maintain happy pets", description="")), taxonomy)
        self.assertIsNone(record["inferred_skills"])
        record = map_skills(normalize_course(raw_record(skills="", title="Learn Python today", description="")), taxonomy)
        self.assertEqual(record["inferred_skills"][0]["evidence"], ["Python"])

    def test_unknown_direct_skill_is_kept_and_flagged(self):
        record = checked_internal(skills=["Python", "Underwater basket weaving"])
        self.assertEqual(record["unmapped_skills"], ["Underwater basket weaving"])
        self.assertIn("unmapped_skills", record["quality_flags"])
        self.assertEqual(record["quality_status"], "needs_review")


class InternalQualityTests(unittest.TestCase):
    def test_complete_internal_course_is_approved_without_url(self):
        record = checked_internal()
        self.assertEqual(record["quality_flags"], [])
        self.assertEqual(record["quality_status"], "approved_candidate")
        self.assertTrue(validate_approved(record)[0])

    def test_missing_or_invalid_quiz_and_lessons_are_flagged(self):
        self.assertIn("missing_quiz", checked_internal(quiz=[])["quality_flags"])
        course = json.loads(SEED.read_text(encoding="utf-8"))["courses"][0]
        bad_answer = copy.deepcopy(course["quiz"])
        bad_answer[0]["answer_index"] = 4
        self.assertIn("invalid_quiz", checked_internal(quiz=bad_answer)["quality_flags"])
        duplicate_options = copy.deepcopy(course["quiz"])
        duplicate_options[1]["options"][1] = duplicate_options[1]["options"][0]
        self.assertIn("invalid_quiz", checked_internal(quiz=duplicate_options)["quality_flags"])
        self.assertIn("invalid_quiz", checked_internal(quiz=course["quiz"][:9])["quality_flags"])
        self.assertIn("insufficient_lessons", checked_internal(lessons=course["lessons"][:1])["quality_flags"])
        no_activity = copy.deepcopy(course["lessons"])
        no_activity[0]["activities"] = []
        self.assertIn("incomplete_lesson", checked_internal(lessons=no_activity)["quality_flags"])

    def test_price_without_currency_needs_review(self):
        record = checked_internal(price_amount=199000, price_currency=None)
        self.assertIn("price_without_currency", record["quality_flags"])

    def test_external_record_without_url_is_not_releasable(self):
        record = check_quality(map_skills(normalize_course(raw_record()), None))
        record["canonical_url"] = None
        self.assertFalse(validate_approved(record)[0])


class InternalPipelineTests(unittest.TestCase):
    def test_internal_seed_flows_from_raw_to_release(self):
        with workspace_tempdir() as root:
            batch_id, batch_dir = ingest_internal_seed(SEED, root / "raw")
            self.assertTrue(batch_id.startswith("internal-"))
            manifest = json.loads((batch_dir / "manifest.json").read_text(encoding="utf-8"))
            seed_count = len(json.loads(SEED.read_text(encoding="utf-8"))["courses"])
            self.assertEqual(manifest["successful_records"], seed_count)
            with self.assertRaises(FileExistsError):
                from pipeline.storage import write_jsonl_new
                write_jsonl_new(batch_dir / "records.jsonl", [])  # raw batches are immutable
            summary = transform_batch(batch_dir, root / "staging", root / "approved", root / "reports", TAXONOMY)
            self.assertEqual(summary["approved_candidates"], seed_count)
            self.assertEqual(summary["quality_flag_counts"], {})
            metadata = create_release(root / "approved", root / "releases", "0.1.0", [batch_id], "tester", "2026.12.1")
            self.assertEqual(metadata["release_status"], "RELEASED")
            self.assertEqual(metadata["content_statistics"]["quiz_questions"], seed_count * 10)
            released = list(read_jsonl(root / "releases" / "0.1.0" / "courses.jsonl"))
            self.assertTrue(all(record["dataset_version"] == "0.1.0" for record in released))
            with self.assertRaises(FileExistsError):
                create_release(root / "approved", root / "releases", "0.1.0", [batch_id])
            with self.assertRaises(ValueError):
                create_release(root / "approved", root / "releases", "v1", [batch_id])

    def test_sqlite_load_is_idempotent_and_detects_tampering(self):
        with workspace_tempdir() as root:
            batch_id, batch_dir = ingest_internal_seed(SEED, root / "raw")
            transform_batch(batch_dir, root / "staging", root / "approved", root / "reports", TAXONOMY)
            create_release(root / "approved", root / "releases", "0.1.0", [batch_id])
            config = {"adapter": "sqlite", "path": str(root / "db.sqlite")}
            first = load_release(root / "releases" / "0.1.0", config, dry_run=False)
            second = load_release(root / "releases" / "0.1.0", config, dry_run=False)
            self.assertEqual(first["row_counts"], second["row_counts"])
            self.assertEqual(second["rows_inserted"], 0)
            with closing(sqlite3.connect(root / "db.sqlite")) as connection:
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM courses").fetchone()[0], first["records_written"])
                self.assertEqual(connection.execute("SELECT is_active FROM dataset_versions WHERE version_tag = '0.1.0'").fetchone()[0], 1)
            release_file = root / "releases" / "0.1.0" / "courses.jsonl"
            release_file.write_text(release_file.read_text(encoding="utf-8") + "\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_release(root / "releases" / "0.1.0", config, dry_run=False)

    def test_sqlite_load_rolls_back_whole_release_on_error(self):
        with workspace_tempdir() as root:
            good = checked_internal()
            bad = checked_internal(course_id="internal:broken", source_course_id="broken")
            bad["lessons"][0]["title"] = None  # violates NOT NULL in lessons
            with self.assertRaises(sqlite3.IntegrityError):
                load_into_sqlite([good, bad], {}, "9.9.9", root / "db.sqlite")
            with closing(sqlite3.connect(root / "db.sqlite")) as connection:
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM courses").fetchone()[0], 0)
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM dataset_versions").fetchone()[0], 0)


class VerificationTests(unittest.TestCase):
    def _staging(self, root):
        external = [check_quality(map_skills(normalize_course(raw_record(course_id=f"c{i}", url=f"https://www.udemy.com/course/c{i}/")), None)) for i in range(40)]
        internal = [checked_internal(course_id=f"internal:x{i}", source_course_id=f"x{i}") for i in range(12)]
        path = root / "courses.jsonl"
        path.write_text("".join(json.dumps(record, ensure_ascii=False) + "\n" for record in external + internal), encoding="utf-8")
        return path

    def test_sample_is_stratified_reproducible_and_never_overwritten(self):
        with workspace_tempdir() as root:
            staging = self._staging(root)
            first = create_sample([staging], root / "a.csv", size=30, seed=7)
            second = create_sample([staging], root / "b.csv", size=30, seed=7)
            self.assertEqual(first["sample_size"], 30)
            self.assertEqual(first["allocation"], {"EXTERNAL_REFERENCE": 20, "INTERNAL": 10})
            self.assertEqual(first["course_ids"], second["course_ids"])
            with self.assertRaises(FileExistsError):
                create_sample([staging], root / "a.csv")

    def test_score_requires_complete_signed_sheet_and_reports_accuracy(self):
        with workspace_tempdir() as root:
            sheet = root / "sheet.csv"
            create_sample([self._staging(root)], sheet, size=30, seed=7)
            with self.assertRaises(ValueError):
                score_sheet(sheet, root / "result.md")
            with sheet.open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.DictReader(stream))
            for index, row in enumerate(rows):
                row.update(result="MISMATCH" if index == 0 else "MATCH", reviewer="Reviewer A", checked_at="2026-12-17")
            with sheet.open("w", encoding="utf-8-sig", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            summary = score_sheet(sheet, root / "result.md")
            self.assertTrue(summary["complete"])
            self.assertEqual(summary["samples"], 30)
            self.assertAlmostEqual(summary["overall_accuracy"], (len(rows) - 1) / len(rows), places=4)
            self.assertEqual(len(summary["mismatches"]), 1)


class RobotsTests(unittest.TestCase):
    ROBOTS = "User-agent: *\nDisallow: /*?\nDisallow: /lecture/\nAllow: /*?p=\nDisallow: /*.pdf$\n\nUser-agent: BadBot\nDisallow: /\n\nSitemap: https://example.com/sitemap.xml\n"

    def test_wildcards_end_anchor_and_longest_match(self):
        groups, sitemaps = parse_robots(self.ROBOTS)
        group = select_group(groups, "PublicCourseResearch/1.0")
        self.assertEqual(sitemaps, ["https://example.com/sitemap.xml"])
        self.assertTrue(evaluate(group, "https://x.com/course/a/")[0])
        self.assertFalse(evaluate(group, "https://x.com/course/a/?ref=1")[0])
        self.assertTrue(evaluate(group, "https://x.com/courses/?p=2")[0])
        self.assertFalse(evaluate(group, "https://x.com/lecture/9/")[0])
        self.assertFalse(evaluate(group, "https://x.com/file.pdf")[0])
        self.assertTrue(evaluate(group, "https://x.com/file.pdf.html")[0])
        self.assertFalse(evaluate(select_group(groups, "BadBot/2.0"), "https://x.com/course/a/")[0])

    def test_guard_fails_closed_when_robots_unavailable(self):
        guard = RobotsGuard("https://www.udemy.com/", "PublicCourseResearch/1.0")
        guard.load = lambda: None  # simulate network failure without a request
        self.assertFalse(guard.allowed("https://www.udemy.com/course/x/"))
        guard.load_text("User-agent: *\nDisallow:\n")
        self.assertTrue(guard.allowed("https://www.udemy.com/course/x/"))

    def test_saved_udemy_snapshot_allows_course_pages_and_blocks_queries(self):
        with workspace_tempdir() as root:
            summary = audit_robots(ROBOTS_SNAPSHOT, "PublicCourseResearch/1.0", root / "robots.md")
        verdicts = {item["url"]: item["allowed"] for item in summary["results"]}
        self.assertTrue(verdicts["https://www.udemy.com/course/python-basics/"])
        self.assertTrue(verdicts["https://www.udemy.com/sitemap.xml"])
        self.assertFalse(verdicts["https://www.udemy.com/course/python-basics/?ref=campaign"])
        self.assertFalse(verdicts["https://www.udemy.com/lecture/123/"])


if __name__ == "__main__":
    unittest.main()
