"""Ung dung FastAPI chinh cung cap REST API ket noi CSDL (PostgreSQL / Kho du lieu tich hop) voi React Frontend."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from .config import BackendConfig
from .database import ALL_ALLOWED_TABLES, DatabaseManager
from .schemas import (
    DashboardBootstrapResponse,
    DatabaseSchemaStatus,
    DomesticSupplierSchema,
    LiveReviewAnalyzeRequest,
    LiveReviewAnalyzeResponse,
    OrderPlanSaveRequest,
    SavedOrderRecommendationSchema,
    SupplierProductCreateRequest,
    SupplierProductSchema,
)
from .services import BackendService
from .superset_client import SupersetClient


def create_app(service: BackendService | None = None) -> FastAPI:
    """Khoi tao FastAPI application cho he thong BI KilnScope (Nhom 06 - 65HTTT)."""
    cfg = BackendConfig.from_env()
    svc = service or BackendService(DatabaseManager(cfg))

    app = FastAPI(
        title="KilnScope BI & DSS Backend API",
        description=(
            "REST API kết nối Cơ sở dữ liệu PostgreSQL (ceramic_bi_db: 13 bảng OLTP ERD & 8 bảng OLAP Star Schema), "
            "Phân hệ AI/NLP và Giao diện Dashboard BI hỗ trợ quyết định đặt hàng xuất khẩu gốm sứ Việt Nam."
        ),
        version="1.0.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(cfg.cors_origins) + ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.state.backend_service = svc
    superset_client = SupersetClient(cfg)

    @app.get("/api/health", tags=["System & Database"])
    def health_check() -> dict[str, Any]:
        """Kiem tra trang thai hoat dong cua Backend API va ket noi CSDL."""
        schema = svc.db.get_schema_status()
        return {
            "status": "ok",
            "service": "kilnscope-backend-api",
            "version": "1.0.0",
            "connectedToPostgres": schema.connectedToPostgres,
            "activeSource": schema.activeSource,
            "dbHost": schema.dbHost,
            "dbPort": schema.dbPort,
            "dbName": schema.dbName,
            "oltpTableCount": schema.oltpTableCount,
            "olapTableCount": schema.olapTableCount,
            "totalOltpRows": schema.totalOltpRows,
            "totalOlapRows": schema.totalOlapRows,
        }

    @app.get("/api/database/schema", response_model=DatabaseSchemaStatus, tags=["System & Database"])
    def get_database_schema() -> DatabaseSchemaStatus:
        """Tra ve danh sach 21 bang CSDL (13 bang OLTP ERD + 8 bang OLAP Star Schema) kem so dong thuc te."""
        return svc.db.get_schema_status()

    @app.get("/api/database/tables/{table_name}", tags=["System & Database"])
    def preview_database_table(
        table_name: str,
        limit: int = Query(default=50, ge=1, le=500),
    ) -> dict[str, Any]:
        """Truy van truc tiep du lieu cua mot bang OLTP/OLAP tu PostgreSQL ceramic_bi_db."""
        if table_name not in ALL_ALLOWED_TABLES:
            raise HTTPException(
                status_code=404,
                detail=f"Bang '{table_name}' khong nam trong danh muc truy van. Chon: {sorted(ALL_ALLOWED_TABLES)}",
            )
        rows = svc.db.query_postgres_or_csv(table_name, limit=limit)
        return {
            "table": table_name,
            "limit": limit,
            "returnedRows": len(rows),
            "rows": rows,
        }

    @app.get(
        "/api/dashboard/bootstrap",
        response_model=DashboardBootstrapResponse,
        tags=["Dashboard BI"],
    )
    def get_dashboard_bootstrap() -> DashboardBootstrapResponse:
        """API tong hop toan bo du lieu khoi tao cho 4 Dashboard BI va Module De xuat dat hang (DSS)."""
        return svc.get_bootstrap_payload()

    @app.get("/api/market/overview", tags=["Dashboard 1: Market Overview"])
    def get_market_overview() -> dict[str, Any]:
        """Lay du lieu tong quan thi truong, 640 ban ghi Star Schema va thi phan doi thu."""
        payload = svc.get_bootstrap_payload()
        return {
            "availableYears": payload.availableYears,
            "categories": payload.categories,
            "countries": payload.countries,
            "tradeFacts": payload.tradeFacts,
            "competitorShares": payload.competitorShares,
            "top10GlobalMarkets": payload.warehouseSummary.get("top10GlobalMarkets", []),
        }

    @app.get("/api/market/ranking", tags=["Dashboard 1: Market Overview"])
    def get_global_market_ranking(
        limit: int = Query(default=30, ge=1, le=250),
    ) -> dict[str, Any]:
        """Lay bang xep hang tiem nang 224 quoc gia/vung lanh tho tu UN Comtrade & ITC Trade Map."""
        rows = svc.db.query_ai_output_csv("market_potential_ranking", limit=limit)
        return {
            "totalReturned": len(rows),
            "markets": rows,
        }

    @app.get("/api/taste/overview", tags=["Dashboard 2: Taste & Trends"])
    def get_taste_overview() -> dict[str, Any]:
        """Lay ho so thi hieu 8 quoc gia, to hop thuoc tinh tang truong va tu khoa but pha Google Trends."""
        payload = svc.get_bootstrap_payload()
        return {
            "tasteProfiles": payload.tasteProfiles,
            "trendingCombos": payload.trendingCombos,
            "breakoutKeywords": payload.warehouseSummary.get("breakoutKeywordsSample", []),
        }

    @app.get("/api/sentiment/overview", tags=["Dashboard 3: Customer Sentiment AI/NLP"])
    def get_sentiment_overview() -> dict[str, Any]:
        """Lay ket qua phan tich cam xuc khach hang, trich xuat khia canh ABSA va danh gia mo hinh AI/NLP."""
        payload = svc.get_bootstrap_payload()
        return {
            "countrySentiments": payload.countrySentiments,
            "aspectSentiments": payload.aspectSentiments,
            "reviewSamples": payload.reviewSamples,
            "nlpModelEvaluation": payload.nlpModelEvaluation,
        }

    @app.post(
        "/api/sentiment/analyze",
        response_model=LiveReviewAnalyzeResponse,
        tags=["Dashboard 3: Customer Sentiment AI/NLP"],
    )
    def analyze_review_live(req: LiveReviewAnalyzeRequest) -> LiveReviewAnalyzeResponse:
        """Chay mo hinh AI/NLP (CalibratedLinearSVC + ABSA) phan tich truc tiep noi dung danh gia moi."""
        return svc.analyze_live_review(req)

    @app.get(
        "/api/suppliers",
        response_model=list[DomesticSupplierSchema],
        tags=["Dashboard 4: Suppliers & Products"],
    )
    def list_suppliers() -> list[DomesticSupplierSchema]:
        """Lay danh sach nha cung cap gom su trong nuoc kem cong suat va do tin cay."""
        return svc.list_suppliers()

    @app.get(
        "/api/products",
        response_model=list[SupplierProductSchema],
        tags=["Dashboard 4: Suppliers & Products"],
    )
    def list_products() -> list[SupplierProductSchema]:
        """Lay danh sach san pham gom su noi dia va diem phu hop thi truong quoc te."""
        return svc.list_supplier_products()

    @app.post(
        "/api/products",
        response_model=SupplierProductSchema,
        status_code=201,
        tags=["Dashboard 4: Suppliers & Products"],
    )
    def create_product(req: SupplierProductCreateRequest) -> SupplierProductSchema:
        """Them san pham gom su noi dia moi va dong bo xuong CSDL."""
        return svc.create_supplier_product(req)

    @app.put(
        "/api/products/{product_id}",
        response_model=SupplierProductSchema,
        tags=["Dashboard 4: Suppliers & Products"],
    )
    def update_product(
        product_id: str, req: SupplierProductCreateRequest
    ) -> SupplierProductSchema:
        """Cap nhat thong so san pham gom su noi dia va dong bo xuong CSDL."""
        try:
            return svc.update_supplier_product(product_id, req)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.delete("/api/products/{product_id}", tags=["Dashboard 4: Suppliers & Products"])
    def delete_product(product_id: str) -> dict[str, Any]:
        """Xoa san pham gom su khoi danh muc quan ly."""
        deleted = svc.delete_supplier_product(product_id)
        if not deleted:
            raise HTTPException(
                status_code=404, detail=f"Khong tim thay san pham id={product_id}"
            )
        return {"deleted": True, "id": product_id}

    @app.get(
        "/api/recommendations",
        response_model=list[SavedOrderRecommendationSchema],
        tags=["Module 5: DSS Order Recommendations"],
    )
    def list_saved_recommendations() -> list[SavedOrderRecommendationSchema]:
        """Lay lich su cac ke hoach de xuat dat hang da luu trong bang order_recommendations."""
        return svc.list_saved_recommendations()

    @app.post(
        "/api/recommendations/save",
        response_model=list[SavedOrderRecommendationSchema],
        status_code=201,
        tags=["Module 5: DSS Order Recommendations"],
    )
    def save_order_recommendations(
        req: OrderPlanSaveRequest,
    ) -> list[SavedOrderRecommendationSchema]:
        """Luu ke hoach de xuat dat hang xuat khau vao bang order_recommendations (CSDL)."""
        if not req.items:
            raise HTTPException(
                status_code=400, detail="Ke hoach dat hang phai co it nhat 1 san pham."
            )
        return svc.save_order_recommendations(req)

    @app.get("/api/superset/dashboards", tags=["Apache Superset Embedded BI"])
    def get_superset_dashboards() -> dict[str, Any]:
        """Kiem tra trang thai Apache Superset va tra ve danh sach 4 Dashboard BI kem embeddedId."""
        return superset_client.get_dashboards_status()

    @app.post("/api/superset/provision", tags=["Apache Superset Embedded BI"])
    def provision_superset_dashboards() -> dict[str, Any]:
        """Tu dong import goi 4 Dashboard BI vao Apache Superset va bat che do nhung (Embedded)."""
        try:
            return superset_client.provision_dashboards()
        except Exception as exc:
            raise HTTPException(
                status_code=503,
                detail=f"Khong the nap Dashboard vao Apache Superset ({superset_client.base_url}): {exc}",
            ) from exc

    @app.post("/api/superset/guest-token", tags=["Apache Superset Embedded BI"])
    def create_superset_guest_token(payload: dict[str, Any]) -> dict[str, Any]:
        """Cap Guest Token (JWT) de nhung truc tiep Dashboard Apache Superset vao React Frontend."""
        embedded_id = str(payload.get("embeddedId") or "").strip()
        if not embedded_id:
            raise HTTPException(status_code=400, detail="Thieu embeddedId cua Dashboard Superset.")
        try:
            return superset_client.create_guest_token(embedded_id)
        except Exception as exc:
            raise HTTPException(
                status_code=503,
                detail=f"Khong the tao Guest Token tu Apache Superset: {exc}",
            ) from exc

    return app


app = create_app()
