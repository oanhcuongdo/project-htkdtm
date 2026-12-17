"""Build a versioned Superset asset bundle for the SmartEdu BI dashboards."""

import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
from zipfile import ZIP_DEFLATED, ZipFile


EXPORT_VERSION = "1.0.0"
DATABASE_UUID = "f239d2bf-75ed-5b63-a2e4-90429fc9dd17"
UUID_NAMESPACE = uuid.UUID("cb9144eb-769b-4a46-8a56-45b09dc1c211")


def stable_uuid(name: str) -> str:
    return str(uuid.uuid5(UUID_NAMESPACE, name))


def column(
    name: str,
    type_name: str,
    *,
    datetime_column: bool = False,
    measure: bool = False,
) -> dict[str, object]:
    return {
        "column_name": name,
        "type": type_name,
        "is_dttm": datetime_column,
        "is_active": True,
        "groupby": not measure,
        "filterable": not measure,
    }


def metric(name: str, expression: str, label: str, number_format: str = ",.1f") -> dict[str, str]:
    normalized_expression = expression.strip().upper()
    metric_type = next(
        (
            aggregate.lower()
            for aggregate in ("SUM", "AVG", "MIN", "MAX", "COUNT")
            if normalized_expression.startswith(f"{aggregate}(")
        ),
        "custom",
    )
    return {
        "metric_name": name,
        "expression": expression,
        "metric_type": metric_type,
        "verbose_name": label,
        "d3format": number_format,
    }


COMMON_COLUMNS = [
    column("event_date", "DATE", datetime_column=True),
    column("course_key", "BIGINT"),
    column("course_title", "VARCHAR"),
    column("category_key", "BIGINT"),
    column("category_name", "VARCHAR"),
    column("source_name", "VARCHAR"),
    column("environment", "VARCHAR"),
    column("model_name", "VARCHAR"),
    column("metric_status", "VARCHAR"),
    column("refreshed_at", "TIMESTAMP"),
]

