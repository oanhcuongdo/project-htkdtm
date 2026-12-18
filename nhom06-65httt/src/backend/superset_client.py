"""Client giao tiep voi Apache Superset REST API de quan ly Dashboard BI va cap Guest Token nhung."""

from __future__ import annotations

import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .config import BackendConfig, SRC_DIR

SUPERSET_DIR = SRC_DIR / "superset"
DEFAULT_DASHBOARD_SPECS = [
    {
        "key": "d1",
        "slug": "d1_tong_quan_thi_truong",
        "shortTag": "Superset D1",
        "title": "KilnScope D1 - Tổng quan Thị trường Xuất khẩu",
        "description": "Kim ngạch xuất nhập khẩu 2019–2023, Top 12 thị trường và điểm Google Trends từ vw_superset_d1_market_overview.",
    },
    {
        "key": "d2",
        "slug": "d2_phan_tich_thi_hieu",
        "shortTag": "Superset D2",
        "title": "KilnScope D2 - Phân tích Thị hiếu & Thuộc tính",
        "description": "Cơ cấu màu sắc, chất liệu, phong cách và phân khúc giá từ 1.693 sản phẩm quốc tế (vw_superset_d2_taste_analysis).",
    },
    {
        "key": "d3",
        "slug": "d3_phan_tich_khach_hang",
        "shortTag": "Superset D3",
        "title": "KilnScope D3 - Phân tích Cảm xúc Khách hàng (AI/NLP)",
        "description": "Tỷ lệ cảm xúc AI/NLP và bảng khía cạnh khen/chê ABSA từ 1.186 đánh giá (vw_superset_d3_customer_sentiment).",
    },
    {
        "key": "d4",
        "slug": "d4_ncc_va_de_xuat_dat_hang",
        "shortTag": "Superset D4",
        "title": "KilnScope D4 - Sản phẩm Nội địa & Nhà cung cấp",
        "description": "Cơ cấu danh mục sản phẩm nội địa, mặt bằng giá nhập, thời gian giao hàng, biên lợi nhuận và điểm khớp thị trường (vw_superset_d4_supplier_recommendation).",
    },
]


