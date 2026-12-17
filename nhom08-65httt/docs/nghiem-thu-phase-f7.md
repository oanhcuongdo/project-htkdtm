# Hồ sơ Nghiệm thu & Diễn tập Bảo vệ — Phase F7 (17/12/2026)

## 1. Rà soát độc lập Phase F6.3 (`live_gemini_eval.py`)

- **Inference configuration hash (bỏ `split` và `manifest_sha256`):**
  - `Development` & `Holdout` dùng chung cấu hình suy luận khóa: `9af3b228c50d7b2770dcc64f5bec64a471283309518d7222e99d13ea374c1061` (`provider=gemini`, `model=gemini-3.5-flash-lite`, `temperature=0.0`, `schema_version=1.0.0`, `prompt_version=news-event-v1`, `prompt_hash=b397570ce7e69884bdb7fe4a039b11c805465cf79624278a9b4799c41710cdc6`).
  - `settings_hash` ở `dev_results.json` (`f6b93c43...`) và `holdout_results.json` (`c03674c7...`) khác nhau chỉ vì đối tượng đầu vào `compute_settings_hash()` bao gồm trường `split` và `manifest_sha256`.
- **Phạm vi metric Holdout:** Chỉ số thô `11/11` (`Accuracy=1.0`, `F1=1.0`) chỉ tính trên `11` mẫu có nhãn xác định (`8 TRUE`, `3 FALSE`) chưa lọc lỗi validation; khi tính **sau gate `validation_ok=True`**, Holdout đạt `8/11` (`Accuracy=72.73%`, `F1=0.7692`) và Dev đạt `6/11` (`Accuracy=54.55%`, `F1=0.6667`) do `3` ca lỗi validation mỗi tập (`DEV-009/013/016`, `HO-024/026/028`). Không tuyên bố `100%` trên toàn bộ `40` mẫu Holdout (`28 UNCERTAIN`, `HO-017` `BLOCKED_RIGHTS`). `Evidence 6/6` chỉ tính trên `6` ca `relevant=True` hợp lệ schema.
- **Nguyên nhân `Topics` (`1/8` thô, `0/8` sau gate) & `Event date` (`N/A`):** Model gán dư nhãn topic phụ (`weather_crop`, `other`, `exports`) so với nhãn tham chiếu gọn, và `Event date` trên Holdout là `N/A (0 eligible)` do cả `8/8` ca tham chiếu lẫn dự đoán đều `None`.
- **Đối chiếu phiếu Minh (`20` mẫu ENSO):** Minh chấm `20 FALSE` so với Huy `4 FALSE / 16 UNCERTAIN` (trùng `4/20 = 20%`, `κ = 0`, `16` ca chờ phân xử, giữ `CF-009G` mở).

## 2. Hướng dẫn chụp ảnh minh chứng (`Bao_cao_cuoi_ky\Anh_minh_chung\`)

| Thư mục | URL / Công cụ | Vai trò & Thao tác |
| --- | --- | --- |
| `01_Tong_quan` | `http://127.0.0.1:18100/` | Chụp trang Tổng quan (`131.41`, badge tính năng tĩnh) |
| `02_Du_lieu_ICO_ETL` | `http://127.0.0.1:18100/sources/` | Chụp trạng thái nguồn (`380` ICO, `60` tin, thiếu FX) |
| `03_Dashboard_BI` | `https://hury.taild322d6.ts.net/` | Đăng nhập `cafeflow_analyst` chụp 2 dashboard Thị trường & Chất lượng |
| `04_Analytics_Lab` | Terminal `analytics.run_from_postgres` | Chụp bảng JSON 5 chuỗi (`76` điểm/chuỗi) & `9/9 PASS` |
| `05_AI_News_Evidence` | `http://127.0.0.1:18100/news/35/` | Đăng nhập `review-analyst` chụp trích đoạn + `NewsAnalysis` + `Evidence` |
| `06_MarketBrief` | `http://127.0.0.1:18100/briefs/` | Chụp danh sách bản tin (gồm `id=9` ngày `2026-12-17`, chế độ lịch sử AI OFF) |
| `07_Procurement_DEMO` | `http://127.0.0.1:18101/procurement/` | Chụp kế hoạch thu mua & kịch bản giá trên DEMO |
| `08_Alerts` | `http://127.0.0.1:18101/alerts/` | Chụp danh sách cảnh báo, dedup & lịch sử xử lý trên DEMO |
| `09_Assistant` | `http://127.0.0.1:18100/assistant/` | Hỏi giá Robustas (`131.41`) và độ mới dữ liệu |
| `10_RBAC_RLS` | Superset (`18088`) | Chụp `rls_analyst_a` (`2` kế hoạch) vs `rls_analyst_b` (`1` kế hoạch) & `cafeflow_analyst` không thấy Thu mua |
| `11_n8n` | `http://127.0.0.1:15680/` | Chụp 5 workflow (`ICO Daily Collection` active `14:30 ICT`, 4 workflow nguồn chặn `inactive`) |
| `12_Test_GitHub` | Terminal & GitHub `nhom08-65httt` | Chụp kết quả full regression PASS và `HEAD` trên GitHub |

## 3. Checklist vận hành khi bảo vệ ngày 18/12/2026

1. Kiểm tra Docker Desktop (`cafeflow-bi-upgrade-test-db-1`, `superset-1`, `cafeflow-n8n-patched-web-1`, `n8n-1` đều `Up/healthy`) và Tailscale Serve (`https://hury.taild322d6.ts.net/health` `200`).
2. Kiểm tra Django REAL (`18100` → `cafeflow_unified`) và Django DEMO (`18101` → `cafeflow_procurement_demo`) đều `200`, giữ `DJANGO_SECRET_KEY` ổn định.
3. Trình diễn **Luồng 1 (Data/BI):** `n8n 1.123.110` (`15680`) → `18100` → `380` ICO → Superset `24/24` chart → Analytics Lab (`9/9`).
4. Trình diễn **Luồng 2 (AI News):** `18100/news/35/` (`NewsAnalysis` + `Evidence` thật từ `gemini-3.5-flash-lite`) → `18100/briefs/` → `18100/assistant/` (nêu rõ `market_news` trong Assistant dùng fixture).
5. Trình diễn **Luồng 3 (Procurement & RLS DEMO):** `18101/procurement/` + `18101/alerts/` + Superset RLS sandbox (`rls_analyst_a` vs `rls_analyst_b`, giữ `CafeFlow BI Analyst` chính thức OFF cho Thu mua).
