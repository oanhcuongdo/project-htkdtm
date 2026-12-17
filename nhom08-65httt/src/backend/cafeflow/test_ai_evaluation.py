from copy import deepcopy
from unittest import TestCase

from .ai_evaluation import CHECKS, PROTOCOL, manifest_hash, score_evaluation, summary_table, verify_news_splits


def fixture_manifest(suite, cases, split=None):
    return {
        "protocol": PROTOCOL, "suite": suite, "split": split or ("development" if suite == "news" else "fixture"),
        "dataset_id": "synthetic-example", "cases": cases,
    }


def fixture_run(manifest, rows):
    return {
        "protocol": PROTOCOL, "manifest_hash": manifest_hash(manifest), "mode": "mock", "run_id": "mock-test",
        "provider": "fixture", "model": "fixture-model", "prompt_version": "fixture-v1", "prompt_hash": "a" * 64,
        "schema_version": "1.0.0", "rubric_version": "draft-v1", "git_sha": "b" * 40,
        "started_at": "2026-12-04T22:00:00+07:00", "results": rows,
    }


def fixture_review(suite, reviewer="r1", verdict="supported"):
    return {
        "reviewer": reviewer,
        "checks": dict.fromkeys(CHECKS[suite], "pass"),
        "claims": {"c1": {"verdict": verdict, "evidence_ids": ["obs-1"]}},
    }


