# Kết quả Đánh giá Gemini Thực tế — Phase F6.3 (17/12/2026)

## 1. Cấu hình & Căn cứ Free Tier

- **Model đã chọn:** `gemini-3.5-flash-lite` (xác minh khả dụng qua `GET /v1beta/models` → `HTTP 200`, `73` model; `in=1,048,576`, `out=65,536`).
- **Ngân sách:** `0 USD` (Free Tier theo bảng giá Gemini Developer API; không bật billing, không mua credits).
- **Cấu hình khóa (`temperature=0.0`, `schema_version=1.0.0`, `prompt_version=news_event_prompt.v1`):**
  - `development` `settings_hash`: `f6b93c4354e842d26d76f598b103b37963ffb32cfd5689b4d1f5e164fb048181`
  - `holdout` `settings_hash`: `c03674c7fe2378ad114002599e2d199409913dd1844ac8eeda14e2b855341d5c`
- **Phương pháp nhãn & Đối chiếu Minh:** `AI_ASSISTED_PROVISIONAL` (`CafeFlow_AI_Nhan_tham_chieu_da_chap_thuan.xlsx`, đã được Huy chấp thuận; không phải independent human gold). Phiếu chấm độc lập `20` mẫu ENSO của Lưu Tuấn Minh (`DEV-001..010`, `HO-001..010`) ghi `20/20 FALSE` so với Huy `4 FALSE / 16 UNCERTAIN`: tỷ lệ trùng `4/20` (`20%`), kỳ vọng ngẫu nhiên `20%`, **Cohen's κ = 0**, còn `16` ca chờ phân xử (giữ `CF-009G` mở).

## 2. Kết quả Tổng hợp Development (20) & Holdout (40)

| Chỉ số | Development (`20`) | Holdout (`40`) |
| --- | ---: | ---: |
| Số mẫu đủ quyền gửi Gemini | `20` | `39` (`HO-017` `BLOCKED_RIGHTS`) |
| Số request HTTP `200` (split final) | `20 / 20` (+ `1` smoke `DEV-010`) | `39 / 39` (ngoài ra có `2` ca DB `NewsArticle` `31`, `35`) |
| Đạt schema & evidence validation | `17 / 20` | `36 / 39` |
| Lỗi validation / JSON | `3` (`DEV-009`, `DEV-013`, `DEV-016`) | `3` (`HO-024`, `HO-026`, `HO-028`) |
| Mẫu số nhị phân (`TRUE` + `FALSE`) | `11` (`10 TRUE`, `1 FALSE`) | `11` (`8 TRUE`, `3 FALSE`) |
| `Relevant` thô (`parsed`, chưa gate validation) | `8 / 11` (`Acc=72.73%`, `F1=0.8235`, `TP=7, FP=0, TN=1, FN=3`) | `11 / 11` (`Acc=100.00%`, `F1=1.0000`, `TP=8, FP=0, TN=3, FN=0`) |
| `Relevant` sau gate (`validation_ok=True`) | `6 / 11` (`Acc=54.55%`, `F1=0.6667`) | `8 / 11` (`Acc=72.73%`, `F1=0.7692`) |
| `Topics` khớp chính xác (`thô` / `sau gate`) | `1 / 10` / `0 / 10` | `1 / 8` / `0 / 8` |
| `Event date` (có mốc tham chiếu) | — | `N/A (0 eligible)` |
| `Evidence` hợp lệ trên `relevant=True` | `5 / 5` | `6 / 6` |
| Mẫu `UNCERTAIN` (giữ nguyên, không ép `FALSE`) | `9` (dự đoán: `8 False`, `1 None`) | `28` (dự đoán: `27 False`, `1 True`) |
| Token (`prompt + output = total`) | `29,033 + 4,349 = 33,382` | `59,268 + 7,944 = 67,212` |
| Latency trung bình (`min`–`max`) | `3,569.3 ms` (`1,481`–`18,898`) | `2,621.4 ms` (`1,131`–`15,587`) |

## 3. Rủi ro & Giới hạn ghi nhận

- Các ca `UNCERTAIN` (`37/59`) không bị xóa hay ép thành `FALSE`; phần lớn dự đoán của model trên nhóm ENSO tổng quát là `False` (`35/37`), phù hợp nguyên tắc thận trọng nhưng cần lưu ý tương quan nội dung giữa các bản tin ENSO 2023–25 ở cả hai split.
- Script chạy thật ban đầu (`live_gemini_eval.py`) gọi thẳng Gemini REST API, không đi qua `BudgetTracker`; tổng request ở cấp provider nếu có retry chỉ xác nhận được trong phạm vi log cục bộ (`59` split final + `1` smoke + `2` DB), không suy diễn số liệu billing provider khi chưa có billing export.
- Bộ kết quả chi tiết từng mẫu (kèm response thô) được lưu ngoài Git tại `CafeFlow_Data/Verified_Data/ai_eval_v2/runs/`.
