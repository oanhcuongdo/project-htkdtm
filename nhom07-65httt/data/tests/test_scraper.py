import json
import unittest
from pathlib import Path
from unittest import mock

import udemy_main
from pipeline.normalize import normalize_course
from scraper.config import Config
from scraper.udemy_exporter import append_course_csv, ensure_compatible_header, export_courses_csv
from scraper.udemy_models import Course
from scraper.udemy_parser import discover_sitemap_entries, parse_course
from test_pipeline import workspace_tempdir


FIXTURE = Path(__file__).parent / "fixtures" / "course_page_jsonld.html"
URL = "https://www.udemy.com/course/practical-data-cleaning/?utm_source=test"


class ParserTests(unittest.TestCase):
    def test_parse_course_extracts_full_metadata_from_json_ld(self):
        course = parse_course(FIXTURE.read_text(encoding="utf-8"), URL)
        self.assertEqual(course.course_id, "9990001")
        self.assertEqual(course.url, "https://www.udemy.com/course/practical-data-cleaning/")
        self.assertEqual(course.title, "Practical Data Cleaning with Python")
        self.assertIn("missing values", course.description)
        self.assertEqual(course.subtitle, "Turn messy tables into trustworthy datasets")
        self.assertEqual(course.instructors, "Lan Nguyen, Minh Tran")
        self.assertEqual(course.provider, "Example Learning")
        self.assertEqual((course.category, course.subcategory), ("Development", "Data Science"))
        self.assertEqual((course.rating, course.rating_count), ("4.6", "1234"))
        self.assertEqual((course.price, course.currency), ("19.99", "USD"))
        self.assertEqual((course.level, course.language), ("Intermediate Level", "en-US"))
        self.assertEqual(course.duration, "PT6H30M")
        self.assertEqual((course.section_count, course.lecture_count), ("8", "52"))
        self.assertEqual(course.last_updated, "2026-10-01")
        self.assertEqual(course.image_url, "https://img.example.test/course-480x270.jpg")
        self.assertEqual(course.certificate, "Certificate of completion")
        self.assertEqual(json.loads(course.skills), ["Data cleaning", "Pandas"])
        self.assertEqual(json.loads(course.learning_objectives)[0], "Detect missing values")
        self.assertEqual(json.loads(course.requirements), ["Basic Python syntax"])
        self.assertEqual(json.loads(course.target_audience), ["Junior analysts", "Students"])
        self.assertTrue(course.scraped_at)

    def test_parsed_row_normalizes_into_complete_record(self):
        course = parse_course(FIXTURE.read_text(encoding="utf-8"), URL)
        record = normalize_course({"raw_payload": course.to_dict()})
        self.assertEqual(record["description"], "Clean messy CSV files, handle missing values & duplicates, and document every decision.")
        self.assertEqual(record["level"], "Intermediate")
        self.assertEqual(record["language"], "en")
        self.assertEqual(record["duration_minutes"], 390)
        self.assertEqual(record["price_amount"], 19.99)
        self.assertEqual(record["direct_skills"], ["Data cleaning", "Pandas"])
        self.assertEqual(record["prerequisites"], ["Basic Python syntax"])
        self.assertEqual(record["provider"], "Lan Nguyen, Minh Tran")

    def test_parser_falls_back_to_meta_and_page_text_without_json_ld(self):
        html = """<html><head><meta property="og:title" content="Fallback Title">
        <meta name="description" content="Meta description only."></head>
        <body><div data-purpose="curriculum-stats">3 sections • 12 lectures • 1h 5m total length</div></body></html>"""
        course = parse_course(html, "https://www.udemy.com/course/fallback-course/")
        self.assertEqual(course.course_id, "fallback-course")
        self.assertEqual(course.title, "Fallback Title")
        self.assertEqual(course.description, "Meta description only.")
        self.assertEqual((course.section_count, course.lecture_count, course.duration), ("3", "12", "1h 5m"))
        self.assertEqual(course.skills, "")

    def test_sitemap_index_and_course_urls(self):
        index = '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><sitemap><loc>https://www.udemy.com/sitemap/courses.xml.gz</loc></sitemap><sitemap><loc>https://evil.test/x.xml</loc></sitemap></sitemapindex>'
        self.assertEqual(discover_sitemap_entries(index, "https://www.udemy.com/sitemap.xml"), (["https://www.udemy.com/sitemap/courses.xml.gz"], []))
        urls = '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://www.udemy.com/course/a/?x=1</loc></url><url><loc>https://www.udemy.com/topic/python/</loc></url></urlset>'
        self.assertEqual(discover_sitemap_entries(urls, "https://www.udemy.com/sitemap.xml"), ([], ["https://www.udemy.com/course/a/"]))
        self.assertEqual(discover_sitemap_entries("not xml", "https://www.udemy.com/"), ([], []))


class CrawlerSafetyTests(unittest.TestCase):
    def test_run_refuses_without_authorization_and_sends_no_request(self):
        with mock.patch.object(udemy_main, "UdemyClient", side_effect=AssertionError("network client must not be created")):
            with self.assertRaises(PermissionError):
                udemy_main.run(Config(source_authorized=False))
            with self.assertRaises(PermissionError):
                udemy_main.run(Config(source_authorized=True, authorization_reference=None))

    def test_append_to_legacy_csv_with_other_columns_is_refused_before_crawling(self):
        with workspace_tempdir() as root:
            legacy = root / "legacy.csv"
            legacy.write_text("course_id,title,url\nx,X,https://www.udemy.com/course/x/\n", encoding="utf-8-sig")
            with self.assertRaises(ValueError):
                ensure_compatible_header(str(legacy))
            with self.assertRaises(ValueError):
                append_course_csv(Course(course_id="y"), str(legacy))
            config = Config(source_authorized=True, authorization_reference="TEST", append=True, output_file=str(legacy))
            with mock.patch.object(udemy_main, "UdemyClient", side_effect=AssertionError("network client must not be created")):
                with self.assertRaises(ValueError):
                    udemy_main.run(config)

    def test_new_csv_has_extended_columns_and_deduplicates_urls(self):
        with workspace_tempdir() as root:
            output = root / "v2.csv"
            row = Course(course_id="a", url="https://www.udemy.com/course/a/", description="d", skills='["Python"]')
            export_courses_csv([row, row], str(output))
            export_courses_csv([row], str(output), append=True)
            lines = output.read_text(encoding="utf-8-sig").splitlines()
            self.assertEqual(lines[0].split(","), Course.columns())
            self.assertIn("description", Course.columns())
            self.assertEqual(len(lines), 2)


if __name__ == "__main__":
    unittest.main()
