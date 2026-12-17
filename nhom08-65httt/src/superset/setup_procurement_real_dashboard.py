"""Idempotent Superset setup for cafeflow-thu-mua-real on unified DB (db_id=1) with RLS.

Run inside the Superset container:
    docker exec -i <superset-container> python - < src/superset/setup_procurement_real_dashboard.py
"""

import json
import uuid

from superset.app import create_app


def _require_procurement_filters(session, filter_model):
    filters = []
    for name in ("rls_dynamic_plan_summary", "rls_dynamic_alerts"):
        rule = session.query(filter_model).filter_by(name=name).one_or_none()
        if (
            rule is None
            or getattr(rule.filter_type, "value", rule.filter_type) != "Base"
            or rule.roles
            or "reporting.v_rls_identity" not in (rule.clause or "")
        ):
            raise RuntimeError(f"Required fail-closed RLS filter is missing or invalid: {name}")
        filters.append(rule)
    return filters


def main():
    app = create_app()
    with app.app_context():
        from flask_appbuilder.security.sqla.models import Role
        from superset.connectors.sqla.models import RowLevelSecurityFilter, SqlaTable, SqlMetric
        from superset.extensions import db, security_manager
        from superset.models.core import Database
        from superset.models.dashboard import Dashboard
        from superset.models.slice import Slice

        db1 = db.session.query(Database).filter_by(database_name="CafeFlow PostgreSQL (BI Read-Only)").one_or_none()
        if db1 is None:
            raise RuntimeError("Unified read-only database not found")

        # Check the policy before creating datasets or granting access to them.
        rls1, rls2 = _require_procurement_filters(db.session, RowLevelSecurityFilter)

        demo_plan = db.session.query(SqlaTable).filter_by(schema="reporting", table_name="v_procurement_plan_summary").order_by(SqlaTable.id).first()
        demo_alert = db.session.query(SqlaTable).filter_by(schema="reporting", table_name="v_procurement_alerts").order_by(SqlaTable.id).first()

        def ensure_table(table_name, ref_table):
            tbl = db.session.query(SqlaTable).filter_by(
                database_id=db1.id, schema="reporting", table_name=table_name
            ).first()
            if not tbl:
                tbl = SqlaTable(database_id=db1.id, schema="reporting", table_name=table_name)
                db.session.add(tbl)
                db.session.flush()
            tbl.fetch_metadata()
            if ref_table:
                existing = {m.metric_name for m in tbl.metrics}
                for dm in ref_table.metrics:
                    if dm.metric_name not in existing:
                        tbl.metrics.append(SqlMetric(
                            metric_name=dm.metric_name,
                            verbose_name=dm.verbose_name,
                            metric_type=dm.metric_type,
                            expression=dm.expression,
                            description=dm.description,
                        ))
            db.session.flush()
            return tbl

        t_plan = ensure_table("v_procurement_plan_summary", demo_plan)
        t_alert = ensure_table("v_procurement_alerts", demo_alert)

        if t_plan not in rls1.tables:
            rls1.tables.append(t_plan)
        if t_alert not in rls2.tables:
            rls2.tables.append(t_alert)

        for tbl in (t_plan, t_alert):
            security_manager.add_permission_view_menu("datasource_access", tbl.perm)
        db.session.flush()

        for role_name in ("CafeFlow BI Analyst", "CafeFlow BI Builder"):
            role = db.session.query(Role).filter_by(name=role_name).first()
            if role:
                for tbl in (t_plan, t_alert):
                    pv = security_manager.find_permission_view_menu("datasource_access", tbl.perm)
                    if pv and pv not in role.permissions:
                        role.permissions.append(pv)

        demo_dash = db.session.query(Dashboard).filter_by(slug="cafeflow-thu-mua").first()
        real_dash = db.session.query(Dashboard).filter_by(slug="cafeflow-thu-mua-real").first()
        if demo_dash and not real_dash:
            ds_map = {}
            if demo_plan:
                ds_map[demo_plan.id] = t_plan.id
            if demo_alert:
                ds_map[demo_alert.id] = t_alert.id
            slice_id_map = {}
            new_slices = []
            for s in sorted(demo_dash.slices, key=lambda x: x.id):
                new_ds_id = ds_map.get(s.datasource_id, t_plan.id)
                new_name = s.slice_name.replace("(DEMO)", "(Mô phỏng)").strip()
                params = json.loads(s.params or "{}")
                params["datasource"] = f"{new_ds_id}__table"
                qc = s.query_context
                if qc:
                    qc_obj = json.loads(qc)
                    if isinstance(qc_obj.get("datasource"), dict):
                        qc_obj["datasource"]["id"] = new_ds_id
                    qc = json.dumps(qc_obj)
                ns = Slice(
                    slice_name=new_name,
                    datasource_id=new_ds_id,
                    datasource_type="table",
                    viz_type=s.viz_type,
                    params=json.dumps(params),
                    query_context=qc,
                    description=s.description,
                    uuid=uuid.uuid4(),
                )
                db.session.add(ns)
                db.session.flush()
                slice_id_map[s.id] = ns.id
                new_slices.append(ns)

            pos = json.loads(demo_dash.position_json or "{}")
            if "HEADER_ID" in pos and "meta" in pos["HEADER_ID"]:
                pos["HEADER_ID"]["meta"]["text"] = "CafeFlow — Kế hoạch thu mua & Cảnh báo (Dữ liệu nghiệp vụ mô phỏng)"
            if "MD-BANNER" in pos and "meta" in pos["MD-BANNER"]:
                pos["MD-BANNER"]["meta"]["code"] = (
                    "## CafeFlow Market BI — Kế hoạch thu mua & Cảnh báo (Dữ liệu nghiệp vụ mô phỏng)\n"
                    "Dữ liệu nghiệp vụ mô phỏng trên hệ thống tích hợp • Nguồn giá ICO thật, tỷ giá FX giả định có nhãn • Áp dụng RLS theo vai trò."
                )
            for node in pos.values():
                if isinstance(node, dict) and node.get("type") == "CHART":
                    meta = node.get("meta", {})
                    old_cid = meta.get("chartId")
                    if old_cid in slice_id_map:
                        ns = next(x for x in new_slices if x.id == slice_id_map[old_cid])
                        meta["chartId"] = ns.id
                        meta["sliceName"] = ns.slice_name
                        meta["uuid"] = str(ns.uuid)

            jmeta = json.loads(demo_dash.json_metadata or "{}")
            for nf in jmeta.get("native_filter_configuration", []):
                for t in nf.get("targets", []):
                    if t.get("datasetId") in ds_map:
                        t["datasetId"] = ds_map[t["datasetId"]]
                scope = nf.get("scope", {})
                if "excluded" in scope:
                    scope["excluded"] = [slice_id_map.get(x, x) for x in scope["excluded"]]
                if "chartsInScope" in nf:
                    nf["chartsInScope"] = [slice_id_map.get(x, x) for x in nf["chartsInScope"]]

            real_dash = Dashboard(
                dashboard_title="CafeFlow — Kế hoạch thu mua & Cảnh báo (Mô phỏng)",
                slug="cafeflow-thu-mua-real",
                position_json=json.dumps(pos, ensure_ascii=False),
                json_metadata=json.dumps(jmeta, ensure_ascii=False),
                css=demo_dash.css,
                published=True,
                slices=new_slices,
                uuid=uuid.uuid4(),
            )
            db.session.add(real_dash)

        db.session.commit()
        print("SUPERSET_PROCUREMENT_REAL_READY")


if __name__ == "__main__":
    main()