DATASETS: dict[str, dict[str, object]] = {
    "v_bi_d1_dataset_supply": {
        "description": "D1 - nguồn cung khóa, độ phủ kỹ năng và tỷ lệ thiếu trường.",
        "columns": COMMON_COLUMNS
        + [
            column("approved_course_count", "INTEGER", measure=True),
            column("skill_covered_course_count", "INTEGER", measure=True),
            column("skill_coverage_percent", "NUMERIC", measure=True),
            column("verified_skill_count", "BIGINT", measure=True),
            column("missing_fields_count", "INTEGER", measure=True),
            column("missing_fields_percent", "NUMERIC", measure=True),
        ],
        "metrics": [
            metric("approved_courses", "SUM(approved_course_count)", "Khóa học đã duyệt", ",.0f"),
            metric("skill_coverage", "AVG(skill_coverage_percent)", "Độ phủ kỹ năng (%)", ".1f"),
            metric("missing_fields", "AVG(missing_fields_percent)", "Trường thiếu (%)", ".1f"),
            metric("verified_skills", "SUM(verified_skill_count)", "Kỹ năng đã xác minh", ",.0f"),
        ],
    },
    "v_bi_d1_batch_quality": {
        "description": "D1 - trạng thái và số dòng của từng batch ETL.",
        "columns": COMMON_COLUMNS
        + [
            column("batch_id", "VARCHAR"),
            column("batch_status", "VARCHAR"),
            column("rows_read", "INTEGER", measure=True),
            column("rows_inserted", "INTEGER", measure=True),
            column("rows_updated", "INTEGER", measure=True),
            column("rows_rejected", "INTEGER", measure=True),
            column("failed_batch_count", "INTEGER", measure=True),
        ],
        "metrics": [
            metric("failed_batches", "SUM(failed_batch_count)", "Batch lỗi", ",.0f"),
            metric("rows_read", "MAX(rows_read)", "Dòng đã đọc", ",.0f"),
            metric("rows_rejected", "MAX(rows_rejected)", "Dòng bị từ chối", ",.0f"),
        ],
    },
    "v_bi_d2_cash_summary": {
        "description": "D2 - dòng tiền theo ngày, khóa học và môi trường.",
        "columns": COMMON_COLUMNS
        + [
            column("currency_code", "VARCHAR"),
            column("valid_order_count", "BIGINT", measure=True),
            column("gross_receipts_minor", "BIGINT", measure=True),
            column("refunds_minor", "BIGINT", measure=True),
            column("net_receipts_minor", "BIGINT", measure=True),
        ],
        "metrics": [
            metric("valid_orders", "SUM(valid_order_count)", "Giao dịch thanh toán", ",.0f"),
            metric("gross_receipts", "SUM(gross_receipts_minor)", "Tổng thu (đồng)", ",.0f"),
            metric("refunds", "SUM(refunds_minor)", "Hoàn tiền (đồng)", ",.0f"),
            metric("net_receipts", "SUM(net_receipts_minor)", "Thu ròng (đồng)", ",.0f"),
        ],
    },
    "v_bi_d2_conversion_7d": {
        "description": "D2 - chuyển đổi lượt xem sang thanh toán trong cohort 7 ngày đã trưởng thành.",
        "columns": COMMON_COLUMNS
        + [
            column("eligible_view_count", "BIGINT", measure=True),
            column("converted_view_count", "BIGINT", measure=True),
            column("conversion_percent", "NUMERIC", measure=True),
        ],
        "metrics": [
            metric("eligible_views", "SUM(eligible_view_count)", "Lượt xem đủ điều kiện", ",.0f"),
            metric("converted_views", "SUM(converted_view_count)", "Lượt xem chuyển đổi", ",.0f"),
            metric(
                "conversion_7d",
                "CASE WHEN SUM(eligible_view_count) = 0 THEN NULL "
                "ELSE 100.0 * SUM(converted_view_count)::numeric "
                "/ NULLIF(SUM(eligible_view_count), 0) END",
                "Chuyển đổi 7 ngày (%)",
                ".1f",
            ),
        ],
    },
    "v_bi_d3_learning_summary": {
        "description": "D3 - ghi danh, hoàn thành cohort 30 ngày và điểm quiz có trọng số.",
        "columns": [c for c in COMMON_COLUMNS if c["column_name"] != "metric_status"]
        + [
            column("enrollment_count", "BIGINT", measure=True),
            column("mature_30d_enrollment_count", "BIGINT", measure=True),
            column("completed_within_30d_count", "BIGINT", measure=True),
            column("quiz_score_sum", "NUMERIC", measure=True),
            column("quiz_score_count", "BIGINT", measure=True),
            column("completion_30d_percent", "NUMERIC", measure=True),
            column("completion_status", "VARCHAR"),
            column("average_quiz_score", "NUMERIC", measure=True),
            column("quiz_status", "VARCHAR"),
        ],
        "metrics": [
            metric("enrollments", "SUM(enrollment_count)", "Ghi danh", ",.0f"),
            metric(
                "completed_30d",
                "CASE WHEN SUM(mature_30d_enrollment_count) = 0 THEN NULL "
                "ELSE 100.0 * SUM(completed_within_30d_count)::numeric "
                "/ NULLIF(SUM(mature_30d_enrollment_count), 0) END",
                "Hoàn thành cohort 30 ngày (%)",
                ".1f",
            ),
            metric(
                "quiz_average",
                "CASE WHEN SUM(quiz_score_count) = 0 THEN NULL "
                "ELSE SUM(quiz_score_sum)::numeric / NULLIF(SUM(quiz_score_count), 0) END",
                "Điểm quiz trung bình",
                ".2f",
            ),
        ],
    },
    "v_bi_d3_recommendation_ctr": {
        "description": "D3 - lượt hiển thị, click và CTR theo phiên bản mô hình.",
        "columns": COMMON_COLUMNS
        + [
            column("impression_count", "BIGINT", measure=True),
            column("click_count", "BIGINT", measure=True),
            column("ctr_percent", "NUMERIC", measure=True),
        ],
        "metrics": [
            metric("impressions", "SUM(impression_count)", "Lượt hiển thị", ",.0f"),
            metric("clicks", "SUM(click_count)", "Lượt click", ",.0f"),
            metric(
                "recommendation_ctr",
                "CASE WHEN SUM(impression_count) = 0 THEN NULL "
                "ELSE 100.0 * SUM(click_count)::numeric "
                "/ NULLIF(SUM(impression_count), 0) END",
                "CTR gợi ý (%)",
                ".1f",
            ),
        ],
    },
    "v_bi_d3_ndcg_at_5": {
        "description": "D3 - NDCG@5 có trọng số theo số hồ sơ đánh giá cho M0/M1/M2.",
        "columns": COMMON_COLUMNS
        + [
            column("evaluated_profile_count", "BIGINT", measure=True),
            column("ndcg_at_5", "NUMERIC", measure=True),
        ],
        "metrics": [
            metric("evaluated_profiles", "SUM(evaluated_profile_count)", "Hồ sơ đánh giá", ",.0f"),
            metric(
                "ndcg_at_5_weighted",
                "CASE WHEN SUM(evaluated_profile_count) = 0 THEN NULL "
                "ELSE SUM(ndcg_at_5 * evaluated_profile_count)::numeric "
                "/ NULLIF(SUM(evaluated_profile_count), 0) END",
                "NDCG@5",
                ".4f",
            ),
        ],
    },
}


