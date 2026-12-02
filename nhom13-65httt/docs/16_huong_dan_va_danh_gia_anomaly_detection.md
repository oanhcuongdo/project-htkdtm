# HƯỚNG DẪN THUẬT TOÁN VÀ ĐÁNH GIÁ MODULE PHÁT HIỆN BẤT THƯỜNG (ANOMALY DETECTION)

- **Đề tài**: Hệ thống Quản lý Tài chính Cá nhân Thông minh tích hợp Thu thập Dữ liệu Tự động, AI phân loại & dự báo, trực quan hóa bằng Apache Superset
- **Nhóm**: Nhóm 13 — Lớp 65HTTT
- **Phạm vi tài liệu**: Mô tả kiến trúc, công thức, luồng cô lập người dùng và kết quả đánh giá của module `nhom13-65httt/src/backend/ai_service/anomaly_detection/` (`zscore_detector.py`, `isolation_forest.py`, `eval_benchmark.py`).

### Phân biệt nền tảng ban đầu và các cải tiến tiếp theo
- **Nền tảng ban đầu (Nhóm trưởng Thiều Quang Gia Bảo — commit `32183ce`)**: Xây dựng khung `ZScoreDetector` và `AnomalyDetectionService` (Isolation Forest + Z-score + quy tắc giờ khuya + ghi ngược `fact_transactions`).
- **Các cải tiến tiếp theo (Trương Quốc Thái)**:
  - `3126700` (*AI-SEC-01*): Cô lập hoàn toàn truy vấn đọc/reset/cập nhật theo `user_id`, ép JWT trên API và tách vòng lặp scheduler theo từng người dùng.
  - `6024f91` (*AI-ANOM-01*): Khắc phục masking effect bằng Leave-One-Out và tham chiếu lịch sử chặt theo bucket thời gian (`< t`), cách ly `NaT`/`NaN`/`Inf`, tối ưu hiệu năng xuống $O(N \log N)$ (Welford + hai heap).
  - `441a211` (*AI-ANOM-02*): Validate tham số, xử lý cold-start (`< 5` dòng) và nhóm phương sai bằng `0`, sửa `ratio_to_median` khi `median <= 0`, tách chế độ `mode="batch"` và `mode="historical"` (walk-forward).
  - `b67eef8` (*AI-ANOM-03*): Xây dựng tập benchmark giả lập có nhãn cố định 104 giao dịch (`eval_benchmark.py`) và đối chiếu định lượng giữa Z-score, Isolation Forest và Ensemble.

> **Lưu ý phạm vi**: Toàn bộ chỉ số Precision/Recall/F1 trong tài liệu này được đo trên tập dữ liệu giả lập có nhãn (`SYNTHETIC_ANOMALY_BENCHMARK_104`), **không đại diện cho kết quả production**.

---

## 1. Luồng xử lý tổng quan và cô lập dữ liệu người dùng

```mermaid
flowchart TD
    A["Yêu cầu POST /api/v1/ai/detect-anomalies (JWT) hoặc Scheduler"] --> B["Kiểm tra user_id nguyên dương hợp lệ"]
    B --> C["SELECT fact_transactions WHERE user_id=:uid AND direction='EXPENSE' AND is_internal_transfer=FALSE"]
    C --> D{"Có giao dịch?"}
    D -- "Không" --> E["Trả về status='empty' (0 ghi DB)"]
    D -- "Có" --> F["ZScoreDetector.compute_category_zscores(df)"]
    F --> G["Tạo 5 đặc trưng hữu hạn (log_amount, ratio_to_median, z_score, is_late_night, is_weekend_num)"]
    G --> H{"mode = batch hay historical?"}
    H -- "batch" --> I["StandardScaler + IsolationForest (150 cây, contamination=0.03) trên toàn bộ kỳ user"]
    H -- "historical" --> J["Walk-forward theo bucket thời gian: chỉ fit trên lịch sử chặt < t"]
    I --> K["Tính Ensemble Score & áp dụng 3 luật quyết định"]
    J --> K
    K --> L{"persist = True?"}
    L -- "Có" --> M["UPDATE fact_transactions WHERE user_id=:uid & ghi pipeline_execution_logs"]
    L -- "Không" --> N["Trả về JSON kết quả (0 ghi DB)"]
    M --> N
```

**Cơ chế bảo toàn cô lập `user_id`:**
- Endpoint `POST /api/v1/ai/detect-anomalies` chỉ lấy `user_id` từ JWT (`current_user["user_id"]`), bỏ qua mọi tham số giả mạo từ client.
- Mọi câu lệnh `SELECT`, `UPDATE ... SET is_anomaly = FALSE` (reset) và `UPDATE ... WHERE transaction_id = :tx_id AND user_id = :uid` đều lọc chặt theo `:uid`.
- Chế độ `persist=False` đảm bảo 0 thao tác ghi DB.