class EvaluationScoringTests(TestCase):
    def test_news_abstention_is_valid_but_does_not_earn_accuracy_credit(self):
        manifest = fixture_manifest("news", [
            {"id": "positive", "event_group": "g1", "relevant": True, "topics": ["exports"]},
            {"id": "negative", "event_group": "g2", "relevant": False, "topics": []},
        ])
        rows = [
            {"id": case["id"], "status": "ok", "relevant": None, "topics": []}
            for case in manifest["cases"]
        ]
        run = fixture_run(manifest, rows)
        report = score_evaluation(manifest, run)
        scores = report["topic_scores"]
        self.assertEqual(report["statuses"], {"ok": 2})
        self.assertEqual(scores["relevance_abstentions"], 2)
        self.assertEqual((scores["relevance_accuracy"], scores["exact_match"]), (0.0, 0.0))
        self.assertEqual(scores["per_topic"]["exports"], {"fn": 1})
        self.assertIn("relevance_abstained", report["cases_with_errors"]["negative"])

        rows[0]["topics"] = ["exports"]
        with self.assertRaisesRegex(ValueError, "results.relevant"):
            score_evaluation(manifest, run)
        rows[0]["topics"] = []
        rows[0].pop("relevant")
        with self.assertRaisesRegex(ValueError, "results.relevant"):
            score_evaluation(manifest, run)

    def test_news_scores_include_explicit_failures_and_missing_samples(self):
        manifest = fixture_manifest("news", [
            {"id": "n1", "event_group": "g1", "relevant": True, "topics": ["exports"]},
            {"id": "n2", "event_group": "g2", "relevant": True, "topics": ["policy"]},
            {"id": "n3", "event_group": "g3", "relevant": True, "topics": ["exports"]},
            {"id": "n4", "event_group": "g4", "relevant": False, "topics": []},
        ])
        judged = fixture_review("news")
        judged["claims"]["c2"] = {"verdict": "insufficient", "evidence_ids": []}
        rows = [
            {"id": "n1", "status": "ok", "relevant": True, "topics": ["exports", "weather_crop"],
             "reviews": [judged], "evidence_ids": ["obs-1"], "latency_ms": 100,
             "cost": {"currency": "USD", "amount": "0.01"}},
            {"id": "n2", "status": "timeout", "error_code": "provider_timeout", "latency_ms": 300},
            {"id": "n3", "status": "ok", "relevant": True, "topics": ["exports"],
             "cost": {"currency": "USD", "amount": "0.02"}},
        ]
        report = score_evaluation(manifest, fixture_run(manifest, rows))
        self.assertEqual(report["topic_scores"]["exact_match"], 0.25)
        self.assertEqual(report["topic_scores"]["relevance_accuracy"], 0.5)
        self.assertAlmostEqual(report["topic_scores"]["f1_micro"], 2 / 3, places=5)
        self.assertEqual(report["grounded_claim_rate"], 0.5)
        self.assertEqual(report["unsubstantiated_claim_rate"], 0.5)
        self.assertEqual(report["unscored"], 3)
        self.assertEqual(report["statuses"]["missing_result"], 1)
        self.assertIn("review_pending", report["cases_with_errors"]["n3"])
        self.assertEqual(report["latency_ms"], {"samples": 2, "mean": 200.0, "max": 300})
        self.assertEqual(report["reported_cost"]["USD"], {"amount": "0.03", "samples": 2})

    def test_brief_disagreement_stays_pending_until_independent_adjudication(self):
        manifest = fixture_manifest("brief", [{"id": "b1", "scenario": "missing_fx"}])
        first = fixture_review("brief")
        second = fixture_review("brief", "r2", "unsupported")
        row = {"id": "b1", "status": "ok", "reviews": [first, second], "evidence_ids": ["obs-1"]}
        run = fixture_run(manifest, [row])
        pending = score_evaluation(manifest, run)
        self.assertEqual(pending["disagreements"], 1)
        self.assertEqual(pending["reviewed"], 0)
        self.assertIsNone(pending["grounded_claim_rate"])
        self.assertIn("Chưa đo được", summary_table(pending))
        row["adjudication"] = fixture_review("brief", "r3", "unsupported")
        row["adjudication"]["checks"]["numbers"] = "fail"
        final = score_evaluation(manifest, run)
        self.assertEqual(final["reviewed"], 1)
        self.assertEqual(final["grounded_claim_rate"], 0)
        self.assertEqual(final["checks"]["numbers"]["pass_rate_all_cases"], 0)
        self.assertIn("fixture", summary_table(final))

    def test_unsupported_reference_cannot_claim_grounded_status(self):
        manifest = fixture_manifest("brief", [{"id": "b1", "scenario": "normal"}])
        row = {"id": "b1", "status": "ok", "reviews": [fixture_review("brief")], "evidence_ids": ["other"]}
        with self.assertRaisesRegex(ValueError, "review.claim.citation"):
            score_evaluation(manifest, fixture_run(manifest, [row]))

    def test_results_are_bound_to_the_manifest_and_unique_case_ids(self):
        manifest = fixture_manifest("brief", [{"id": "b1", "scenario": "normal"}])
        row = {"id": "b1", "status": "invalid_output"}
        run = fixture_run(manifest, [row])
        altered = deepcopy(manifest)
        altered["cases"][0]["scenario"] = "other"
        with self.assertRaisesRegex(ValueError, "run.manifest_hash"):
            score_evaluation(altered, run)
        run["results"].append(row)
        with self.assertRaisesRegex(ValueError, "run.results.id"):
            score_evaluation(manifest, run)

    def test_locked_news_splits_reject_cross_split_duplicate_events_and_mock_scoring(self):
        development = fixture_manifest("news", [
            {"id": f"dev-{i}", "event_group": f"dev-event-{i}", "relevant": False, "topics": []}
            for i in range(20)
        ])
        holdout_shape = fixture_manifest("news", [
            {"id": f"synthetic-locked-{i}", "event_group": f"other-event-{i}", "relevant": True, "topics": ["policy"]}
            for i in range(40)
        ], split="holdout")
        self.assertEqual(verify_news_splits(development, holdout_shape)["holdout"], manifest_hash(holdout_shape))
        with self.assertRaisesRegex(ValueError, "run.mode_for_locked_split"):
            score_evaluation(holdout_shape, fixture_run(holdout_shape, []), development=development)
        holdout_shape["cases"][0]["event_group"] = development["cases"][0]["event_group"]
        with self.assertRaisesRegex(ValueError, "news.overlapping_event_groups"):
            verify_news_splits(development, holdout_shape)

    def test_two_reviews_with_reordered_citations_agree(self):
        manifest = fixture_manifest("brief", [{"id": "b1", "scenario": "normal"}])
        left = fixture_review("brief")
        right = fixture_review("brief", "r2")
        left["claims"]["c1"]["evidence_ids"] = ["obs-1", "obs-2"]
        right["claims"]["c1"]["evidence_ids"] = ["obs-2", "obs-1"]
        row = {"id": "b1", "status": "ok", "evidence_ids": ["obs-1", "obs-2"], "reviews": [left, right]}
        report = score_evaluation(manifest, fixture_run(manifest, [row]))
        self.assertEqual((report["dual_reviews"], report["disagreements"], report["reviewed"]), (1, 0, 1))

    def test_brief_generation_modes_separates_ai_and_fallback(self):
        manifest = fixture_manifest("brief", [{"id": "b1", "scenario": "s1"}, {"id": "b2", "scenario": "s2"}])
        rows = [
            {"id": "b1", "status": "ok", "generation_mode": "ai", "evidence_ids": ["obs-1"], "reviews": [fixture_review("brief")]},
            {"id": "b2", "status": "ok", "generation_mode": "fallback", "evidence_ids": ["obs-1"], "reviews": [fixture_review("brief")]},
        ]
        report = score_evaluation(manifest, fixture_run(manifest, rows))
        self.assertEqual(report["brief_generation_modes"], {"ai": 1, "fallback": 1})
        self.assertIn("Chế độ sinh bản tin (ai / fallback) | 1 / 1", summary_table(report))
