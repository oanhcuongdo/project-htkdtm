import json
import os
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase

from cafeflow.ai_eval_runner import BudgetExceededError, BudgetTracker, EvalBudgetPolicy
from cafeflow.live_gemini_eval import _call_gemini_case, main


class LiveGeminiEvalBudgetGuardTests(SimpleTestCase):
    def test_budget_tracker_blocks_retries_when_max_requests_reached(self):
        tracker = BudgetTracker(
            EvalBudgetPolicy(
                max_cases=1,
                max_requests=1,
                max_cost_amount=None,
                allow_unknown_cost=True,
            )
        )
        case = {
            "id": "DEV-TEST",
            "eligible_for_gemini": True,
            "title": "Coffee export update",
            "content_excerpt": "Robusta shipments increased by 5%.",
        }
        mock_resp = MagicMock()
        mock_resp.status_code = 429

        with patch("cafeflow.live_gemini_eval.requests.post", return_value=mock_resp) as mock_post:
            with patch("cafeflow.live_gemini_eval.time.sleep"):
                with self.assertRaises(BudgetExceededError):
                    _call_gemini_case(
                        case,
                        model="gemini-3.5-flash-lite",
                        api_key="dummy-test-key",
                        max_retries=2,
                        budget_tracker=tracker,
                    )
        self.assertEqual(mock_post.call_count, 1)
        self.assertEqual(tracker.requests_used, 1)

    def test_budget_tracker_blocks_retry_after_request_timeout(self):
        import requests as req_lib

        tracker = BudgetTracker(
            EvalBudgetPolicy(
                max_cases=1,
                max_requests=1,
                max_cost_amount=None,
                allow_unknown_cost=True,
            )
        )
        case = {
            "id": "DEV-TIMEOUT",
            "eligible_for_gemini": True,
            "title": "Coffee export update",
            "content_excerpt": "Robusta shipments increased by 5%.",
        }
        with patch("cafeflow.live_gemini_eval.requests.post", side_effect=req_lib.Timeout("timed out")) as mock_post:
            with patch("cafeflow.live_gemini_eval.time.sleep"):
                with self.assertRaises(BudgetExceededError):
                    _call_gemini_case(
                        case,
                        model="gemini-3.5-flash-lite",
                        api_key="dummy-test-key",
                        max_retries=2,
                        budget_tracker=tracker,
                    )
        self.assertEqual(mock_post.call_count, 1)
        self.assertEqual(tracker.requests_used, 1)

    def test_cli_main_fails_closed_when_budget_flags_missing(self):
        with self.assertRaises(SystemExit) as ctx:
            main(["--manifest", "m.json", "--out", "o.json"])
        self.assertNotEqual(ctx.exception.code, 0)

    def test_cli_main_enforces_max_cost_and_unknown_cost_fail_closed(self):
        manifest = {
            "split": "dev",
            "cases": [
                {"id": "C1", "eligible_for_gemini": True, "title": "T1", "content_excerpt": "E1"},
                {"id": "C2", "eligible_for_gemini": True, "title": "T2", "content_excerpt": "E2"},
            ],
        }
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": json.dumps({
                "article_id": "C1",
                "relevant": False,
                "topics": [],
                "event_type": None,
                "assertion_kind": None,
                "commodity": None,
                "geography": None,
                "event_date": None,
                "reported_value": None,
                "evidence": [],
                "uncertainty": [],
            })}]}}],
            "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 5, "totalTokenCount": 15},
        }
        with tempfile.TemporaryDirectory() as tmp:
            m_path = Path(tmp) / "manifest.json"
            o_path = Path(tmp) / "out.json"
            m_path.write_text(json.dumps(manifest), encoding="utf-8")
            with patch.dict(os.environ, {"GEMINI_API_KEY": "dummy-test-key"}):
                with patch("cafeflow.live_gemini_eval.requests.post", return_value=mock_resp) as mock_post:
                    with patch("cafeflow.live_gemini_eval.time.sleep"):
                        rc = main([
                            "--manifest", str(m_path),
                            "--out", str(o_path),
                            "--max-cases", "2",
                            "--max-requests", "2",
                            "--max-cost-usd", "0.01",
                        ])
            self.assertEqual(rc, 0)
            self.assertEqual(mock_post.call_count, 1)
            report = json.loads(o_path.read_text(encoding="utf-8"))
            self.assertEqual(report["results"][1]["status"], "budget_blocked")
            self.assertEqual(report["results"][1]["error_code"], "unknown_cost_blocked")

    def test_cli_main_zero_cost_cap_blocks_first_request_fail_closed(self):
        manifest = {
            "split": "dev",
            "cases": [{"id": "C1", "eligible_for_gemini": True, "title": "T1", "content_excerpt": "E1"}],
        }
        with tempfile.TemporaryDirectory() as tmp:
            m_path = Path(tmp) / "manifest.json"
            o_path = Path(tmp) / "out.json"
            m_path.write_text(json.dumps(manifest), encoding="utf-8")
            with patch.dict(os.environ, {"GEMINI_API_KEY": "dummy-test-key"}):
                with patch("cafeflow.live_gemini_eval.requests.post") as mock_post:
                    rc = main([
                        "--manifest", str(m_path),
                        "--out", str(o_path),
                        "--max-cases", "1",
                        "--max-requests", "1",
                        "--max-cost-usd", "0",
                    ])
            self.assertEqual(rc, 0)
            self.assertEqual(mock_post.call_count, 0)
            report = json.loads(o_path.read_text(encoding="utf-8"))
            self.assertEqual(report["results"][0]["status"], "budget_blocked")
            self.assertEqual(report["results"][0]["error_code"], "max_cost_exceeded")