---

## 2. Thuật toán Z-Score theo danh mục (`zscore_detector.py`)

### 2.1. Công thức và ngưỡng nghiệp vụ
Với mỗi giao dịch $i$ có giá trị tuyệt đối hữu hạn $x_i = |\text{amount}_i|$ trong danh mục $c$, sử dụng tập tham chiếu $R_i$ có kích thước $n_i = |R_i|$, trung bình $\mu_i$ và độ lệch chuẩn mẫu $s_i$ (`ddof=1`):

$$Z_i = \begin{cases} \dfrac{x_i - \mu_i}{s_i} & \text{nếu } n_i \ge 3 \text{ và } s_i \ge 1.0 \\ 0 & \text{ngược lại} \end{cases}$$

Cờ bất thường tầng Z-score (`is_zscore_anomaly`):

$$\text{is\_zscore\_anomaly}_i = \mathbb{I}(Z_i > 2.5) \lor \Big(\mathbb{I}(\text{hour}_i \in \{0, 1, 2, 3, 4\}) \land \mathbb{I}(x_i \ge 1{,}000{,}000)\Big)$$

### 2.2. Vì sao không dùng trung bình/độ lệch chuẩn gộp cả điểm đang xét?
Theo bất đẳng thức Samuelson cho độ lệch chuẩn mẫu (`ddof=1`), nếu gộp chính điểm đang xét vào tập mẫu kích thước $n$, Z-score bị chặn trên bởi:

$$Z_{\max}(n) = \frac{n - 1}{\sqrt{n}}$$

Với mọi nhóm cỡ nhỏ $3 \le n \le 8$, ta có $Z_{\max}(8) = 7/\sqrt{8} \approx 2.4749 < 2.5$, nghĩa là công thức gộp cũ **không thể** phát hiện bất thường ở nhóm 3–8 mẫu dù số tiền tăng đột biến bao nhiêu lần.

### 2.3. Hai chế độ tham chiếu $O(N \log N)$ và phòng thủ dữ liệu
1. **Có cột thời gian (`full_date`, `transaction_time`, `created_at`)**:
   - Gom giao dịch theo **bucket thời gian thực** (khi `full_date` đi cùng `hour` nguyên `0..23` hợp lệ thì bucket theo `(ngày, giờ)`, ngược lại bucket theo mốc thời gian) — **không dùng thứ tự hàng tùy ý** để suy diễn thứ tự thời gian khi trùng timestamp.
   - Chấm điểm toàn bộ bucket $t$ trên lịch sử chặt ($< t$) bằng thuật toán trực tuyến **Welford** ($O(1)$ cho $\mu, s$) kết hợp **hai heap (`_RunningMedian`)** ($O(\log N)$ cho trung vị), rồi mới cập nhật bucket $t$ vào lịch sử.
   - Dòng thiếu/sai timestamp (`NaT`) được cách ly (`cat_count=0`, `z_score=0.0`), không đẩy về tương lai và không làm nhiễu dòng hợp lệ.
2. **Không có cột thời gian**: Dùng **Leave-One-Out (LOO)** trong $O(N \log N)$ bằng công thức tổng bình phương lệch tâm và `_loo_median` $O(1)$ trên mảng đã sắp xếp.
3. **Phòng thủ đầu vào**: Tự chuẩn hóa số âm bằng `abs()`, lọc `NaN`/`±Inf`, bỏ qua dòng thiếu `category_id`, đảm bảo toàn bộ cột đầu ra hữu hạn.

---

## 3. Isolation Forest và Ensemble Score (`isolation_forest.py`)

### 3.1. 5 đặc trưng đầu vào
1. `log_amount` $= \ln(1 + \max(x_i, 0))$
2. `ratio_to_median` $= x_i / \text{cat\_median}_i$ (được chuẩn hóa an toàn về `1.0` nếu `cat_median <= 0`, không hữu hạn hoặc `cat_count == 0`, tránh lỗi chia `clip(lower=1.0)` gây đột biến giả).
3. `z_score`: Z-score hữu hạn từ `ZScoreDetector`.
4. `is_late_night`: `1.0` nếu `hour` nguyên thuộc `{0, 1, 2, 3, 4}`, ngược lại `0.0`.
5. `is_weekend_num`: `1.0` nếu cuối tuần, ngược lại `0.0`.

