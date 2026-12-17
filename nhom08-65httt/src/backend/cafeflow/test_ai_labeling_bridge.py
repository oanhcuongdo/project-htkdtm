import json
import tempfile
from pathlib import Path
from unittest import TestCase

import openpyxl

from cafeflow.ai_labeling_bridge import (
    compute_inter_annotator_agreement,
    export_provisional_bundle,
    load_approved_reference_excel,
)


def _write_fixture_files(tmpdir: Path, *, bad_topic: bool = False):
    manifest = [
        {
            "case_id": "DEV-001",
            "split": "DEVELOPMENT",
            "event_group_id": "eg-dev-1",
            "source_id": "noaa_climate_gov",
            "title": "ENSO update",
            "content_excerpt": "Neutral conditions.",
            "original_url": "https://example.test/dev-1",
            "raw_sha256": "a" * 64,
            "ai_right": "ALLOWED",
        },
        {
            "case_id": "HO-001",
            "split": "HOLDOUT",
            "event_group_id": "eg-ho-1",
            "source_id": "world_bank_okr",
            "title": "Coffee outlook",
            "content_excerpt": "Robusta exports rose.",
            "original_url": "https://example.test/ho-1",
            "raw_sha256": "b" * 64,
            "ai_right": "ALLOWED",
        },
        {
            "case_id": "HO-017",
            "split": "HOLDOUT",
            "event_group_id": "eg-ho-17",
            "source_id": "world_bank_okr",
            "title": "Third party note",
            "content_excerpt": "Restricted snippet.",
            "original_url": "https://example.test/ho-17",
            "raw_sha256": "c" * 64,
            "ai_right": "ALLOWED",
        },
    ]
    manifest_path = tmpdir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "REFERENCE_APPROVED"
    ws.append([
        "Sample ID", "Split", "Relevant", "Topics", "Event type", "Commodity",
        "Geography", "Event date", "Evidence", "Uncertainty", "Status", "Provenance", "URL", "SHA-256",
    ])
    ws.append([
        "DEV-001", "DEVELOPMENT", "UNCERTAIN", None, None, None, None, None,
        "No coffee mention.", "Ambiguous", "ACCEPTED_BY_HUY_AI_ASSISTED", "AI", "https://example.test/dev-1", "a" * 64,
    ])
    ws.append([
        "HO-001", "HOLDOUT", "TRUE", "bad_topic" if bad_topic else "exports, supply_demand",
        "export_shift", "robusta", "Vietnam", "2026-10", "Robusta exports rose.", None,
        "ACCEPTED_BY_HUY_AI_ASSISTED", "AI", "https://example.test/ho-1", "b" * 64,
    ])
    ws.append([
        "HO-017", "HOLDOUT", None, None, None, None, None, None,
        None, "Blocked", "BLOCKED_RIGHTS", "AI", "https://example.test/ho-17", "c" * 64,
    ])
    excel_path = tmpdir / "approved.xlsx"
    wb.save(excel_path)
    return excel_path, manifest_path


class AILabelingBridgeTests(TestCase):
    def test_preserves_uncertain_excludes_blocked_and_marks_provisional(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmpdir = Path(tmp)
            excel_path, manifest_path = _write_fixture_files(tmpdir)
            bundle = load_approved_reference_excel(excel_path, manifest_path)
            self.assertEqual(bundle["label_provenance"], "AI_ASSISTED_PROVISIONAL")
            self.assertFalse(bundle["is_independent_human_gold"])
            self.assertEqual(bundle["counts"]["eligible_for_gemini"], 2)
            self.assertEqual(bundle["counts"]["blocked_from_gemini"], 1)

            dev_case = bundle["development"]["cases"][0]
            self.assertIsNone(dev_case["relevant"])
            self.assertEqual(dev_case["reference_relevant"], "UNCERTAIN")
            self.assertTrue(dev_case["eligible_for_gemini"])

            ho_17 = next(c for c in bundle["holdout"]["cases"] if c["id"] == "HO-017")
            self.assertFalse(ho_17["eligible_for_gemini"])
            self.assertEqual(ho_17["reference_relevant"], "BLOCKED")

            summary = export_provisional_bundle(excel_path, manifest_path, tmpdir / "out")
            self.assertEqual(summary["counts"]["total"], 3)
            self.assertTrue((tmpdir / "out" / "development_ai_provisional.json").exists())

    def test_rejects_unknown_topic(self):
        with tempfile.TemporaryDirectory() as tmp:
            excel_path, manifest_path = _write_fixture_files(Path(tmp), bad_topic=True)
            with self.assertRaises(ValueError):
                load_approved_reference_excel(excel_path, manifest_path)

    def test_inter_annotator_agreement_skips_blocked_and_computes_kappa(self):
        ref = [
            {"id": "DEV-001", "reference_relevant": "TRUE", "topics": ["exports"]},
            {"id": "DEV-002", "reference_relevant": "FALSE", "topics": []},
            {"id": "HO-017", "reference_relevant": "BLOCKED", "topics": []},
        ]
        ind = [
            {"id": "DEV-001", "reference_relevant": "TRUE", "topics": ["exports"]},
            {"id": "DEV-002", "reference_relevant": "TRUE", "topics": ["exports"]},
            {"id": "HO-017", "reference_relevant": "FALSE", "topics": []},
        ]
        res = compute_inter_annotator_agreement(ref, ind)
        self.assertEqual(res["paired_count"], 2)
        self.assertEqual(res["relevant_exact_rate"], 0.5)
        self.assertEqual(res["topics_exact_rate"], 0.5)
        self.assertEqual(res["cohen_kappa_relevant"], 0.0)
