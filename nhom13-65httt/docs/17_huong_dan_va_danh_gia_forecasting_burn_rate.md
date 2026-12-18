# 17. HƯỚNG DẪN THUẬT TOÁN VÀ ĐÁNH GIÁ DỰ BÁO DÒNG TIỀN (FORECASTING) & BURN-RATE

> **Phạm vi tài liệu:** Đặc tả kỹ thuật, các cải tiến thuật toán, kiểm thử đơn vị và kết quả benchmark giả lập cho module dự báo dòng tiền (`CashflowForecaster`) và phân tích tốc độ đốt ngân sách (`BurnRateAnalyzer`) trong đồ án **Hệ thống Quản lý Tài chính Cá nhân Thông minh** (Nhóm 13 – 65HTTT).
>
> **Lưu ý về dữ liệu đánh giá:** Toàn bộ số liệu benchmark trong mục 4 được chạy trên tập chuỗi thời gian **giả lập có kiểm soát (`seed=42`, không chứa dữ liệu tài chính cá nhân thật)** để so sánh công bằng các mô hình theo chuẩn học thuật. Các con số này **không** phải là chỉ số vận hành thực tế (production).

---

## 1. Mục Tiêu Nghiệp Vụ & Yêu Cầu Hệ Thống

Theo [01_tong_quan_du_an.md](01_tong_quan_du_an.md) và [05_ke_hoach_trien_khai.md](05_ke_hoach_trien_khai.md), tầng Forecasting & Burn-rate đáp ứng hai yêu cầu cốt lõi:

1. **Dự báo chi tiêu 30 ngày tới kèm dải tin cậy 95%** phục vụ Apache Superset Dashboard 3 (`ai_spending_forecast`), với KPI mục tiêu sai số tổng chi tiêu tháng **$\text{MAPE} < 15\%$**.
2. **Trả lời Câu hỏi nghiệp vụ số 4:** *"Với tốc độ đốt ngân sách hiện tại (Burn-rate), dự kiến cuối tháng số dư còn lại bao nhiêu và có nguy cơ thâm hụt hay không?"* qua endpoint `GET /api/v1/ai/burn-rate`, `/api/v1/analytics/kpi-summary` và công cụ `get_burn_rate_and_forecast` của Gemini Chat Agent.
3. **Cô lập đa người dùng (`user_id` isolation):** Mọi truy vấn đọc `fact_transactions`, `vw_clean_transactions`, đọc/xóa/ghi `ai_spending_forecast` đều bắt buộc lọc `user_id = :uid` lấy từ JWT; không ghi đè file artifact dùng chung `forecast_eval.json` khi chạy theo từng người dùng.

---

## 2. Thiết Kế Thuật Toán `CashflowForecaster` (`SARIMAX_ARIMA_v1.1`)

Mã nguồn: [prophet_forecaster.py](../src/backend/ai_service/forecasting/prophet_forecaster.py)

### 2.1. Chuẩn hóa chuỗi thời gian (`prepare_daily_series`)
- Chuyển `full_date` sang định dạng ngày chuẩn (`dt.normalize()`), loại bỏ bản ghi ngày không hợp lệ (`NaT`).
- Làm sạch giá trị số (`daily_expense`, `regular_expense`): chuyển `NaN`/`±Inf`/số âm về `0.0`.
- Gộp các bản ghi trùng ngày bằng phép cộng, sắp xếp tăng dần theo thời gian, và lấp đầy các ngày không có giao dịch bằng `0.0` qua `pd.date_range(..., freq="D")`.

### 2.2. Khắc phục lỗi tính trùng khoản chi cố định (Additive Decomposition)
Ở phiên bản gốc (`v1.0`), `regular_expense` đã bao gồm các khoản chi cố định định kỳ (tiền nhà, tiết kiệm, điện nước thuộc `category_id IN (2, 3, 10)`), nhưng sau khi khớp SARIMAX trên `regular_expense`, thuật toán lại **cộng thêm toàn bộ** `fixed_day_avg` vào dự báo tương lai. Điều này gây hiện tượng tính trùng (double-counting), làm dự báo tổng 30 ngày bị đội lên ~35% trên benchmark.

Trong `SARIMAX_ARIMA_v1.1`, chuỗi được tách thành 2 thành phần cộng (additive decomposition):

$$y(t) = y_{\text{variable}}(t) + f_{\text{fixed}}(\text{day\_of\_month}(t))$$