### 3.2. Cấu hình, xử lý biên và 2 chế độ `batch` vs `historical`
- **Cấu hình**: `StandardScaler` + `IsolationForest(n_estimators=150, contamination=0.03, random_state=42)`; kiểm tra chặt `0 < contamination <= 0.5` và `min_anomaly_amount >= 0`.
- **Cold-start & phương sai bằng 0**: Khi số giao dịch `< 5` (`MIN_ISOLATION_FOREST_SAMPLES = 5`) hoặc mọi đặc trưng có biên độ bằng `0` (ví dụ danh mục chi tiêu cố định lặp lại), bỏ qua Isolation Forest (`if_pred = 1`, `if_score = 0.0`).
- **Phân biệt `mode="batch"` và `mode="historical"`**:
  - `mode="batch"` (mặc định của `detect_and_update_db`): fit Isolation Forest trên toàn bộ kỳ của người dùng (nhanh, phù hợp kiểm toán định kỳ cả kỳ, nhưng có thể chịu ảnh hưởng của các giao dịch sau trong cùng batch).
  - `mode="historical"`: fit `StandardScaler` và `IsolationForest` theo cửa sổ mở rộng quá khứ (`< t`) theo từng bucket thời gian, dùng cho đánh giá lịch sử không rò rỉ tương lai.

### 3.3. Công thức Ensemble Score và luật quyết định
Điểm bất thường tổng hợp nằm trong $[0.0, 0.9999]$:

$$S_{\text{if}} = \text{clip}\left(\frac{\max(d) - d_i}{\max(d) - \min(d)}, 0, 1\right), \qquad S_z = \text{clip}\left(\frac{Z_i}{5.0}, 0, 1\right)$$

$$S_{\text{ens}} = \text{clip}(0.55 \cdot S_{\text{if}} + 0.45 \cdot S_z, 0.0, 0.9999)$$

Giao dịch được gắn cờ `is_anomaly = True` (và nâng `anomaly_score >= 0.82`) nếu thỏa ít nhất 1 trong 3 luật (đều kèm điều kiện `abs_amount >= 1,000,000 VND`):
1. `z_score > 2.5` (vượt 2.5 độ lệch chuẩn danh mục).
2. `is_late_night == 1.0` (giao dịch giá trị cao `0h–4h`).
3. `if_pred == -1` và `ratio_to_median >= 4.0` (Isolation Forest đánh dấu bất thường và gấp $\ge 4$ lần trung vị danh mục).

---

## 4. Phương pháp đánh giá & Kết quả so sánh thuật toán (`eval_benchmark.py`)

Tập đánh giá cố định **`SYNTHETIC_ANOMALY_BENCHMARK_104`** (`seed = 42`, **104 giao dịch**: **94 bình thường** và **10 bất thường**) được gắn nhãn độc lập theo kịch bản nghiệp vụ (giao dịch ăn uống/đi lại/mua sắm thường ngày, 10 tháng tiền nhà cố định `3.5tr`, 2 giao dịch du lịch ít mẫu, 2 giao dịch nhỏ ban đêm `< 1tr`, 6 đột biến ban ngày, 3 giao dịch lớn ban đêm và 1 đột biến `15tr` trên nhóm tiền nhà cố định):

| Phương pháp (`contamination=0.03`, `min_amount=1,000,000`) | Precision | Recall | F1-Score | TP | FP | FN | TN | Ghi chú FP / FN |
| :--- | :---: | :---: | :---: | :-: | :-: | :-: | :-: | :--- |
| **Z-score đơn lẻ** (`zscore_only`) | 0.8182 | 0.9000 | 0.8571 | 9 | 2 | 1 | 92 | FP: 2 giao dịch nhỏ `< 1tr`; FN: `spike_fixed_category` (`std=0`) |
| **Isolation Forest đơn lẻ (batch)** | 0.7500 | 0.3000 | 0.4286 | 3 | 1 | 7 | 93 | `contamination=0.03` giới hạn số cờ ~3% (< 9.6% tỷ lệ thật) |
| **Isolation Forest đơn lẻ (historical)** | 0.5000 | 0.5000 | 0.5000 | 5 | 5 | 5 | 89 | 5 FP ở giai đoạn đầu lịch sử khi chưa đủ biến thiên |
| **Ensemble (batch)** | **1.0000** | **0.9000** | **0.9474** | **9** | **0** | **1** | **94** | `CM = [[94, 0], [1, 9]]`; 0 FP; 1 FN: `spike_fixed_category` |
| **Ensemble (historical)** | **1.0000** | **0.9000** | **0.9474** | **9** | **0** | **1** | **94** | `CM = [[94, 0], [1, 9]]`; 0 FP; 1 FN: `spike_fixed_category` |