class SupersetClient:
    """Quan ly xac thuc, danh sach dashboard va cap Guest Token cho Apache Superset Embedded SDK."""

    def __init__(self, cfg: BackendConfig) -> None:
        self.base_url = cfg.superset_url.rstrip("/")
        self.username = cfg.superset_username
        self.password = cfg.superset_password
        self.allowed_domains = list(cfg.cors_origins)

    def _json_request(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        token: str | None = None,
        timeout: int = 10,
    ) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = Request(url, data=data, headers=headers, method=method)
        with urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}

    def check_health(self) -> bool:
        try:
            with urlopen(f"{self.base_url}/health", timeout=3) as resp:
                return resp.status == 200
        except Exception:
            return False

    def login(self) -> str:
        res = self._json_request(
            "POST",
            "/api/v1/security/login",
            {
                "username": self.username,
                "password": self.password,
                "provider": "db",
                "refresh": True,
            },
        )
        token = res.get("access_token")
        if not token:
            raise RuntimeError("Apache Superset khong tra ve access_token.")
        return str(token)

    def _ensure_embedded_uuid(self, token: str, dashboard_id: int) -> str | None:
        try:
            res = self._json_request("GET", f"/api/v1/dashboard/{dashboard_id}/embedded", token=token)
            uuid_val = res.get("result", {}).get("uuid")
            if uuid_val:
                return str(uuid_val)
        except HTTPError:
            pass

        for method in ("POST", "PUT"):
            try:
                res = self._json_request(
                    method,
                    f"/api/v1/dashboard/{dashboard_id}/embedded",
                    {"allowed_domains": self.allowed_domains},
                    token=token,
                )
                uuid_val = res.get("result", {}).get("uuid")
                if uuid_val:
                    return str(uuid_val)
            except HTTPError:
                continue
        return None

    def get_dashboards_status(self) -> dict[str, Any]:
        if not self.check_health():
            return {
                "available": False,
                "provisioned": False,
                "supersetUrl": self.base_url,
                "message": (
                    f"Apache Superset chưa chạy tại {self.base_url}. "
                    "Hãy mở Docker Desktop và chạy docker compose -f docker-compose.superset.yml up -d."
                ),
                "dashboards": [
                    {
                        **spec,
                        "id": None,
                        "embeddedId": None,
                        "directUrl": f"{self.base_url}/superset/dashboard/{spec['slug']}/",
                        "ready": False,
                    }
                    for spec in DEFAULT_DASHBOARD_SPECS
                ],
            }

        try:
            token = self.login()
            res = self._json_request("GET", "/api/v1/dashboard/?q=(page_size:50)", token=token)
            remote_dashboards = res.get("result", [])
        except (HTTPError, URLError, RuntimeError, OSError) as exc:
            return {
                "available": True,
                "provisioned": False,
                "supersetUrl": self.base_url,
                "message": f"Kết nối được Superset nhưng chưa đọc được danh sách Dashboard: {exc}",
                "dashboards": [
                    {
                        **spec,
                        "id": None,
                        "embeddedId": None,
                        "directUrl": f"{self.base_url}/superset/dashboard/{spec['slug']}/",
                        "ready": False,
                    }
                    for spec in DEFAULT_DASHBOARD_SPECS
                ],
            }

        by_slug = {str(d.get("slug") or ""): d for d in remote_dashboards}
        items: list[dict[str, Any]] = []
        ready_count = 0

        for spec in DEFAULT_DASHBOARD_SPECS:
            matched = by_slug.get(spec["slug"])
            if not matched:
                # Fallback theo tieu de KilnScope D1..D4
                prefix = f"KilnScope {spec['key'].upper()}"
                matched = next(
                    (d for d in remote_dashboards if prefix in str(d.get("dashboard_title", ""))),
                    None,
                )

            if matched:
                dash_id = int(matched["id"])
                emb_uuid = self._ensure_embedded_uuid(token, dash_id)
                is_ready = bool(emb_uuid)
                if is_ready:
                    ready_count += 1
                items.append(
                    {
                        **spec,
                        "id": dash_id,
                        "title": matched.get("dashboard_title") or spec["title"],
                        "embeddedId": emb_uuid,
                        "directUrl": f"{self.base_url}/superset/dashboard/{matched.get('slug') or dash_id}/",
                        "ready": is_ready,
                    }
                )
            else:
                items.append(
                    {
                        **spec,
                        "id": None,
                        "embeddedId": None,
                        "directUrl": f"{self.base_url}/superset/dashboard/{spec['slug']}/",
                        "ready": False,
                    }
                )

        return {
            "available": True,
            "provisioned": ready_count > 0,
            "supersetUrl": self.base_url,
            "message": (
                f"Apache Superset sẵn sàng ({ready_count}/4 Dashboard BI đã bật chế độ nhúng)."
                if ready_count > 0
                else "Apache Superset đang chạy nhưng chưa nạp 4 Dashboard KilnScope. Nhấn 'Nạp 4 Dashboard vào Superset' để tự động cài đặt."
            ),
            "dashboards": items,
        }

    def create_guest_token(self, embedded_id: str) -> dict[str, Any]:
        token = self.login()
        res = self._json_request(
            "POST",
            "/api/v1/security/guest_token/",
            {
                "user": {
                    "username": "kilnscope_guest",
                    "first_name": "KilnScope",
                    "last_name": "Viewer",
                },
                "resources": [
                    {
                        "type": "dashboard",
                        "id": embedded_id,
                    }
                ],
                "rls": [],
            },
            token=token,
        )
        guest_token = res.get("token")
        if not guest_token:
            raise RuntimeError("Superset khong tra ve guest token.")
        return {
            "token": str(guest_token),
            "embeddedId": embedded_id,
            "supersetUrl": self.base_url,
        }

    def provision_dashboards(self) -> dict[str, Any]:
        from ..superset import provision_superset

        token = self.login()
        provision_superset.SUPERSET_URL = self.base_url
        provision_superset.provision_all(token)
        return self.get_dashboards_status()