CHART_SPECS = [
    {
        "name": "D1 - Nguồn cung và chất lượng dữ liệu",
        "dataset": "v_bi_d1_dataset_supply",
        "groupby": ["source_name", "category_name", "environment", "metric_status", "refreshed_at"],
        "metrics": ["approved_courses", "skill_coverage", "missing_fields", "verified_skills"],
    },
    {
        "name": "D1 - Lỗi và đối soát batch ETL",
        "dataset": "v_bi_d1_batch_quality",
        "groupby": [
            "event_date", "batch_id", "batch_status", "source_name", "environment",
            "metric_status", "refreshed_at",
        ],
        "metrics": ["failed_batches", "rows_read", "rows_rejected"],
    },
    {
        "name": "D2 - Đơn hợp lệ và thu ròng",
        "dataset": "v_bi_d2_cash_summary",
        "groupby": [
            "event_date", "course_title", "category_name", "source_name",
            "environment", "currency_code", "refreshed_at",
        ],
        "metrics": ["valid_orders", "gross_receipts", "refunds", "net_receipts"],
    },
    {
        "name": "D2 - Chuyển đổi xem sang mua cohort 7 ngày",
        "dataset": "v_bi_d2_conversion_7d",
        "groupby": [
            "event_date", "course_title", "category_name", "source_name",
            "environment", "metric_status", "refreshed_at",
        ],
        "metrics": ["eligible_views", "converted_views", "conversion_7d"],
    },
    {
        "name": "D3 - Ghi danh, hoàn thành 30 ngày và điểm quiz",
        "dataset": "v_bi_d3_learning_summary",
        "groupby": [
            "event_date", "course_title", "category_name", "source_name",
            "environment", "completion_status", "quiz_status", "refreshed_at",
        ],
        "metrics": ["enrollments", "completed_30d", "quiz_average"],
    },
    {
        "name": "D3 - CTR gợi ý theo mô hình",
        "dataset": "v_bi_d3_recommendation_ctr",
        "groupby": [
            "event_date", "course_title", "category_name", "source_name",
            "model_name", "environment", "metric_status", "refreshed_at",
        ],
        "metrics": ["impressions", "clicks", "recommendation_ctr"],
    },
    {
        "name": "D3 - So sánh NDCG@5 M0 / M1 / M2",
        "dataset": "v_bi_d3_ndcg_at_5",
        "groupby": [
            "event_date", "course_title", "category_name", "source_name",
            "model_name", "environment", "metric_status", "refreshed_at",
        ],
        "metrics": ["evaluated_profiles", "ndcg_at_5_weighted"],
    },
]


DASHBOARDS = [
    {
        "key": "d1",
        "title": "D1 - Dataset & Nguồn cung",
        "chart_indexes": [0, 1],
    },
    {
        "key": "d2",
        "title": "D2 - Kinh doanh & Vận hành",
        "chart_indexes": [2, 3],
    },
    {
        "key": "d3",
        "title": "D3 - Đào tạo & AI",
        "chart_indexes": [4, 5, 6],
    },
]


def analytics_database_uri() -> str:
    override = os.environ.get("SUPERSET_ANALYTICS_DATABASE_URI")
    if override:
        return override
    password = os.environ["ANALYTICS_RO_PASSWORD"]
    database_name = os.environ.get("DB_NAME", "learning_hub")
    return (
        "postgresql+psycopg2://analytics_ro:"
        f"{quote(password, safe='')}@db:5432/{quote(database_name, safe='')}"
    )


def add_json_asset(bundle: ZipFile, relative_path: str, content: dict[str, object]) -> None:
    archive_path = f"smartedu_bi/{relative_path}"
    bundle.writestr(
        archive_path,
        json.dumps(content, ensure_ascii=False, indent=2).encode("utf-8"),
    )


