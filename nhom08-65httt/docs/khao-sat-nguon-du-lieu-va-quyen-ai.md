# Khảo sát nguồn dữ liệu thật và quyền xử lý AI (`Phase E1`)

**Ngày kiểm tra:** `2026-12-16` · **Phạm vi:** Tỷ giá (FX), giá cà phê bổ sung, tin tức mở phục vụ AI (`20 dev + 40 holdout`) và ma trận `CF-010E`.

> [!IMPORTANT]
> Không coi việc endpoint trả `HTTP 200` là bằng chứng được phép sử dụng. Không nạp dữ liệu chưa đủ quyền vào `cafeflow_unified` và chưa gửi nội dung sang Gemini thật.

---

## 1. Khảo sát nguồn tỷ giá (FX)

| Nguồn | URL chính thức | Quyền thu thập / lưu / hiển thị / AI | Quyết định |
| --- | --- | --- | --- |
| **Vietcombank (VCB XML)** | `https://portal.vietcombank.com.vn/Usercontrols/TVPortal.TyGia/pXML.aspx?b=10` | Trang công bố ghi *"chỉ mang tính chất tham khảo"*, chưa có điều khoản cho phép crawl tự động, lưu lịch sử dài hạn, phát lại trên BI công khai hay gửi sang AI. | **BLOCKED (chưa nạp vào `cafeflow_unified`)** — giữ nguyên `0` FX thật cho tới khi chốt quyền; không tự tạo tỷ giá giả. |
| **European Central Bank (ECB)** | `https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml` | Cho phép tái sử dụng miễn phí kèm ghi nguồn `European Central Bank`; miễn trừ trách nhiệm tài chính. Tuy nhiên đây là tỷ giá tham chiếu gốc **EUR** (không phải tỷ giá bán **USD/VND** của Vietcombank). | **Không thay thế VCB** trong công thức Thu mua và không gắn nhãn Vietcombank. |

## 2. Khảo sát nguồn giá cà phê bổ sung

| Nguồn | Loại giá & Đơn vị | Trạng thái quyền | Quyết định |
| --- | --- | --- | --- |
| **ICO (I-CIP tháng 11/2026)** | Giá chỉ báo ngày (`usd_cent_per_lb`, 5 chuỗi) | Đã lưu hợp lệ `105` quan sát (`02/11–30/11/2026`) phục vụ nghiên cứu nội bộ; không đưa PDF/raw lên GitHub hay gửi AI ngoài. | **Giữ nguyên 105 quan sát** trong `cafeflow_unified`. |
| **World Bank Pink Sheet (`PR-WB-PINK-01`)** | Giá **trung bình tháng** (`CC BY 4.0 IGO`) | Cho phép sao chép, lưu trữ, hiển thị và xử lý kèm ghi công World Bank (và chú thích nguồn ICO). | **Đủ quyền tham chiếu** làm đối chứng tháng (không biến thành giá giao ngay ngày). |
| **Giacaphe (`giacaphe.com`)** | Giá nội địa & kỳ hạn công bố lại | Trang Điều khoản tại thời điểm rà soát vẫn ghi *"Nội dung đang cập nhật…"*. | **LOẠI / BLOCKED** — chưa đủ căn cứ crawl hoặc tái công bố. |

## 3. Khảo sát nguồn tin đủ quyền cho AI (`20 dev + 40 holdout`)

| Mã ứng viên | `source_name` / `publisher` | `source_url` & `license_or_terms_url` | Thu thập | Lưu trữ | Hiển thị nội bộ | Gửi LLM ngoài | `permission_ref` & Hạn chế |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **USDA FAS** | USDA Foreign Agricultural Service | `https://www.fas.usda.gov/commodities/coffee` (`17 U.S.C. § 105` Public Domain) | Có | Có | Có | **Có** (nội dung do nhân viên liên bang Mỹ tạo) | `USDA-FAS-17USC105`: Loại trừ ảnh/tài liệu bên thứ ba nếu có. |
| **NOAA Climate.gov** | NOAA (ENSO / Agriculture) | `https://www.climate.gov` (`17 U.S.C. § 105` Public Domain) | Có | Có | Có | **Có** | `NOAA-CLIMATE-17USC105`: Ghi nguồn NOAA; loại trừ ảnh/tài liệu bên thứ ba. |
| **World Bank Commodity Markets** | World Bank Group | `https://www.worldbank.org/en/research/commodity-markets` (`CC BY 4.0 IGO`) | Có | Có | Có | **Có** (theo CC BY 4.0 IGO) | `PR-WB-PINK-01`: Ghi công World Bank, điều khoản trọng tài UNCITRAL; không dùng nội dung third-party. |
| **FAO Newsroom** | Food and Agriculture Organization | `https://www.fao.org/newsroom/` (`PR-FAO-NR-01`) | Có điều kiện | Có điều kiện | Có | **Chờ chốt provider retention** | `PR-FAO-NR-01`: Chỉ news release do FAO phát hành. |
| **Giacaphe / VietnamBiz** | Giacaphe / VietnamBiz | `https://giacaphe.com/gioi-thieu/dieu-khoan-su-dung/` | Không | Không | Không | **Không** | **Loại:** Thiếu điều khoản cho phép crawl/AI. |

