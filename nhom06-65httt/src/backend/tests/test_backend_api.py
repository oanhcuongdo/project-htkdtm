"""Kiem thu tu dong toan bo REST API endpoints cua FastAPI Backend ket noi truc tiep PostgreSQL (ceramic_bi_db)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from src.backend.app import create_app
from src.backend.database import DatabaseManager
from src.backend.services import BackendService


def _build_test_client() -> tuple[TestClient, BackendService]:
    svc = BackendService(DatabaseManager())
    app = create_app(service=svc)
    return TestClient(app), svc


def test_health_and_database_schema(tmp_path: Path) -> None:
    client, _ = _build_test_client()

    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["oltpTableCount"] == 13
    assert body["olapTableCount"] == 8
    assert body["totalOltpRows"] > 30000

    schema_res = client.get("/api/database/schema")
    assert schema_res.status_code == 200
    schema_data = schema_res.json()
    assert len(schema_data["tables"]) == 21


def test_dashboard_bootstrap_and_module_endpoints(tmp_path: Path) -> None:
    client, _ = _build_test_client()

    res = client.get("/api/dashboard/bootstrap")
    assert res.status_code == 200
    data = res.json()
    assert data["availableYears"] == [2019, 2020, 2021, 2022, 2023]
    assert len(data["countries"]) == 8
    assert len(data["categories"]) == 4
    assert len(data["tradeFacts"]) == 640
    assert len(data["competitorShares"]) == 8
    assert len(data["tasteProfiles"]) == 8
    assert len(data["countrySentiments"]) == 8
    assert len(data["aspectSentiments"]) == 5
    assert len(data["suppliers"]) == 3
    assert len(data["supplierProducts"]) >= 12
    assert data["nlpModelEvaluation"]["accuracyPct"] > 90.0

    rank_res = client.get("/api/market/ranking?limit=10")
    assert rank_res.status_code == 200
    assert rank_res.json()["totalReturned"] == 10

    tbl_res = client.get("/api/database/tables/product_categories?limit=10")
    assert tbl_res.status_code == 200
    assert tbl_res.json()["returnedRows"] == 4


def test_products_crud_and_order_recommendations_save(tmp_path: Path) -> None:
    client, svc = _build_test_client()

    # 1. Create product in PostgreSQL supplier_products
    create_payload = {
        "sku": "KS-TEST-99",
        "name": "Bình gốm Bát Tràng men ngọc thử nghiệm",
        "categoryId": "decor",
        "supplierId": "2",
        "color": "Celadon Green",
        "shape": "Organic Artistic",
        "material": "Gốm sứ",
        "style": "Traditional",
        "importCostUsd": 9.5,
        "exportRefPriceUsd": 22.0,
        "moqUnits": 300,
        "leadTimeDays": 15,
        "maxOrderUnitsMonth": 6000,
        "marketFitByCountry": {"US": 93, "JP": 91},
        "notes": "Mẫu thử nghiệm API CRUD",
    }
    post_res = client.post("/api/products", json=create_payload)
    assert post_res.status_code == 201
    created = post_res.json()
    prod_id = created["id"]
    assert created["sku"] == "KS-TEST-99"

    # 2. Update product in PostgreSQL supplier_products
    update_payload = {**create_payload, "importCostUsd": 10.2, "name": "Bình gốm Bát Tràng cập nhật"}
    put_res = client.put(f"/api/products/{prod_id}", json=update_payload)
    assert put_res.status_code == 200
    assert put_res.json()["importCostUsd"] == 10.2

    # 3. Save order recommendation plan in PostgreSQL order_recommendations
    order_payload = {
        "targetCountry": "US",
        "quarter": "Q4",
        "budgetUsd": 60000,
        "strategy": "balanced",
        "qualityPackagingNotes": "Gia cố hộp carton 2 lớp chống sốc.",
        "items": [
            {
                "productId": prod_id,
                "sku": "KS-TEST-99",
                "productName": "Bình gốm Bát Tràng cập nhật",
                "supplierId": "2",
                "supplierName": "Gốm Bát Tràng",
                "quantity": 1200,
                "unitCostUsd": 10.2,
                "exportRefPriceUsd": 22.0,
                "dssScore": 92,
                "marketFitPct": 93,
                "marginPct": 53.6,
                "leadTimeDays": 15,
            }
        ],
    }
    save_res = client.post("/api/recommendations/save", json=order_payload)
    assert save_res.status_code == 201
    saved_list = save_res.json()
    assert len(saved_list) == 1
    assert saved_list[0]["targetCountryCode"] == "US"
    assert saved_list[0]["recommendedOrderQty"] == 1200
    rec_id = saved_list[0]["recommendationId"]

    # 4. Delete test recommendation and product so PostgreSQL remains clean
    svc.db.execute_write(
        "DELETE FROM order_recommendations WHERE recommendation_id = %s",
        (rec_id,),
    )
    svc.db.execute_write(
        "DELETE FROM fact_supplier_recommendation WHERE recommended_order_qty = 1200 AND overall_matching_score = 92"
    )
    del_res = client.delete(f"/api/products/{prod_id}")
    assert del_res.status_code == 200
    assert del_res.json()["deleted"] is True


def test_live_sentiment_analyze(tmp_path: Path) -> None:
    client, _ = _build_test_client()
    res = client.post(
        "/api/sentiment/analyze",
        json={
            "reviewTitle": "Beautiful glaze and safe packaging",
            "reviewText": "The ceramic mug glaze is durable and dishwasher safe, double foam box kept it intact.",
            "ratingStars": 5,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["sentimentKey"] in ("positive", "neutral", "negative")
    assert body["confidencePct"] > 0
