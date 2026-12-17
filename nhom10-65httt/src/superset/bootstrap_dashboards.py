"""
Tự động khởi tạo Database, Datasets, 8 Biểu đồ & 2 Dashboard BI trên Apache Superset
cho dự án Hotel BI (Nhóm 10 - 65HTTT | Bùi Ngọc Tùng Sơn - 2351160546).

Chạy bên trong container Superset:
  docker exec hotel_bi_superset python /app/bootstrap_dashboards.py
"""
import json
import urllib.error
import urllib.request
import uuid
import psycopg2

BASE = "http://127.0.0.1:8088"
DB_URI = "postgresql+psycopg2://superset:superset@postgres:5432/superset_meta"
PG_DSN = "host=postgres port=5432 dbname=superset_meta user=superset password=superset"
DB_NAME = "Hotel BI Analytics (PostgreSQL)"


def api(method, path, payload=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"{method} {path} -> HTTP {e.code}: {body[:500]}") from e


def pg_scalar(sql, params=()):
    with psycopg2.connect(PG_DSN) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            row = cur.fetchone()
            return row[0] if row else None


def login():
    res = api("POST", "/api/v1/security/login", {
        "username": "admin",
        "password": "admin",
        "provider": "db",
        "refresh": True,
    })
    return res["access_token"]


def ensure_database(token):
    db_id = pg_scalar("SELECT id FROM dbs WHERE database_name = %s", (DB_NAME,))
    if db_id:
        return db_id
    res = api("POST", "/api/v1/database/", {
        "database_name": DB_NAME,
        "engine": "postgresql",
        "sqlalchemy_uri": DB_URI,
        "expose_in_sqllab": True,
        "allow_run_async": False,
    }, token=token)
    return res["id"]


def ensure_dataset(token, db_id, table_name):
    ds_id = pg_scalar("SELECT id FROM tables WHERE table_name = %s AND database_id = %s", (table_name, db_id))
    if ds_id:
        return ds_id
    res = api("POST", "/api/v1/dataset/", {
        "database": db_id,
        "schema": "public",
        "table_name": table_name,
    }, token=token)
    return res["id"]


def ensure_chart(token, slice_name, datasource_id, viz_type, params):
    full_params = {"datasource": f"{datasource_id}__table", **params}
    params_json = json.dumps(full_params, ensure_ascii=False)
    with psycopg2.connect(PG_DSN) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM slices WHERE slice_name = %s", (slice_name,))
            row = cur.fetchone()
            if row:
                chart_id = row[0]
                cur.execute(
                    """
                    UPDATE slices
                    SET datasource_id = %s, datasource_type = 'table', viz_type = %s,
                        params = %s, changed_on = NOW()
                    WHERE id = %s
                    """,
                    (datasource_id, viz_type, params_json, chart_id),
                )
            else:
                cur.execute(
                    """
                    INSERT INTO slices (
                        slice_name, datasource_id, datasource_type, viz_type, params,
                        uuid, created_by_fk, changed_by_fk, created_on, changed_on, is_managed_externally
                    ) VALUES (%s, %s, 'table', %s, %s, %s, 1, 1, NOW(), NOW(), FALSE)
                    RETURNING id
                    """,
                    (slice_name, datasource_id, viz_type, params_json, str(uuid.uuid4())),
                )
                chart_id = cur.fetchone()[0]
                cur.execute(
                    "INSERT INTO slice_user (user_id, slice_id) VALUES (1, %s) ON CONFLICT DO NOTHING",
                    (chart_id,),
                )
        conn.commit()
    return chart_id


def build_position_json(title, chart_pairs):
    pos = {
        "DASHBOARD_VERSION_KEY": "v2",
        "ROOT_ID": {"type": "ROOT", "id": "ROOT_ID", "children": ["GRID_ID"]},
        "GRID_ID": {"type": "GRID", "id": "GRID_ID", "children": [], "parents": ["ROOT_ID"]},
        "HEADER_ID": {"type": "HEADER", "id": "HEADER_ID", "meta": {"text": title}},
    }
    for row_idx in range(0, len(chart_pairs), 2):
        row_id = f"ROW-{row_idx // 2 + 1}"
        pair = chart_pairs[row_idx:row_idx + 2]
        children = []
        for c_id, c_name in pair:
            chart_key = f"CHART-{c_id}"
            children.append(chart_key)
            pos[chart_key] = {
                "type": "CHART",
                "id": chart_key,
                "children": [],
                "parents": ["ROOT_ID", "GRID_ID", row_id],
                "meta": {
                    "chartId": c_id,
                    "height": 54,
                    "sliceName": c_name,
                    "uuid": f"hotel-bi-chart-{c_id}",
                    "width": 6 if len(pair) == 2 else 12,
                },
            }
        pos[row_id] = {
            "type": "ROW",
            "id": row_id,
            "children": children,
            "parents": ["ROOT_ID", "GRID_ID"],
            "meta": {"background": "BACKGROUND_TRANSPARENT"},
        }
        pos["GRID_ID"]["children"].append(row_id)
    return pos