1. Trước khi huấn luyện SARIMAX, trừ phần `fixed_day_avg` khỏi `regular_expense` trên các ngày lịch sử có khoản chi cố định (chặn dưới tại `0.0`).
2. Làm mượt ngoại lệ đột biến trên chuỗi biến đổi bằng Winsorization tại phân vị 95% (`WINSORIZE_PERCENTILE = 95.0`) của các ngày có chi tiêu dương.
3. Huấn luyện mô hình trên chuỗi biến đổi sạch, sau đó cộng lại `fixed_day_avg` vào đúng ngày tương lai tương ứng kèm hệ số biên độ `[0.9, 1.1]` cho dải tin cậy.

### 2.3. Phân nhánh mô hình & cơ chế dự phòng an toàn
- `history_days < 14`: trả về `status = "insufficient_data"`, không ghi DB.
- Chuỗi hằng / toàn `0`: trả về `Constant_Series` xác định, tránh SARIMAX sinh `NaN`.
- `14 <= history_days < 28`: dùng `SARIMAX(1,0,0)` (phi mùa vụ) để tránh overfitting chu kỳ 7 ngày khi chưa đủ 4 tuần dữ liệu.
- `history_days >= 28`: dùng `SARIMAX(1,0,1)(1,0,0,7)` nắm bắt tính mùa vụ theo thứ trong tuần.
- **Chống bùng nổ & fallback theo thứ trong tuần:** Nếu SARIMAX gặp lỗi hội tụ, sinh giá trị không hữu hạn (`NaN`/`Inf`), hoặc dự báo vượt quá `5 * max(y_train)`, hệ thống tự động chuyển sang `DayOfWeek_MovingAverage_Fallback` (trung bình và độ lệch chuẩn theo từng thứ trong tuần của tối đa 56 ngày gần nhất).
- **Bất biến dải tin cậy 95%:** Mọi ngày dự báo đều được đảm bảo $0 \le \text{lower\_bound} \le \text{predicted\_amount} \le \text{upper\_bound}$.

### 2.4. Kiểm thử ngược nhân quả theo tháng (`_evaluate_monthly_mape`)
- Chỉ giữ các tháng có ít nhất 25 ngày dữ liệu để tránh tháng đầu/cuối bị cắt cụt.
- Với $M \ge 6$ tháng đầy đủ, thực hiện walk-forward 1-step-ahead trên tối đa 3 tháng cuối: tại bước $i$, mô hình `ExponentialSmoothing` **chỉ được học trên dữ liệu quá khứ `values[:i]`** (không rò rỉ dữ liệu tương lai).
- Tính đầy đủ **MAPE** (bỏ qua tháng có `actual == 0` để tránh chia cho 0), **sMAPE**, **MAE**, **RMSE**.

---

## 3. Thiết Kế Thuật Toán `BurnRateAnalyzer`

Mã nguồn: [burn_rate_analyzer.py](../src/backend/ai_service/forecasting/burn_rate_analyzer.py)

### 3.1. Công thức nghiệp vụ chính
Với tháng `(year, month)` có $D$ ngày (`calendar.monthrange`, hỗ trợ chính xác năm nhuận 29 ngày), đã trôi qua $d_{\text{elapsed}} \in [1, D]$, còn lại $d_{\text{rem}} = D - d_{\text{elapsed}}$ ngày:

- **Tốc độ chi trung bình ngày:** $\text{daily\_burn\_rate} = \frac{\text{mtd\_expense}}{\max(d_{\text{elapsed}}, 1)}$
- **Chi tiêu dự kiến phần còn lại của tháng:**
  - Nếu $d_{\text{rem}} = 0$: bằng `0` (`projection_source = "month_completed"`).
  - Nếu có dữ liệu dự báo hợp lệ trong `ai_spending_forecast` cho các ngày $> d_{\text{elapsed}}$ của đúng `user_id`: dùng tổng `predicted_amount` (`ai_spending_forecast (SARIMAX/ARIMA)`), đồng thời báo cáo `forecast_days_covered` và `forecast_coverage_ratio`.
  - Ngược lại: dự phóng tuyến tính $\text{daily\_burn\_rate} \times d_{\text{rem}}$ (`linear_daily_burn_rate`).
- **Dự phóng cuối tháng:**
  - $\text{projected\_eom\_expense} = \text{mtd\_expense} + \text{projected\_remaining\_expense}$
  - $\text{projected\_eom\_balance} = \text{mtd\_income} - \text{projected\_eom\_expense}$
  - $\text{days\_until\_income\_depleted} = \lfloor \frac{\max(0, \text{mtd\_income} - \text{mtd\_expense})}{\text{daily\_burn\_rate}} \rfloor$ (trả `999` nếu `daily_burn_rate == 0`).