def dashboard_position(chart_configs: list[dict[str, object]]) -> dict[str, object]:
    position: dict[str, object] = {
        "ROOT_ID": {
            "id": "ROOT_ID",
            "type": "ROOT",
            "children": ["GRID_ID"],
            "parents": [],
            "meta": {},
        },
        "GRID_ID": {
            "id": "GRID_ID",
            "type": "GRID",
            "children": [],
            "parents": ["ROOT_ID"],
            "meta": {},
        },
    }
    grid = position["GRID_ID"]
    assert isinstance(grid, dict)

    for row_index, start in enumerate(range(0, len(chart_configs), 2), start=1):
        row_id = f"ROW-{row_index}"
        chart_row = chart_configs[start : start + 2]
        grid["children"].append(row_id)
        position[row_id] = {
            "id": row_id,
            "type": "ROW",
            "children": [],
            "parents": ["ROOT_ID", "GRID_ID"],
            "meta": {"background": "BACKGROUND_TRANSPARENT"},
        }
        row = position[row_id]
        assert isinstance(row, dict)
        for chart_index, chart in enumerate(chart_row):
            chart_uuid = str(chart["uuid"])
            chart_id = f"CHART-{chart_uuid}"
            row["children"].append(chart_id)
            position[chart_id] = {
                "id": chart_id,
                "type": "CHART",
                "children": [],
                "parents": ["ROOT_ID", "GRID_ID", row_id],
                "meta": {
                    "chartId": start + chart_index + 1,
                    "height": 50,
                    "width": 6 if len(chart_row) == 2 else 12,
                    "uuid": chart_uuid,
                    "sliceName": chart["slice_name"],
                },
            }
    return position


def native_filters(
    dashboard_key: str,
    dataset_uuids: dict[str, str],
    chart_indexes: list[int],
) -> list[dict[str, object]]:
    dashboard_chart_indexes = set(chart_indexes)

    def filter_config(
        name: str,
        column_name: str | None,
        target_datasets: list[str],
        applicable_charts: set[int],
        filter_type: str = "filter_select",
        default_value: list[str] | None = None,
    ) -> dict[str, object]:
        excluded = [
            local_index
            for local_index, index in enumerate(chart_indexes, start=1)
            if index not in applicable_charts
        ]
        if filter_type == "filter_time":
            return {
                "id": f"NATIVE_FILTER-{dashboard_key}-{name.lower().replace(' ', '-')}",
                "name": name,
                "type": "NATIVE_FILTER",
                "filterType": "filter_time",
                "targets": [{}],
                "defaultDataMask": {
                    "extraFormData": {},
                    "filterState": {},
                    "ownState": {},
                },
                "controlValues": {},
                "cascadeParentIds": [],
                "scope": {"rootPath": ["ROOT_ID"], "excluded": excluded},
            }

        primary_dataset = target_datasets[0] if target_datasets else None
        targets = (
            [
                {
                    "datasetUuid": dataset_uuids[primary_dataset],
                    "column": {"name": column_name},
                }
            ]
            if column_name and primary_dataset
            else [{}]
        )
        return {
            "id": f"NATIVE_FILTER-{dashboard_key}-{name.lower().replace(' ', '-')}",
            "name": name,
            "type": "NATIVE_FILTER",
            "filterType": filter_type,
            "targets": targets,
            "defaultDataMask": {
                "extraFormData": (
                    {"filters": [{"col": column_name, "op": "IN", "val": default_value}]}
                    if default_value and column_name
                    else {}
                ),
                "filterState": {"value": default_value},
                "ownState": {},
            },
            "controlValues": {
                "enableEmptyFilter": False,
                "defaultToFirstItem": False,
                "multiSelect": True,
                "searchAllOptions": True,
            },
            "cascadeParentIds": [],
            "scope": {"rootPath": ["ROOT_ID"], "excluded": excluded},
        }

    all_datasets = sorted({str(CHART_SPECS[index]["dataset"]) for index in chart_indexes})
    course_charts = {
        index for index in chart_indexes
        if CHART_SPECS[index]["dataset"] != "v_bi_d1_batch_quality"
    }
    model_charts = {
        index for index in chart_indexes
        if CHART_SPECS[index]["dataset"] in {
            "v_bi_d3_recommendation_ctr",
            "v_bi_d3_ndcg_at_5",
        }
    }
    filters = [
        filter_config("Thời gian", "event_date", all_datasets, dashboard_chart_indexes, "filter_time"),
        filter_config("Khóa học", "course_title", all_datasets, course_charts),
        filter_config("Danh mục", "category_name", all_datasets, course_charts),
        filter_config("Nguồn", "source_name", all_datasets, dashboard_chart_indexes),
        filter_config(
            "Môi trường",
            "environment",
            all_datasets,
            dashboard_chart_indexes,
            default_value=["SANDBOX"] if dashboard_key == "d2" else None,
        ),
        filter_config("Mô hình", "model_name", all_datasets, model_charts),
    ]
    return filters