def ensure_dashboard(token, slug, title, chart_pairs):
    pos_json = json.dumps(build_position_json(title, chart_pairs), ensure_ascii=False)
    meta_json = json.dumps({
        "refresh_frequency": 0,
        "color_scheme": "supersetColors",
        "cross_filters_enabled": True,
        "show_native_filters": False,
    })
    with psycopg2.connect(PG_DSN) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM dashboards WHERE slug = %s", (slug,))
            row = cur.fetchone()
            if row:
                dash_id = row[0]
                cur.execute(
                    """
                    UPDATE dashboards
                    SET dashboard_title = %s, published = TRUE, position_json = %s,
                        json_metadata = %s, changed_on = NOW()
                    WHERE id = %s
                    """,
                    (title, pos_json, meta_json, dash_id),
                )
            else:
                cur.execute(
                    """
                    INSERT INTO dashboards (
                        dashboard_title, slug, published, position_json, json_metadata,
                        uuid, created_by_fk, changed_by_fk, created_on, changed_on, is_managed_externally
                    ) VALUES (%s, %s, TRUE, %s, %s, %s, 1, 1, NOW(), NOW(), FALSE)
                    RETURNING id
                    """,
                    (title, slug, pos_json, meta_json, str(uuid.uuid4())),
                )
                dash_id = cur.fetchone()[0]
                cur.execute(
                    "INSERT INTO dashboard_user (user_id, dashboard_id) VALUES (1, %s) ON CONFLICT DO NOTHING",
                    (dash_id,),
                )
            for c_id, _ in chart_pairs:
                cur.execute(
                    "INSERT INTO dashboard_slices (dashboard_id, slice_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                    (dash_id, c_id),
                )
        conn.commit()
    return dash_id


def grant_public_access():
    """Cấp quyền đọc công khai (Public role) cho phép nhúng iframe không cần đăng nhập lại."""
    from superset.app import create_app
    app = create_app()
    with app.app_context():
        sm = app.appbuilder.sm
        public_role = sm.find_role("Public")
        gamma_role = sm.find_role("Gamma")
        if public_role and gamma_role:
            for perm in gamma_role.permissions:
                if perm not in public_role.permissions:
                    public_role.permissions.append(perm)
        pvm = sm.find_permission_view_menu("all_datasource_access", "all_datasource_access")
        if public_role and pvm and pvm not in public_role.permissions:
            public_role.permissions.append(pvm)
        sm.get_session.commit()
    print("[OK] Đã cấp quyền đọc công khai (Public role) cho iframe nhúng.")