### 3.2. Phân mức cảnh báo & kiểm soát biên
- Validation chặt chẽ `user_id` (số nguyên dương, từ chối `bool`), `year` (`1900..2100`), `month` (`1..12`), và yêu cầu truyền đồng thời cả `year` và `month` hoặc bỏ trống cả hai.
- Làm sạch mọi giá trị `None`/`NaN`/`±Inf`/âm về `0.0` trước khi tính toán.
- 4 mức cảnh báo:
  - `INFO`: chưa phát sinh thu chi và không có dự báo (`mtd_income == mtd_expense == projected_eom_expense == 0`).
  - `DANGER`: `projected_eom_balance < 0` (nguy cơ thâm hụt cuối tháng).
  - `WARNING`: `projected_eom_balance >= 0` nhưng `projected_budget_utilization_pct > 100%`.
  - `SAFE`: số dư dự kiến không âm và nằm trong hạn mức ngân sách.

---

## 4. Kết Quả Benchmark Giả Lập Tái Lập (`seed=42`)

Mã nguồn benchmark: [eval_benchmark.py](../src/backend/ai_service/forecasting/eval_benchmark.py)

Tập dữ liệu giả lập gồm **304 ngày (10 tháng đầy đủ: `2026-01-01` đến `2026-10-31`)** với chi tiêu biến đổi theo thứ trong tuần, ~10% ngày chi 0 VND, 3 khoản chi cố định định kỳ (ngày 2: 4,5M; ngày 6: 2,0M; ngày 12: 0,95M) và 3 ngày ngoại lệ đột biến (6,5M–9,0M VND).

### 4.1. Walk-forward 30 ngày (3 cửa sổ: `2026-07-31`, `2026-08-31`, `2026-09-30`)

| Mô hình | Daily MAE (VND) | Daily RMSE (VND) | Daily sMAPE (%) | Total 30d MAPE (%) | CI 95% Coverage (%) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| `Naive_Last_7d_Mean` | 298,943 | 914,251 | 46.04% | 53.54% | — |
| `Seasonal_Naive_7d` | 292,979 | 905,898 | 49.35% | 53.15% | — |
| `Moving_Average_30d` | 455,276 | 881,541 | 86.19% | 5.20% | — |
| `CashflowForecaster` *(trước sửa double-counting)* | 158,131 | 176,862 | 56.05% | 34.96% | 100.00% |
| **`CashflowForecaster_SARIMAX` (`v1.1`, sau sửa)** | **57,550** | **81,065** | **30.13%** | **2.25%** | **93.33%** |

**Nhận xét kỹ thuật:**
- Sửa lỗi tính trùng chi phí cố định giảm `Total 30d MAPE` từ **34.96% xuống 2.25%** và giảm `Daily MAE` hơn 63% (từ 158,131 xuống 57,550 VND).
- Độ phủ dải tin cậy 95% đạt **93.33%**, sát với mức danh nghĩa 95%.
- `Moving_Average_30d` có `Total 30d MAPE` thấp (5.20%) nhờ san phẳng tổng tháng, nhưng `Daily RMSE` rất cao (881,541 VND) vì không nắm bắt được ngày thanh toán cố định và chu kỳ cuối tuần.

### 4.2. Walk-forward tổng chi tiêu tháng (3 tháng cuối: `2026-08`, `2026-09`, `2026-10`)

| Mô hình | MAPE (%) | sMAPE (%) | MAE (VND) | RMSE (VND) | KPI `< 15%` |
| :--- | ---: | ---: | ---: | ---: | :---: |
| `Naive_Last_Month` | 4.68% | — | 642,930 | 661,471 | Đạt |
| `Moving_Average_3m` | 2.69% | — | 366,626 | 409,663 | Đạt |
| **`CashflowForecaster_ExpSmoothing`** | **2.45%** | **2.43%** | **335,442** | **358,911** | **Đạt** |

### 4.3. Kiểm chứng ma trận kịch bản `BurnRateAnalyzer`

Toàn bộ **6/6 kịch bản** (`SAFE_HEALTHY_CASHFLOW`, `WARNING_OVER_BUDGET_POSITIVE_BALANCE`, `DANGER_DEFICIT_LINEAR`, `DANGER_ZERO_INCOME`, `SAFE_LEAP_YEAR_MONTH_COMPLETED`, `INFO_EMPTY_PERIOD`) đều trả đúng mức cảnh báo, nguồn dự phóng và số ngày trước khi cạn thu nhập.

