"""Unit tests cho evaluation/validate_ground_truth.py (dùng stdlib unittest)."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import unittest
from uuid import uuid4

from validate_ground_truth import (
    DEFAULT_ANNOTATION_LOG,
    DEFAULT_COURSES,
    DEFAULT_GROUND_TRUTH,
    DEFAULT_PREREQUISITES,
    DEFAULT_SKILLS,
    validate_ground_truth,
)

TMP_ROOT = Path(__file__).resolve().parent / ".test_tmp"


def _make_catalog(count: int = 250, approved: bool = True) -> list[dict]:
    items = []
    for i in range(count):
        items.append(
            {
                "course_id": f"course-{i:03d}",
                "title": f"Python and SQL Course {i}",
                "description": "Learn programming fundamentals and SQL.",
                "skill_ids": ["python-programming" if i % 2 == 0 else "sql-fundamentals"],
                "level": "BEGINNER",
                "approval_status": "approved" if approved else "pending_review",
                "quality_status": "approved_candidate" if approved else "needs_review",
                "offer_type": "INTERNAL",
                "prerequisite_course_ids": [],
            }
        )
    return items


def _make_profile(learner_key: str, split: str, relevance: dict[str, int]) -> dict:
    return {
        "learner_key": learner_key,
        "split": split,
        "profile": {
            "goals": ["backend-developer"],
            "current_skills": [
                {
                    "skill_id": "problem-solving",
                    "label": "Tư duy giải quyết vấn đề",
                    "proficiency": 0.9,
                    "source": "intake_test",
                    "confidence": 0.6667,
                }
            ],
            "target_level": "BEGINNER",
            "level_source": "intake_test",
        },
        "constraints": {
            "allowed_offer_types": ["INTERNAL"],
            "completed_course_ids": [],
        },
        "target_skills": [
            {"skill_id": "python-programming", "label": "Python", "weight": 0.5},
            {"skill_id": "sql-fundamentals", "label": "SQL", "weight": 0.5},
        ],
        "current_skill_ids": ["problem-solving"],
        "skill_prerequisites": {
            "python-programming": ["programming-fundamentals"],
            "sql-fundamentals": ["relational-databases"],
            "programming-fundamentals": ["problem-solving"],
            "relational-databases": ["problem-solving"],
        },
        "relevance": relevance,
    }


def _make_log_entries(profiles: list[dict], double_every_n: int = 4) -> list[dict]:
    entries = []
    idx = 0
    for prof in profiles:
        lk = prof["learner_key"]
        for cid, grade in prof["relevance"].items():
            pair_id = f"{lk}__{cid}"
            entries.append(
                {
                    "pair_id": pair_id,
                    "learner_key": lk,
                    "course_id": cid,
                    "annotator_id": "ann_1",
                    "label": grade,
                    "rationale": "Test synthetic rationale",
                    "evidence": {"course_fields_checked": ["skill_ids", "level"]},
                    "annotation_status": "completed",
                    "created_at": "2026-12-10T10:00:00Z",
                    "adjudication": None,
                    "final_label": grade,
                }
            )
            if idx % double_every_n == 0:
                entries.append(
                    {
                        "pair_id": pair_id,
                        "learner_key": lk,
                        "course_id": cid,
                        "annotator_id": "ann_2",
                        "label": grade,
                        "rationale": "Test synthetic double check",
                        "evidence": {"course_fields_checked": ["skill_ids", "level"]},
                        "annotation_status": "completed",
                        "created_at": "2026-12-10T10:05:00Z",
                        "adjudication": None,
                        "final_label": grade,
                    }
                )
            idx += 1
    return entries


class ValidateGroundTruthTest(unittest.TestCase):
    def setUp(self) -> None:
        TMP_ROOT.mkdir(exist_ok=True)
        self.workdir = TMP_ROOT / f"case-{uuid4().hex[:8]}"
        self.workdir.mkdir()

    def tearDown(self) -> None:
        shutil.rmtree(self.workdir, ignore_errors=True)
        if TMP_ROOT.exists() and not any(TMP_ROOT.iterdir()):
            TMP_ROOT.rmdir()

    def _write_case(self, gt: dict, log: dict | None = None, courses: list | None = None):
        gt_path = self.workdir / "gt.json"
        gt_path.write_text(json.dumps(gt, ensure_ascii=False), encoding="utf-8")
        log_path = None
        if log is not None:
            log_path = self.workdir / "log.json"
            log_path.write_text(json.dumps(log, ensure_ascii=False), encoding="utf-8")
        courses_path = None
        if courses is not None:
            courses_path = self.workdir / "courses.json"
            courses_path.write_text(json.dumps(courses, ensure_ascii=False), encoding="utf-8")
        return gt_path, log_path, courses_path

    def test_repo_demo_template_is_not_marked_benchmark_ready(self) -> None:
        report = validate_ground_truth(
            ground_truth_path=DEFAULT_GROUND_TRUTH,
            annotation_log_path=DEFAULT_ANNOTATION_LOG,
            courses_path=DEFAULT_COURSES,
            skills_path=DEFAULT_SKILLS,
            prerequisites_path=DEFAULT_PREREQUISITES,
        )
        self.assertTrue(report["is_schema_valid"], msg=report["critical_errors"])
        self.assertFalse(report["ai_loader_checked"])
        self.assertFalse(report["is_benchmark_ready"])
        self.assertEqual(report["status"], "INCOMPLETE_FOR_BENCHMARK")
        self.assertEqual(report["stats"]["real_profile_count"], 0)
        self.assertEqual(report["stats"]["demo_profile_count"], 0)
        self.assertEqual(report["stats"]["real_labeled_pair_count"], 0)
        self.assertIsNone(report["stats"]["cohens_kappa"])

    def test_valid_300_pairs_benchmark_ready_passes(self) -> None:
        courses = _make_catalog(count=250, approved=True)
        profiles = []
        # 30 learners x 10 pairs = 300 pairs (12 dev, 18 test)
        for p in range(30):
            split = "dev" if p < 12 else "test"
            rel = {f"course-{(p * 10 + j) % 250:03d}": j % 3 for j in range(10)}
            profiles.append(_make_profile(f"learner-{p:03d}", split, rel))

        gt = {
            "schema_version": 1,
            "split_strategy": "group_by_learner",
            "dataset_version_id": "v2026-12-approved",
            "profiles": profiles,
        }
        log = {"schema_version": "1.0", "annotations": _make_log_entries(profiles, double_every_n=4)}
        gt_path, log_path, courses_path = self._write_case(gt, log, courses)

        report = validate_ground_truth(
            ground_truth_path=gt_path,
            annotation_log_path=log_path,
            courses_path=courses_path,
        )
        self.assertTrue(report["is_benchmark_ready"], msg=report)
        self.assertEqual(report["status"], "BENCHMARK_READY_PASSED")
        self.assertEqual(report["stats"]["real_labeled_pair_count"], 300)
        self.assertGreaterEqual(report["stats"]["real_double_annotation_ratio"], 0.20)
        self.assertEqual(report["stats"]["cohens_kappa"], 1.0)

    def test_rejects_learner_in_both_splits_unknown_skill_and_pii(self) -> None:
        courses = _make_catalog(count=5, approved=True)
        p1 = _make_profile("student@example.com", "dev", {"course-000": 2})
        p2 = _make_profile("student@example.com", "test", {"course-001": 1})
        p2["current_skill_ids"] = ["non-existent-skill-id"]
        gt = {
            "schema_version": 1,
            "split_strategy": "group_by_learner",
            "dataset_version_id": "v1",
            "profiles": [p1, p2],
        }
        gt_path, _, courses_path = self._write_case(gt, courses=courses)
        report = validate_ground_truth(
            ground_truth_path=gt_path,
            annotation_log_path=None,
            courses_path=courses_path,
        )
        self.assertFalse(report["is_schema_valid"])
        joined = "\n".join(report["critical_errors"])
        self.assertIn("email", joined.lower())
        self.assertIn("Rò rỉ dữ liệu", joined)
        self.assertIn("non-existent-skill-id", joined)

    def test_rejects_unresolved_disagreement_and_prerequisite_violation(self) -> None:
        courses = _make_catalog(count=3, approved=True)
        courses[1]["prerequisite_course_ids"] = ["course-000"]
        p_dev = _make_profile("learner-dev-01", "dev", {"course-001": 2})
        p_test = _make_profile("learner-test-01", "test", {"course-002": 1})
        gt = {
            "schema_version": 1,
            "split_strategy": "group_by_learner",
            "dataset_version_id": "v1",
            "profiles": [p_dev, p_test],
        }
        log = {
            "schema_version": "1.0",
            "annotations": [
                {
                    "pair_id": "learner-test-01__course-002",
                    "learner_key": "learner-test-01",
                    "course_id": "course-002",
                    "annotator_id": "ann_1",
                    "label": 2,
                    "rationale": "Looks good",
                    "evidence": {"fields": ["title"]},
                    "annotation_status": "completed",
                    "created_at": "2026-12-10T10:00:00Z",
                    "adjudication": None,
                    "final_label": None,
                },
                {
                    "pair_id": "learner-test-01__course-002",
                    "learner_key": "learner-test-01",
                    "course_id": "course-002",
                    "annotator_id": "ann_2",
                    "label": 0,
                    "rationale": "Does not match",
                    "evidence": {"fields": ["title"]},
                    "annotation_status": "completed",
                    "created_at": "2026-12-10T10:05:00Z",
                    "adjudication": None,
                    "final_label": None,
                },
            ],
        }
        gt_path, log_path, courses_path = self._write_case(gt, log, courses)
        report = validate_ground_truth(
            ground_truth_path=gt_path,
            annotation_log_path=log_path,
            courses_path=courses_path,
        )
        self.assertFalse(report["is_schema_valid"])
        joined = "\n".join(report["critical_errors"])
        self.assertIn("prerequisite_course_ids", joined)
        self.assertIn("bất đồng", joined)


if __name__ == "__main__":
    unittest.main()