def main():
    token = login()
    db_id = ensure_database(token)
    ds_price = ensure_dataset(token, db_id, "v_superset_price_detail")
    ds_kpi = ensure_dataset(token, db_id, "v_superset_kpi_monthly")
    print(f"[OK] DB id={db_id} | Datasets: price={ds_price}, kpi={ds_kpi}")

    # --- Dashboard 1: Tổng quan thị trường & Giá phòng ---
    c1 = ensure_chart(token, "Giá phòng TB theo Thành phố (Triệu VNĐ)", ds_price, "echarts_timeseries_bar", {
        "viz_type": "echarts_timeseries_bar",
        "x_axis": "city",
        "metrics": [{
            "expressionType": "SIMPLE",
            "column": {"column_name": "price_million_vnd"},
            "aggregate": "AVG",
            "label": "Giá TB (triệu VNĐ)",
        }],
        "orderby": [[{
            "expressionType": "SIMPLE",
            "column": {"column_name": "price_million_vnd"},
            "aggregate": "AVG",
            "label": "Giá TB (triệu VNĐ)",
        }, False]],
        "row_limit": 15,
        "orientation": "horizontal",
        "show_legend": False,
        "color_scheme": "supersetColors",
    })

    c2 = ensure_chart(token, "Phân bổ Khách sạn theo Hạng sao", ds_price, "pie", {
        "viz_type": "pie",
        "groupby": ["star_segment"],
        "metric": {"expressionType": "SQL", "sqlExpression": "COUNT(DISTINCT hotel_id)", "label": "Số khách sạn"},
        "donut": True,
        "show_labels": True,
        "label_type": "key_percent",
        "color_scheme": "supersetColors",
    })

    c3 = ensure_chart(token, "Xu hướng giá phòng trung bình theo tháng (Triệu VNĐ)", ds_price, "echarts_timeseries_line", {
        "viz_type": "echarts_timeseries_line",
        "x_axis": "captured_month",
        "metrics": [{
            "expressionType": "SIMPLE",
            "column": {"column_name": "price_million_vnd"},
            "aggregate": "AVG",
            "label": "Giá TB (triệu VNĐ)",
        }],
        "show_legend": True,
        "markerEnabled": True,
        "color_scheme": "supersetColors",
    })

    c4 = ensure_chart(token, "Top 10 Khách sạn giá trung bình cao nhất", ds_price, "table", {
        "viz_type": "table",
        "query_mode": "aggregate",
        "groupby": ["hotel_name", "city", "star_segment"],
        "metrics": [
            {"expressionType": "SIMPLE", "column": {"column_name": "price_million_vnd"}, "aggregate": "AVG", "label": "Giá TB (tr VNĐ)"},
            {"expressionType": "SIMPLE", "column": {"column_name": "snapshot_id"}, "aggregate": "COUNT", "label": "Số snapshot"},
        ],
        "row_limit": 10,
        "order_desc": True,
        "include_search": True,
    })

    d1 = ensure_dashboard(token, "hotel-market-overview", "Hotel BI — Tổng quan thị trường & Giá phòng", [
        (c1, "Giá phòng TB theo Thành phố (Triệu VNĐ)"),
        (c2, "Phân bổ Khách sạn theo Hạng sao"),
        (c3, "Xu hướng giá phòng trung bình theo tháng (Triệu VNĐ)"),
        (c4, "Top 10 Khách sạn giá trung bình cao nhất"),
    ])

    # --- Dashboard 2: Hiệu quả vận hành (Occupancy, ADR, RevPAR) ---
    k1 = ensure_chart(token, "Tổng doanh thu phòng theo tháng (Tỷ VNĐ)", ds_kpi, "echarts_timeseries_bar", {
        "viz_type": "echarts_timeseries_bar",
        "x_axis": "month_label",
        "metrics": [{
            "expressionType": "SIMPLE",
            "column": {"column_name": "revenue_billion_vnd"},
            "aggregate": "SUM",
            "label": "Doanh thu (tỷ VNĐ)",
        }],
        "show_legend": False,
        "color_scheme": "supersetColors",
    })

    k2 = ensure_chart(token, "Công suất phòng trung bình theo tháng (%)", ds_kpi, "echarts_timeseries_line", {
        "viz_type": "echarts_timeseries_line",
        "x_axis": "month_label",
        "metrics": [{
            "expressionType": "SIMPLE",
            "column": {"column_name": "occupancy_rate_pct"},
            "aggregate": "AVG",
            "label": "Occupancy (%)",
        }],
        "markerEnabled": True,
        "show_legend": False,
        "color_scheme": "supersetColors",
    })

    k3 = ensure_chart(token, "Top 10 Khách sạn theo RevPAR (Triệu VNĐ)", ds_kpi, "echarts_timeseries_bar", {
        "viz_type": "echarts_timeseries_bar",
        "x_axis": "hotel_name",
        "metrics": [{
            "expressionType": "SIMPLE",
            "column": {"column_name": "revpar_million_vnd"},
            "aggregate": "AVG",
            "label": "RevPAR TB (triệu VNĐ)",
        }],
        "orderby": [[{
            "expressionType": "SIMPLE",
            "column": {"column_name": "revpar_million_vnd"},
            "aggregate": "AVG",
            "label": "RevPAR TB (triệu VNĐ)",
        }, False]],
        "row_limit": 10,
        "orientation": "horizontal",
        "show_legend": False,
        "color_scheme": "supersetColors",
    })

    k4 = ensure_chart(token, "Bảng tổng hợp KPI vận hành theo Thành phố", ds_kpi, "table", {
        "viz_type": "table",
        "query_mode": "aggregate",
        "groupby": ["city"],
        "metrics": [
            {"expressionType": "SIMPLE", "column": {"column_name": "occupancy_rate_pct"}, "aggregate": "AVG", "label": "Occupancy TB (%)"},
            {"expressionType": "SIMPLE", "column": {"column_name": "revpar_million_vnd"}, "aggregate": "AVG", "label": "RevPAR TB (tr VNĐ)"},
            {"expressionType": "SIMPLE", "column": {"column_name": "revenue_billion_vnd"}, "aggregate": "SUM", "label": "Tổng doanh thu (tỷ)"},
        ],
        "row_limit": 25,
        "order_desc": True,
        "include_search": True,
    })

    d2 = ensure_dashboard(token, "hotel-performance-kpi", "Hotel BI — Hiệu quả vận hành (Occupancy, ADR, RevPAR)", [
        (k1, "Tổng doanh thu phòng theo tháng (Tỷ VNĐ)"),
        (k2, "Công suất phòng trung bình theo tháng (%)"),
        (k3, "Top 10 Khách sạn theo RevPAR (Triệu VNĐ)"),
        (k4, "Bảng tổng hợp KPI vận hành theo Thành phố"),
    ])

    grant_public_access()
    print(f"[DONE] Dashboard 1 (id={d1}): {BASE}/superset/dashboard/hotel-market-overview/?standalone=2")
    print(f"[DONE] Dashboard 2 (id={d2}): {BASE}/superset/dashboard/hotel-performance-kpi/?standalone=2")


if __name__ == "__main__":
    main()