**Trạng thái corpus 60 tin (`danh-muc-60-tin-template.xlsx`):** File template hiện có `9` dòng cấu trúc trống, **`0/60` bài thật đã điền `permission_ref`** -> giữ trạng thái thực tế `0/60` và không bịa bài báo để lấp chỗ trống.

## 4. Ma trận `CF-010E` (20 kịch bản độc lập ngoại tuyến)

Triển khai tại [test_cf010e_brief_matrix.py](file:///d:/Các%20môn%20học/Năm%204%20kỳ%201/Hệ%20thống%20kinh%20doanh%20thông%20minh/TH4_cuoi_ky/project-htkdtm/nhom08-65httt/src/backend/cafeflow/test_cf010e_brief_matrix.py) gồm đủ 20 ca: bản tin ngày/tuần đủ dữ liệu, thiếu giá, thiếu FX, thiếu tin, ICO quá hạn `>7` ngày, FX quá hạn `>24` giờ, chặn gọi AI ngoài khi chưa duyệt quyền, bỏ qua attempt ID không hợp lệ, ranh giới kỳ ngày/tuần, fallback khi timeout / rate limit 429 / JSON lỗi / bịa evidence, tách metric đa chuỗi, khóa ngân sách `BudgetTracker`, khóa unknown cost, chế độ backend-only và RBAC `/briefs/` (guest `302`, outsider `403`, Analyst `200`). *(Toàn bộ 20 ca dùng fixture & mock transport, không tính là kết quả đánh giá Gemini thật.)*


## 5. Kết quả thực thi thu thập dữ liệu thật (Phase E2)

- **World Bank Pink Sheet (`CMO-Historical-Data-Monthly.xlsx`, `PR-WB-PINK-01`, `CC BY 4.0 IGO`):**
  - Tải từ `https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/related/CMO-Historical-Data-Monthly.xlsx` (`588.632` bytes, SHA-256 `d7a0549513bec7dc4e3d86973f9ff723082cfd045b2c4a3283b6a4088ecc4e14`, cập nhật `2026-12-02`).
  - Parser `market.open_data_import.parse_worldbank_pink_sheet()` trích xuất `1.606` quan sát bình quân tháng danh nghĩa (`$/kg`): `803` `wb_coffee_arabica_monthly` (`1960M01` -> `2026M11`: `7.05 $/kg`) và `803` `wb_coffee_robusta_monthly` (`1960M01` -> `2026M11`: `3.32 $/kg`).
  - **Ranh giới schema:** Vì `dw_price_series` / `dw_price_observation` và `reporting.v_current_prices` phục vụ chuỗi giá ngày (`105` ICO thật), **không** trộn dữ liệu bình quân tháng vào bảng ngày hiện có. Đề xuất bổ sung hợp đồng `monthly_benchmark` (`PriceSeries.PriceType.MONTHLY_BENCHMARK` hoặc bảng `dw_monthly_benchmark_observation` có `effective_month`, `attribution`) ở phase sau nếu cần hiển thị đối chứng tháng.
- **Tỷ giá USD/VND thật:**
  - `Vietcombank XML`: giữ **BLOCKED** (thiếu điều khoản crawl/lưu raw dài hạn/BI/AI).
  - `open.er-api.com` (`ExchangeRate-API` Open Access): điều khoản cấm tái phân phối (`not allowed to re-distribute`) và là tỷ giá thị trường tham khảo, không thay thế tỷ giá bán VCB.
  - `World Bank WDI (PA.NUS.FCRF)`: chỉ có bình quân năm lịch sử (`CC BY 4.0`), không có dữ liệu ngày hiện hành 2025–2026.
  - Kết luận: **`0` quan sát FX ngày thật** được nạp thêm; giữ nguyên công thức Thu mua yêu cầu tỷ giá bán VCB.
- **Corpus 60 tài liệu tin mở (`20 dev + 40 holdout`, `0` trùng lặp `event_group_id`):**
  - `30` bài viết **NOAA Climate.gov ENSO Blog** (`PR-NOAA-ENSO-01`, `17 U.S.C. § 105` Public Domain, chỉ lưu text, loại ảnh bên thứ ba).
  - `30` ấn phẩm/bản ghi **World Bank Open Knowledge Repository** (`PR-WB-OKR-01`, `CC BY 3.0 IGO`, loại bỏ mọi mục `CC BY-NC`).
  - `USDA FAS` và `FAO Newsroom`: trả `HTTP 403 Forbidden` với truy vấn tự động nên bỏ qua theo quy tắc không vượt rào cản truy cập.
  - Đã nạp idempotent `60` bản ghi thật (không trộn fixture) vào `cafeflow_unified` qua `manage.py import_open_news` (`pass 1: created=30+30`, `pass 2: unchanged=30+30`); giữ nguyên `105` ICO thật. Nhãn vàng `gold_label` để trống, chờ chấm đôi độc lập.
