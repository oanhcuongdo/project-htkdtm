"""Contract tests for the versioned Superset database and dashboard bundle."""

import json
import ast
import os
from pathlib import Path
import tempfile
import unittest
from urllib.parse import quote
from zipfile import ZipFile

from build_bi_dashboard_bundle import CHART_SPECS, DATASETS, DASHBOARDS, build_bundle

class SupersetBundleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.previous_password = os.environ.get("ANALYTICS_RO_PASSWORD")
        self.previous_database = os.environ.get("DB_NAME")
        os.environ["ANALYTICS_RO_PASSWORD"] = "test:@/readonly?password"
        os.environ["DB_NAME"] = "learning_hub_test"
        self.temp_dir = tempfile.TemporaryDirectory()
        self.bundle_path = Path(self.temp_dir.name) / "smartedu-bi.zip"
        build_bundle(self.bundle_path)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()
        if self.previous_password is None:
            os.environ.pop("ANALYTICS_RO_PASSWORD", None)
        else:
            os.environ["ANALYTICS_RO_PASSWORD"] = self.previous_password
        if self.previous_database is None:
            os.environ.pop("DB_NAME", None)
        else:
            os.environ["DB_NAME"] = self.previous_database

    def _read_asset(self, archive: ZipFile, path: str) -> dict[str, object]:
        return json.loads(archive.read(f"smartedu_bi/{path}"))

    def test_datasource_uses_encoded_analytics_ro_credentials_and_safe_options(self):
        with ZipFile(self.bundle_path) as archive:
            database = self._read_asset(archive, "databases/analytics.yaml")

        uri = database["sqlalchemy_uri"]
        self.assertIn("analytics_ro:", uri)
        self.assertIn(quote("test:@/readonly?password", safe=""), uri)
        self.assertIn("@db:5432/learning_hub_test", uri)
        self.assertNotIn("learning_hub:", uri)
        for option in (
            "allow_ctas",
            "allow_cvas",
            "allow_dml",
            "allow_csv_upload",
            "expose_in_sqllab",
        ):
            self.assertIs(database[option], False)

    def test_every_dataset_exposes_provenance_and_refresh_fields_without_student_pii(self):
        with ZipFile(self.bundle_path) as archive:
            for dataset in DATASETS:
                asset = self._read_asset(archive, f"datasets/{dataset}.yaml")
                self.assertEqual(asset["schema"], "analytics")
                columns = {column["column_name"] for column in asset["columns"]}
                self.assertTrue({"environment", "source_name", "refreshed_at"} <= columns)
                self.assertFalse({"student_hash", "email", "full_name"} & columns)

    def test_dashboard_assets_keep_environment_filters_and_three_dashboard_names(self):
        with ZipFile(self.bundle_path) as archive:
            dashboards = [
                self._read_asset(archive, f"dashboards/{key}.yaml")
                for key in ("d1", "d2", "d3")
            ]

        self.assertEqual(len(dashboards), 3)
        self.assertTrue(all(dashboard["published"] for dashboard in dashboards))
        expected_filters = {
            "Thời gian",
            "Khóa học",
            "Danh mục",
            "Nguồn",
            "Môi trường",
            "Mô hình",
        }
        for dashboard in dashboards:
            filters = dashboard["metadata"]["native_filter_configuration"]
            self.assertEqual({item["name"] for item in filters}, expected_filters)
            self.assertIn("REAL/SANDBOX/DEMO", dashboard["description"])

        d2_filters = dashboards[1]["metadata"]["native_filter_configuration"]
        environment_filter = next(item for item in d2_filters if item["name"] == "Môi trường")
        self.assertEqual(environment_filter["defaultDataMask"]["filterState"]["value"], ["SANDBOX"])

    def test_dashboard_charts_cover_the_required_d1_d2_d3_kpis(self):
        required_metrics = {
            "d1": {
                "approved_courses", "skill_coverage", "missing_fields", "failed_batches",
            },
            "d2": {"valid_orders", "net_receipts", "conversion_7d"},
            "d3": {
                "enrollments", "completed_30d", "quiz_average", "impressions", "clicks",
                "recommendation_ctr", "evaluated_profiles", "ndcg_at_5_weighted",
            },
        }
        for dashboard in DASHBOARDS:
            dashboard_metrics = {
                metric_name
                for chart_index in dashboard["chart_indexes"]
                for metric_name in CHART_SPECS[chart_index]["metrics"]
            }
            self.assertTrue(required_metrics[dashboard["key"]] <= dashboard_metrics)

        ndcg_chart = next(spec for spec in CHART_SPECS if "ndcg_at_5_weighted" in spec["metrics"])
        self.assertIn("model_name", ndcg_chart["groupby"])

    def test_guarded_ratio_metrics_and_no_data_labels_are_exported(self):
        guarded_metrics = {
            "conversion_7d", "completed_30d", "quiz_average", "recommendation_ctr",
            "ndcg_at_5_weighted",
        }
        for dataset in DATASETS.values():
            for saved_metric in dataset["metrics"]:
                if saved_metric["metric_name"] in guarded_metrics:
                    self.assertIn("CASE WHEN", saved_metric["expression"].upper())
                    self.assertIn("NULLIF", saved_metric["expression"].upper())

        views_sql = (Path(__file__).parents[2] / "backend" / "alembic" / "sql" / "bi_dashboard_views.sql")
        sql = views_sql.read_text(encoding="utf-8")
        self.assertEqual(sql.count("'Chưa đủ dữ liệu'"), 6)
        for view_name in (
            "v_bi_d2_conversion_7d", "v_bi_d3_learning_summary",
            "v_bi_d3_recommendation_ctr", "v_bi_d3_ndcg_at_5",
        ):
            self.assertIn(f"analytics.{view_name}", sql)

    def test_saved_metric_aggregation_type_matches_its_sql_expression(self):
        with ZipFile(self.bundle_path) as archive:
            for dataset in DATASETS:
                asset = self._read_asset(archive, f"datasets/{dataset}.yaml")
                for saved_metric in asset["metrics"]:
                    expression = saved_metric["expression"].strip().upper()
                    expected_type = next(
                        (aggregate.lower() for aggregate in ("SUM", "AVG", "MIN", "MAX", "COUNT")
                         if expression.startswith(f"{aggregate}(")),
                        "custom",
                    )
                    self.assertEqual(saved_metric["metric_type"], expected_type)

    def test_alembic_migration_graph_has_unique_revision_ids_and_one_merge_head(self):
        revisions_dir = Path(__file__).parents[2] / "backend" / "alembic" / "versions"
        revisions = {}
        parents = {}
        for migration in revisions_dir.glob("*.py"):
            tree = ast.parse(migration.read_text(encoding="utf-8"), filename=str(migration))
            assignments = {
                target.id: ast.literal_eval(node.value)
                for node in tree.body
                if isinstance(node, (ast.Assign, ast.AnnAssign))
                for target in (node.targets if isinstance(node, ast.Assign) else [node.target])
                if isinstance(target, ast.Name)
                and target.id in {"revision", "down_revision"}
                and node.value is not None
            }
            revision = assignments.get("revision")
            if revision:
                self.assertNotIn(revision, revisions, f"duplicate Alembic revision {revision}")
                revisions[revision] = migration.name
                parent = assignments.get("down_revision")
                parents[revision] = set(parent) if isinstance(parent, (tuple, list)) else ({parent} if parent else set())

        merge = revisions_dir / "f1e2d3c4b5a6_merge_analytics_and_model_evaluation_heads.py"
        self.assertTrue(merge.exists())
        self.assertEqual(revisions["f1e2d3c4b5a6"], merge.name)
        heads = set(revisions) - {parent for ancestors in parents.values() for parent in ancestors}
        self.assertEqual(len(heads), 1, f"expected a single Alembic head, got {heads}")

    def test_database_grants_are_narrow_and_verified_at_startup(self):
        sql = (Path(__file__).parents[1] / "analytics_readonly.sql").read_text(encoding="utf-8")
        normalized = " ".join(sql.split()).lower()
        grant_script = (Path(__file__).parents[1] / "analytics_grants.sh").read_text(encoding="utf-8")

        self.assertIn("grant usage on schema analytics to analytics_ro", normalized)
        self.assertIn("grant select on all tables in schema analytics to analytics_ro", normalized)
        self.assertIn("alter default privileges for role", normalized)
        self.assertIn("revoke create on schema public from public", normalized)
        self.assertIn("from pg_auth_members", normalized)
        self.assertIn("analytics_ro_permissions_ok", normalized)
        self.assertIn("has_table_privilege('analytics_ro', relation.oid, 'delete')", normalized)
        self.assertIn('max_attempts="${ANALYTICS_SCHEMA_WAIT_ATTEMPTS:-60}"', grant_script)
        self.assertIn("analytics.v_bi_d3_ndcg_at_5", grant_script)


if __name__ == "__main__":
    unittest.main()