---

## 5. Giới Hạn Hiện Tại

1. **Dữ liệu đánh giá giả lập:** Tập benchmark có tính chu kỳ đều và ít biến cố vĩ mô hơn hành vi chi tiêu ngoài đời thực; khi triển khai thực tế, sai số MAPE có thể cao hơn vào các tháng lễ Tết hoặc mua sắm lớn đột xuất.
2. **Chi phí cố định theo nhóm danh mục cứng `(2, 3, 10)`:** Hiện `_estimate_fixed_day_expenses` dựa trên 3 `category_id` chuẩn seed và điều kiện xuất hiện ở $\ge 3$ tháng khác nhau; người dùng mới có dưới 3 tháng lịch sử sẽ chưa có lớp phủ chi cố định.
3. **Độ phủ dự báo một phần trong `BurnRateAnalyzer`:** Khi `ai_spending_forecast` chỉ có một phần số ngày còn lại của tháng, hệ thống giữ nguyên tổng dự báo hiện có để tương thích ngược và phơi bày `forecast_coverage_ratio` để tầng UI/API cảnh báo người dùng chạy làm mới dự báo.

---

## 6. Tái Lập Kiểm Thử Ngoại Tuyến (Không Ghi Đè Artifact)

Chạy bên trong container backend (mạng cô lập `--network none`):

```bash
python -m pytest \
  tests/test_cashflow_forecaster.py \
  tests/test_forecast_user_isolation.py \
  tests/test_burn_rate_analyzer.py \
  tests/test_burn_rate_user_isolation.py \
  tests/test_forecast_evaluation.py -v -p no:cacheprovider

python -m ai_service.forecasting.eval_benchmark --seed 42
```

Lệnh trên chỉ in JSON ra `stdout`, không kết nối PostgreSQL và không ghi đè `ai_service/models/forecast_eval.json`.

---

## 7. Câu Hỏi Phản Biện Nhanh Khi Bảo Vệ

1. **Tại sao tên file là `prophet_forecaster.py` nhưng cài đặt dùng `SARIMAX` và `ExponentialSmoothing`?**
   - Trong giai đoạn đầu, đề cương dự kiến dùng Prophet, nhưng khi đóng gói Docker nhẹ (`python:3.10-slim`) tránh phụ thuộc nặng Stan/C++, nhóm chọn `statsmodels` (`SARIMAX` có mùa vụ 7 ngày + `ExponentialSmoothing` cho chuỗi tháng) nhẹ hơn, chạy trong ~0.3s/user và vẫn đáp ứng đầy đủ dự báo 30 ngày kèm dải tin cậy 95%.
2. **Làm sao đảm bảo backtest MAPE không bị rò rỉ dữ liệu tương lai (data leakage)?**
   - Ở mỗi bước $i$ trong `_evaluate_monthly_mape`, mô hình chỉ nhận lát cắt `values[:i]` và được kiểm chứng bằng unit test biến đổi mạnh tháng cuối nhưng dự báo các tháng trước vẫn bất biến hoàn toàn (`test_monthly_backtest_is_strictly_causal_no_future_leakage`).
3. **Nếu người dùng mới chỉ có 5–10 ngày giao dịch thì hệ thống xử lý ra sao?**
   - `CashflowForecaster` yêu cầu tối thiểu 14 ngày lịch sử (`insufficient_data`), còn `BurnRateAnalyzer` tự động chuyển sang dự phóng tuyến tính `linear_daily_burn_rate` nên dashboard vẫn hoạt động an toàn.
4. **Dữ liệu dự báo của người dùng A có bị trộn với người dùng B không?**
   - Không. Cả đọc lịch sử, ước lượng chi cố định, `DELETE`/`INSERT` bảng `ai_spending_forecast` và truy vấn Burn-rate đều bắt buộc lọc `user_id = :uid` lấy từ JWT đã xác thực.
5. **KPI `MAPE = 2.25%` / `2.45%` có phải kết quả thực tế trên người dùng thật không?**
   - Không. Đây là kết quả trên bộ dữ liệu giả lập tái lập (`seed=42`) dùng để kiểm chứng thuật toán và so sánh với baseline; trên dữ liệu thật cần thu thập thêm lịch sử nhiều tháng của người dùng thật để đánh giá lại.
