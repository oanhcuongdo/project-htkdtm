"""Unit tests for explanation sample and failure-case validation."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from validate_explanations import validate_explanations


def _sample() -> dict:
    claims = [
        {
            "type": "level_fit",
            "text": "Độ phù hợp cấp độ: người học INTERMEDIATE, khóa học BEGINNER (0.50/1.00).",
            "value": {"target_level": "INTERMEDIATE", "course_level": "BEGINNER", "fit": 0.5},
            "source_fields": ["profile.target_level", "courses.course-1.level"],
        },
        {
            "type": "price",
            "text": "Giá khóa học: 100000 VND.",
            "value": {"amount": 100000, "currency": "VND", "within_budget": True},
            "source_fields": ["courses.course-1.price_amount", "courses.course-1.price_currency"],
        },
    ]
    return {
        "sample_id": "sample-001",
        "comparison_group_id": "group-001",
        "request_id": "00000000-0000-4000-8000-000000000001",
        "captured_at": "2026-12-17T08:00:00Z",
        "model_name": "M1",
        "model_version": "m1-test-version",
        "dataset_version_id": "catalog-v1",
        "top_k": 5,
        "learner_key": "learner-pseudo-001",
        "rank": 1,
        "course_id": "course-1",
        "trace_ref": "recommendation_runs/run-001",
        "catalog_ref": "catalog-v1/course-1",
        "source_snapshot": {
            "learner_profile": {"goals": ["data analyst"]},
            "filter_profile": {"target_level": "INTERMEDIATE", "max_budget_amount": 200000},
            "target_skills": [],
            "current_skill_ids": [],
            "target_level": "INTERMEDIATE",
            "course_prerequisites": {"course-1": []},
            "skill_prerequisites": {},
            "course": {
                "course_id": "course-1", "title": "Course one", "description": "A test fixture.",
                "skills": ["SQL"], "direct_skills": ["SQL"], "inferred_skills": [],
                "skill_ids": ["sql"], "prerequisite_skill_ids": [], "level": "BEGINNER",
                "approval_status": "approved", "offer_type": "ONLINE",
                "price_amount": 100000, "price_currency": "VND", "duration_minutes": None,
                "required_hours_per_week": None, "popularity_score": None,
            },
        },
        "explanation": {
            "claims": claims,
            "skill_gaps": {"status": "no_target_skills", "items": []},
            "level_fit": {"target_level": "INTERMEDIATE", "course_level": "BEGINNER", "fit": 0.5},
            "prerequisites": {"required_course_ids": [], "completed_required_course_ids": [], "verified": True},
            "price": {"amount": 100000, "currency": "VND", "within_budget": True},
            "time": {"duration_minutes": None, "required_hours_per_week": None},
            "missing_fields_to_confirm": [],
        },
        "claim_reviews": [
            {"claim_type": "level_fit", "verdict": "CORRECT", "checked_source_values": {"target_level": "INTERMEDIATE", "course_level": "BEGINNER", "fit": 0.5}, "reviewer_note": "Khớp mức và điểm fit với snapshot."},
            {"claim_type": "price", "verdict": "INSUFFICIENT_EVIDENCE", "checked_source_values": {"price_amount": 100000, "price_currency": "VND"}, "reviewer_note": "Chưa có bản ghi catalog gốc độc lập để xác minh giá."},
        ],
        "explanation_verdict": "PARTIALLY_CORRECT",
    }


def _samples_doc(samples: list[dict]) -> dict:
    return {
        "schema_version": 1,
        "status": "IN_PROGRESS" if samples else "EMPTY_TEMPLATE",
        "target_sample_count": 30,
        "target_match_rate": 0.9,
        "samples": samples,
    }


def _failures_doc(cases: list[dict] | None = None) -> dict:
    return {
        "schema_version": 1,
        "status": "IN_PROGRESS" if cases else "EMPTY_TEMPLATE",
        "target_min_cases": 10,
        "target_max_cases": 15,
        "failure_cases": cases or [],
    }


class ValidateExplanationsTests(unittest.TestCase):
    def _run(self, samples: dict, failures: dict) -> dict:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            samples_path = root / "samples.json"
            failures_path = root / "failures.json"
            samples_path.write_text(json.dumps(samples), encoding="utf-8")
            failures_path.write_text(json.dumps(failures), encoding="utf-8")
            return validate_explanations(
                samples_path=samples_path,
                failure_cases_path=failures_path,
            )

    def test_empty_templates_are_valid_but_not_ready(self):
        report = self._run(_samples_doc([]), _failures_doc())
        self.assertTrue(report["valid"], report["errors"])
        self.assertEqual(report["metrics"]["sample_count"], 0)
        self.assertIsNone(report["metrics"]["explanation_data_match_rate"])
        self.assertFalse(report["metrics"]["overall_ready"])

    def test_match_rate_excludes_insufficient_evidence(self):
        report = self._run(_samples_doc([_sample()]), _failures_doc())
        self.assertTrue(report["valid"], report["errors"])
        self.assertEqual(report["metrics"]["claim_verdict_counts"]["CORRECT"], 1)
        self.assertEqual(report["metrics"]["claim_verdict_counts"]["INSUFFICIENT_EVIDENCE"], 1)
        self.assertEqual(report["metrics"]["explanation_data_match_rate"], 1.0)

    def test_rank_outside_top_five_is_rejected(self):
        sample = _sample()
        sample["rank"] = 6
        report = self._run(_samples_doc([sample]), _failures_doc())
        self.assertFalse(report["valid"])
        self.assertTrue(any("rank must be" in error for error in report["errors"]))

    def test_claim_reviews_must_cover_emitted_claims(self):
        sample = _sample()
        sample["claim_reviews"] = sample["claim_reviews"][:1]
        report = self._run(_samples_doc([sample]), _failures_doc())
        self.assertFalse(report["valid"])
        self.assertTrue(any("review every emitted claim" in error for error in report["errors"]))

    def test_personal_data_is_rejected(self):
        sample = _sample()
        sample["learner_key"] = "learner@example.com"
        report = self._run(_samples_doc([sample]), _failures_doc())
        self.assertFalse(report["valid"])
        self.assertTrue(any("email address" in error for error in report["errors"]))

    def test_failure_case_must_reference_existing_sample(self):
        case = {
            "case_id": "failure-001",
            "sample_ids": ["missing-sample"],
            "model_name": "M2",
            "category": "WEIGHTS",
            "severity": "MEDIUM",
            "root_cause_status": "HYPOTHESIS",
            "summary": "Observed ranking anomaly",
            "observed_behavior": "A lower relevance candidate ranked above another candidate.",
            "expected_behavior": "The ranking should follow the documented model score.",
            "root_cause": "Weight contribution requires further analysis.",
            "recommended_action": "Replay score components and inspect configured weights.",
            "evidence_refs": ["trace://run-1/item-2"],
            "status": "OPEN",
        }
        report = self._run(_samples_doc([]), _failures_doc([case]))
        self.assertFalse(report["valid"])
        self.assertTrue(any("unknown sample_id" in error for error in report["errors"]))


if __name__ == "__main__":
    unittest.main()
