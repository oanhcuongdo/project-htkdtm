import hashlib
import json
from dataclasses import replace
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch

from requests import Response, exceptions as http

from .llm_service import LLMConfig
from .news_analysis_pipeline import (
    NewsAnalysisInput,
    NewsAnalysisPipeline,
    NewsAnalysisStatus,
)
from .news_event_prompt import build_news_event_prompt

_FIXTURE = Path(__file__).parent / "test_data" / "news_event_example.json"


class FixtureStore:
    """In-memory test double. No database guarantees are inferred from these tests."""

    def __init__(self):
        self.records = {}

    def reserve(self, identity):
        key = identity.dedup_key
        if key in self.records:
            return None
        self.records[key] = None
        return key

    def finish(self, claim, outcome):
        if claim not in self.records or self.records[claim] is not None:
            raise AssertionError("Claim must own an unfinished record")
        self.records[claim] = outcome


class NewsAnalysisPipelineTests(TestCase):
    def setUp(self):
        fixture = json.loads(_FIXTURE.read_text(encoding="utf-8"))
        self.article = NewsAnalysisInput(
            **fixture["article"], content_hash="a" * 64, quality_status="valid"
        )
        self.payload = fixture["expected_output"]
        self.transport = Mock(provider="test")
        self.transport.complete.return_value = json.dumps(self.payload)
        self.store = FixtureStore()
        self.config = LLMConfig("test", "pinned-fixture-model", "mock-key-for-tests", max_retries=0)
        self.pipeline = NewsAnalysisPipeline(self.config, self.transport, self.store)

    def analyze(self, article=None):
        return self.pipeline.analyze(
            self.article if article is None else article, approved_for_external_processing=True
        )

    def test_valid_analysis_and_traceability(self):
        outcome = self.analyze()
        self.assertEqual(outcome.status, NewsAnalysisStatus.SUCCEEDED)
        self.assertEqual(outcome.analysis, self.payload)
        identity = outcome.identity
        self.assertEqual(identity.article_id, self.article.article_id)
        self.assertEqual(identity.content_hash, self.article.content_hash)
        self.assertEqual((identity.provider, identity.model), (self.config.provider, self.config.model))
        self.assertEqual(identity.schema_version, self.payload["schema_version"])
        config, messages = self.transport.complete.call_args.args
        self.assertIs(config, self.config)
        self.assertEqual(identity.prompt_version, "news-event-v1")
        self.assertEqual(identity.prompt_hash, hashlib.sha256(messages[0].content.encode()).hexdigest())
        self.assertEqual(identity.input_hash, hashlib.sha256(messages[1].content.encode()).hexdigest())
        self.assertEqual(outcome.analyzed_at.utcoffset().total_seconds(), 0)
        self.assertTrue(outcome.semantic_review)
        self.assertIs(self.store.records[identity.dedup_key], outcome)
        self.assertNotIn(self.article.excerpt, repr(outcome))
        self.assertNotIn(self.config.api_key, repr(identity))

    def test_permission_and_input_gate_before_storage_and_llm(self):
        self.assertEqual(self.pipeline.analyze(self.article).error_code, "news_excerpt_not_approved")
        for changes, code in (
            ({"quality_status": "bad"}, "ineligible_article"),
            ({"content_hash": ""}, "ineligible_article"),
            ({"excerpt": ""}, "invalid_news_prompt_input"),
            ({"title": "x" * 301}, "invalid_news_prompt_input"),
        ):
            with self.subTest(changes=changes.keys()):
                self.assertEqual(self.analyze(replace(self.article, **changes)).error_code, code)
        self.assertEqual(self.store.records, {})
        self.transport.complete.assert_not_called()

    def test_repeated_identity_does_not_replace_record(self):
        first = self.analyze()
        repeated = self.analyze()
        self.assertEqual(repeated.status, NewsAnalysisStatus.SKIPPED)
        self.assertEqual(repeated.error_code, "already_reserved")
        self.assertEqual(first.identity, repeated.identity)
        self.assertIs(self.store.records[first.identity.dedup_key], first)
        self.transport.complete.assert_called_once()

    def test_reservation_is_visible_before_the_llm_returns(self):
        competing = NewsAnalysisPipeline(self.config, self.transport, self.store)

        def complete(config, messages):
            second = competing.analyze(self.article, approved_for_external_processing=True)
            self.assertEqual(second.error_code, "already_reserved")
            self.assertIsNone(self.store.records[second.identity.dedup_key])
            return json.dumps(self.payload)

        self.transport.complete.side_effect = complete
        self.assertEqual(self.analyze().status, NewsAnalysisStatus.SUCCEEDED)
        self.transport.complete.assert_called_once()

    def test_changed_content_prompt_schema_or_model_produces_new_keys(self):
        first = self.analyze()
        excerpt_changed = self.analyze(replace(self.article, excerpt=self.article.excerpt + " Tin bổ sung."))
        revision_changed = self.analyze(replace(self.article, content_hash="b" * 64))
        new_model = NewsAnalysisPipeline(
            replace(self.config, model="next-model"), self.transport, self.store
        ).analyze(self.article, approved_for_external_processing=True)
        new_provider = NewsAnalysisPipeline(
            replace(self.config, provider="other"),
            Mock(provider="other", **{"complete.return_value": json.dumps(self.payload)}),
            self.store,
        ).analyze(self.article, approved_for_external_processing=True)
        with patch(
            "cafeflow.news_analysis_pipeline.build_news_event_prompt",
            side_effect=lambda **kwargs: replace(build_news_event_prompt(**kwargs), prompt_hash="c" * 64),
        ):
            new_prompt = self.analyze()
        keys = {
            outcome.identity.dedup_key
            for outcome in (first, excerpt_changed, revision_changed, new_model, new_provider, new_prompt)
        }
        self.assertEqual(len(keys), 6)
        self.assertEqual(len(self.store.records), 6)
        identity = first.identity
        self.assertNotEqual(identity.dedup_key, replace(identity, schema_version="2.0.0").dedup_key)
        self.assertNotEqual(identity.dedup_key, replace(identity, prompt_version="v2").dedup_key)

    def test_known_failures_store_only_safe_code_and_no_analysis(self):
        response = Response()
        response.status_code = 429
        for failure, code in (
            (http.Timeout("fixture upstream detail"), "timeout"),
            (http.HTTPError("fixture upstream detail", response=response), "rate_limit"),
            ('{"one": 1, "one": 2}', "duplicate_json_key"),
            ('not JSON', "invalid_json"),
            (json.dumps(self.payload | {"article_id": "different-article"}), "article_mismatch"),
        ):
            with self.subTest(code=code):
                store = FixtureStore()
                self.transport.reset_mock()
                self.transport.complete.side_effect = [failure]
                pipeline = NewsAnalysisPipeline(self.config, self.transport, store)
                outcome = pipeline.analyze(self.article, approved_for_external_processing=True)
                self.assertEqual(outcome.status, NewsAnalysisStatus.FAILED)
                self.assertEqual(outcome.error_code, code)
                self.assertIsNone(outcome.analysis)
                self.assertEqual(outcome.semantic_review, ())
                self.assertIs(store.records[outcome.identity.dedup_key], outcome)
                repeated = pipeline.analyze(self.article, approved_for_external_processing=True)
                self.assertEqual(repeated.error_code, "already_reserved")
                self.transport.complete.assert_called_once()
                if code == "article_mismatch":
                    self.assertEqual(outcome.error_path, "$.article_id")

    def test_pipeline_uses_llm_retry_within_one_claim(self):
        self.transport.complete.side_effect = [http.Timeout(), http.Timeout()]
        pipeline = NewsAnalysisPipeline(
            replace(self.config, max_retries=1), self.transport, self.store
        )
        outcome = pipeline.analyze(self.article, approved_for_external_processing=True)
        self.assertEqual(outcome.status, NewsAnalysisStatus.FAILED)
        self.assertEqual(outcome.error_code, "timeout")
        self.assertEqual(self.transport.complete.call_count, 2)
        self.assertEqual(len(self.store.records), 1)

    def test_storage_failure_never_returns_success(self):
        store = Mock()
        store.reserve.return_value = "claim"
        store.finish.side_effect = RuntimeError("fixture storage failure")
        pipeline = NewsAnalysisPipeline(self.config, self.transport, store)
        with self.assertRaisesRegex(RuntimeError, "^fixture storage failure$"):
            pipeline.analyze(self.article, approved_for_external_processing=True)
        store.finish.assert_called_once()
