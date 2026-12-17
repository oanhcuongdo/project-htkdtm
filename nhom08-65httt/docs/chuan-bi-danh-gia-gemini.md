# Chuẩn bị Đánh giá Gemini & Quy trình Development / Holdout (Phase F6.2)

## 1. Kiến trúc Gemini hiện có trong Repository

- **Transport & Config:** `cafeflow/llm_service.py` (`LLMConfig.from_env()`, `GeminiTransport`, `create_llm_transport()`).
  - Đọc `CAFEFLOW_LLM_PROVIDER=gemini`, `CAFEFLOW_LLM_MODEL`, `CAFEFLOW_LLM_API_KEY` (timeout `1..30s`, mặc định `10s`; `max_retries` `0..2`, mặc định `1`).
  - Lưu ý môi trường: biến `GEMINI_API_KEY` đã tồn tại trên Windows, cần ánh xạ sang `CAFEFLOW_LLM_API_KEY` khi chạy Phase F6.3 (không bật mặc định, không in giá trị).
- **Runner, Budget & Bảo mật:** `cafeflow/ai_eval_runner.py` (`EvalBudgetPolicy`, `BudgetTracker`, `compute_settings_hash()`, `_strip_secrets()`), `cafeflow/ai_evaluation.py` (`cafeflow-eval-v1`).
- **Schema đầu ra:** `cafeflow/news_analysis_schema.py` (`1.0.0`, 5 nhóm `NEWS_TOPIC_LABELS`: `supply_demand`, `weather_crop`, `exports`, `policy`, `other`).

## 2. Model đề xuất, Free Tier & Quyền gửi AI ngoài

- **Model đề xuất:** **`gemini-3.5-flash-lite`** (hoặc `gemini-3.6-flash` cho độ chính xác suy luận cao hơn). Không dùng `gemini-2.5-flash` (đã deprecated) hoặc `gemini-2.5-flash-lite` (bị giới hạn tài khoản).
- **Chi phí & Free Tier:** Theo tài liệu Gemini Developer API, `gemini-3.5-flash-lite` có Free Tier miễn phí cả input/output (Paid Tier: `$0.30 / 1M` input, `$2.50 / 1M` output). Vì Free Tier có thể được Google dùng để cải thiện sản phẩm, **chỉ gửi 59 tài liệu mở đủ quyền (`NOAA 17 U.S.C. § 105` và `World Bank CC BY 3.0 IGO`)**; **tuyệt đối loại trừ `HO-017` (`BLOCKED_RIGHTS`)**, và **không gửi raw ICO, VCB, Giacaphe**.

## 3. Quy trình tái lập Development (20) & Holdout (40)

1. **Xuất JSON từ Excel đã duyệt (`ai_labeling_bridge.py`):** Đọc `CafeFlow_AI_Nhan_tham_chieu_da_chap_thuan.xlsx` (giữ nguyên file gốc), đối chiếu `corpus_60_v2_verified.json` (SHA-256 `0afe52ef...`), giữ `label_provenance = "AI_ASSISTED_PROVISIONAL"`, giữ `37 UNCERTAIN` là `relevant=None` (không xóa, không ép thành `FALSE`) và đánh dấu `HO-017` `eligible_for_gemini=False`.
2. **Giai đoạn Development (`20` mẫu):** Chạy `development_ai_provisional.json` trước để kiểm tra JSON schema, trích dẫn evidence và tinh chỉnh prompt/tham số; khóa `(prompt_version, model, schema, temperature)` thành `settings_hash`.
3. **Giai đoạn Holdout (`39/40` mẫu hợp lệ):** Chỉ chạy 1 lần trên cấu hình đã khóa (`mode="real"`), **không** xem kết quả holdout để quay lại sửa prompt.
4. **Tính metric & Ghi nhận giới hạn:** Báo cáo đủ `relevant` trên `22` ca xác định (`18 TRUE`, `4 FALSE`), tách riêng tỷ lệ trên `37 UNCERTAIN` (kiểm tra abstention/schema/evidence), ghi rõ `1 BLOCKED` (`HO-017`), ghi nhận phương pháp `AI_ASSISTED_PROVISIONAL` (chưa có phiếu Minh độc lập để tính agreement) và rủi ro tương quan nội dung giữa các kỳ ENSO (`2023–24 El Niño`, `2024–25 La Niña`).

## 4. Phương án Corpus v1 vs v2 & Khoảng trống nghiệm thu (`R10`, `R12`)

- **Corpus v1 (`cafeflow_unified`, `60` tin) vs v2 (`60` tin):** Khác đúng `6` mẫu Holdout (`HO-008`, `HO-013`, `HO-018`, `HO-020`, `HO-027`, `HO-029`). Giữ nguyên `60` tin v1 trong `cafeflow_unified` (không xóa provenance); chạy đánh giá Gemini trên bộ v2 tách riêng tại `CafeFlow_Data/Verified_Data/ai_eval_v2/`.
- **Kiểm tra thực tế ngày 16/12/2026 (`ListModels`):** Biến `GEMINI_API_KEY` trong môi trường User có độ dài 53 ký tự (không bắt đầu bằng `AIza`) và gọi `GET https://generativelanguage.googleapis.com/v1beta/models` trả về **`HTTP 401 Unauthorized`**, nên Phase F6.3 tạm **BLOCKED** ở bước gọi API thật. Cần tạo khóa Google AI Studio (`AIza...`) hợp lệ thuộc project Free Tier trước khi chạy batch `20 dev` + `39 holdout`.
- **Khoảng trống còn lại để đóng `CF-009G`, `CF-010E`, `CF-011C`, `R10`, `R12`:** Khắc phục `GEMINI_API_KEY` (`ListModels` `200 OK` + xác nhận Free Tier), chạy batch Gemini thật trên `20 dev` + `39 holdout` (với `EvalBudgetPolicy` khóa trần request/cost), chạy luồng `Tin -> Gemini -> NewsAnalysis -> Evidence -> MarketBrief`, và cập nhật đồng thuận nếu Minh nộp phiếu 20 mẫu.