def build_bundle(output_path: Path) -> None:
    database_uri = analytics_database_uri()
    dataset_uuids = {
        table_name: stable_uuid(f"dataset:{table_name}") for table_name in DATASETS
    }
    chart_configs: list[dict[str, object]] = []

    with ZipFile(output_path, "w", compression=ZIP_DEFLATED) as bundle:
        add_json_asset(
            bundle,
            "metadata.yaml",
            {
                "version": EXPORT_VERSION,
                "type": "Dashboard",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )
        add_json_asset(
            bundle,
            "databases/analytics.yaml",
            {
                "database_name": "Analytics",
                "sqlalchemy_uri": database_uri,
                "cache_timeout": 300,
                "expose_in_sqllab": False,
                "allow_run_async": False,
                "allow_ctas": False,
                "allow_cvas": False,
                "allow_dml": False,
                "allow_csv_upload": False,
                "impersonate_user": False,
                "extra": {},
                "uuid": DATABASE_UUID,
                "version": EXPORT_VERSION,
            },
        )

        for table_name, dataset in DATASETS.items():
            add_json_asset(
                bundle,
                f"datasets/{table_name}.yaml",
                {
                    "table_name": table_name,
                    "main_dttm_col": "event_date",
                    "description": dataset["description"],
                    "schema": "analytics",
                    "filter_select_enabled": True,
                    "uuid": dataset_uuids[table_name],
                    "columns": dataset["columns"],
                    "metrics": dataset["metrics"],
                    "version": EXPORT_VERSION,
                    "database_uuid": DATABASE_UUID,
                },
            )

        for chart_index, spec in enumerate(CHART_SPECS):
            chart_uuid = stable_uuid(f"chart:{chart_index}:{spec['name']}")
            chart = {
                "slice_name": spec["name"],
                "description": (
                    "Nguồn dữ liệu hiển thị môi trường REAL/SANDBOX/DEMO, trạng thái "
                    "mẫu số và thời điểm refresh."
                ),
                "viz_type": "table",
                "params": {
                    "datasource": "0__table",
                    "viz_type": "table",
                    "query_mode": "aggregate",
                    "groupby": spec["groupby"],
                    "metrics": spec["metrics"],
                    "row_limit": 1000,
                    "server_pagination": True,
                    "include_search": True,
                    "order_by_cols": [],
                    "table_timestamp_format": "smart_date",
                },
                "uuid": chart_uuid,
                "dataset_uuid": dataset_uuids[str(spec["dataset"])],
                "version": EXPORT_VERSION,
            }
            chart_configs.append(chart)
            add_json_asset(bundle, f"charts/{chart_uuid}.yaml", chart)

        for dashboard in DASHBOARDS:
            indexes = list(dashboard["chart_indexes"])
            charts = [chart_configs[index] for index in indexes]
            dashboard_uuid = stable_uuid(f"dashboard:{dashboard['key']}")
            filters = native_filters(
                str(dashboard["key"]),
                dataset_uuids,
                indexes,
            )
            asset = {
                "dashboard_title": dashboard["title"],
                "description": (
                    "SmartEdu BI. Nguồn REAL/SANDBOX/DEMO và thời điểm refresh được "
                    "hiển thị trong từng bảng; chỉ số có mẫu số bằng 0 ghi rõ "
                    "'Chưa đủ dữ liệu'."
                ),
                "slug": f"smartedu-{dashboard['key']}",
                "uuid": dashboard_uuid,
                "position": dashboard_position(charts),
                "metadata": {
                    "native_filter_configuration": filters,
                    "show_chart_timestamps": True,
                    "cross_filters_enabled": True,
                },
                "version": EXPORT_VERSION,
                "published": True,
                "tags": ["SmartEdu", "BI"],
            }
            add_json_asset(
                bundle,
                f"dashboards/{dashboard['key']}.yaml",
                asset,
            )


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: build_bi_dashboard_bundle.py OUTPUT_ZIP")
    build_bundle(Path(sys.argv[1]))


if __name__ == "__main__":
    main()