**Nhận xét chính:**
- **Ensemble** giảm `FP` từ `2` (Z-score) và `5` (IF historical) xuống **`0`** nhờ ràng buộc `min_anomaly_amount = 1,000,000 VND`, đồng thời nâng `Recall` từ `0.30` (IF batch) lên **`0.90`** nhờ Z-score và luật giờ khuya (`F1 = 0.9474`).
- **1 FN còn lại (`spike_fixed_category`)**: Giao dịch `15,000,000 VND` trên tiền thuê nhà cố định `3,500,000 VND` (`std = 0` nên `z_score = 0.0`, `ratio_to_median = 4.29x`) bị bỏ sót vì `contamination = 0.03` ưu tiên các điểm có `z_score` rất cao vào nhóm top 3%. Đây là hạn chế đã xác nhận và được giữ nguyên trung thực (không chỉnh ngưỡng tùy tiện để ép đạt `1.0`).

---

## 5. Hạn chế còn tồn tại
1. **Nhóm chi tiêu cố định tuyệt đối (`std < 1.0`)**: Khi xảy ra đột biến lớn nhưng `contamination=0.03` đã bị chiếm bởi các danh mục khác, cả Z-score (`std < 1.0 → 0`) và IF đều có thể bỏ sót (1 FN trên benchmark).
2. **Phân biệt `batch` và `historical`**: Luồng chạy DB mặc định `detect_and_update_db(..., mode="batch")` vẫn fit `IsolationForest` trên toàn bộ kỳ dữ liệu của người dùng; chỉ `ZScoreDetector` và `mode="historical"` không nhìn tương lai.
3. **Dữ liệu đánh giá giả lập**: Chưa kiểm chứng trên dữ liệu sao kê người dùng thật ở môi trường production; cảnh báo bất thường chỉ mang tính hỗ trợ rà soát chi tiêu, không đồng nghĩa gian lận.

---

## 6. Hướng dẫn kiểm thử, chạy demo an toàn & giải thích khi bảo vệ

```powershell
# 1. Chạy bộ test Anomaly Detection trong Docker cô lập mạng (không dùng DB thật)
docker run --rm --network none -e PYTHONDONTWRITEBYTECODE=1 htkdtm-backend-test:ai-anom-03 `
  python -m pytest tests/test_zscore_detector.py tests/test_isolation_forest.py tests/test_anomaly_evaluation.py tests/test_anomaly_user_isolation.py -v -p no:cacheprovider

# 2. Chạy tái lập bảng so sánh thuật toán trên benchmark 104 giao dịch giả lập
docker run --rm --network none -e PYTHONDONTWRITEBYTECODE=1 htkdtm-backend-test:ai-anom-03 `
  python -c "import json; from ai_service.anomaly_detection.eval_benchmark import evaluate_anomaly_detectors; print(json.dumps(evaluate_anomaly_detectors(seed=42), ensure_ascii=False, indent=2))"
```

### 5 câu hỏi bảo vệ thường gặp
1. **Tại sao phải kết hợp Z-score và Isolation Forest thay vì chỉ dùng một thuật toán?**
   - *Trả lời*: Z-score giải thích trực quan độ lệch theo từng danh mục nhưng bỏ qua tương quan đa chiều (giờ giao dịch, tỷ lệ trung vị, cuối tuần) và báo giả trên giao dịch nhỏ nếu thiếu ngưỡng số tiền; Isolation Forest bắt bất thường đa chiều nhưng bị giới hạn tỷ lệ cờ bởi `contamination`. Kết hợp Ensemble đạt `Precision = 1.0, Recall = 0.90, F1 = 0.9474` trên benchmark giả lập.
2. **Tại sao nhóm 3–8 giao dịch lại cần Leave-One-Out hoặc lịch sử chặt?**
   - *Trả lời*: Do bất đẳng thức Samuelson $Z_{\max}(n) = (n-1)/\sqrt{n} < 2.5$ với $n \le 8$, nếu tính gộp giao dịch đột biến vào `mean`/`std` thì chính nó làm phình độ lệch chuẩn và che khuất bất thường.
3. **Hệ thống xử lý thế nào khi có nhiều giao dịch cùng ngày hoặc thiếu timestamp?**
   - *Trả lời*: Các giao dịch trùng bucket thời gian cùng tham chiếu lịch sử chặt `< t` (không phụ thuộc thứ tự dòng); dòng `NaT` được cách ly với `z_score = 0.0` để không đọc dữ liệu tương lai.
4. **Vì sao không sửa `contamination` để bắt nốt ca FN `spike_fixed_category`?**
   - *Trả lời*: Tăng `contamination` tùy tiện trên tập giả lập sẽ làm tăng cảnh báo giả (FP) trên dữ liệu thực tế và vi phạm nguyên tắc không điều chỉnh ngưỡng theo tập đánh giá cuối.
5. **Hệ thống đảm bảo không lẫn dữ liệu bất thường giữa các người dùng như thế nào?**
   - *Trả lời*: `user_id` lấy trực tiếp từ JWT, mọi truy vấn `SELECT`/`UPDATE` trên `fact_transactions` đều lọc `WHERE user_id = :uid`, và scheduler chạy độc lập theo từng user.
